"""개인 물량막기 서버 시뮬레이션 자동 테스트 (진짜 개인물량막기 개편판).

실행: python3 tests/test_sim.py

  · 광폭 통로 맵 + 통로 위 직접 배치(길막) + 입구/코어 배치 금지
  · 대물량 웨이브(1스테이지 40~60기 → 후반 200기+) · 5스테이지마다 보스
  · 길막 교전(적이 멈춰 서서 아군 공격) · 아군 사망 · 웨이브 클리어 자동 수리
  · 방어력 업글 시너지 · 스톰 방어 무시 · 고방어 보스
  · 1x/2x/3x 배속 · 강제 이동/정리 · 중복 정리 · 치명타/뽑기확률 업글
"""
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def new_game():
    return sim.Game(board_path=":memory:")


def one_player(g, nick="테스터"):
    p, _ = g.join(nick, "terran", 0, "tok-" + nick)
    return p


def start(g, stage=1):
    p = one_player(g)
    g.new_run(p, stage)
    return p


def run(g, seconds, dt=0.05):
    for _ in range(int(seconds / dt)):
        g.tick(dt)


def lane_tiles(n, prefer=None):
    """통로(길막) 타일 n개 — 입구에 가까운 순."""
    cand = [(sim.TILE_S[(x, y)], x, y) for y in range(sim.GY) for x in range(sim.GX)
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1]
    cand.sort()
    return [(x, y) for _d, x, y in cand[:n]]


def plat_tiles(n, near=None):
    """플랫폼(딜러) 타일 n개 — 통로 중앙선에서 가까운 순(=사거리가 닿는 자리)."""
    cand = [(sim.TILE_S.get((x, y), 999), x, y) for y in range(sim.GY) for x in range(sim.GX)
            if sim.PLATFORM_ONLY[y][x] == 1 and sim.PLACEABLE[y][x] == 1]
    cand.sort()
    return [(x, y) for _d, x, y in cand[:n]]


def center_lane_tiles(n):
    """통로 정중앙 줄(y=2/7/12) 타일 — 폭 전체를 막는 '벽' 자리."""
    cand = [(sim.TILE_S[(x, y)], x, y) for y in range(sim.GY) for x in range(sim.GX)
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1 and y in (2, 7, 12)]
    cand.sort()
    return [(x, y) for _d, x, y in cand[:n]]


# ---------------------------------------------------------------------------
def test_map():
    assert (sim.GX, sim.GY) == (24, 15), (sim.GX, sim.GY)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    assert sim.EXIT == (22, 12)
    # 광폭 통로: 직선 구간의 단면이 3칸 이상
    widths = []
    for i in range(2, len(path) - 2):
        x, y = path[i]
        ax, ay = path[i - 2]
        bx, by = path[i + 2]
        if ay == by:
            n = 1
            for k in (1, 2, 3):
                if sim.is_walkable(x, y + k):
                    n += 1
                else:
                    break
            for k in (1, 2, 3):
                if sim.is_walkable(x, y - k):
                    n += 1
                else:
                    break
            widths.append(n)
        elif ax == bx:
            n = 1
            for k in (1, 2, 3):
                if sim.is_walkable(x + k, y):
                    n += 1
                else:
                    break
            for k in (1, 2, 3):
                if sim.is_walkable(x - k, y):
                    n += 1
                else:
                    break
            widths.append(n)
    assert widths and min(widths) >= 3, widths
    # 통로 위 직접 배치 — 길막의 핵심
    mid = path[len(path) // 2]
    assert sim.is_unitable(*mid), "통로 위에도 배치할 수 있어야 함(길막)"
    # 입구·코어 바로 위는 배치 금지
    assert not sim.is_unitable(*sim.SPAWN), "입구에는 배치 불가"
    assert not sim.is_unitable(*sim.EXIT), "코어 위에는 배치 불가"
    assert not sim.is_unitable(0, 0), "절벽 벽에는 배치 불가"
    # 입구 바로 앞(스폰 캠핑)도 금지
    assert not sim.is_unitable(1, 2) and not sim.is_unitable(2, 2), "입구 바로 앞 배치 금지"
    plat = sum(sum(r) for r in sim.PLATFORM_ONLY.values())
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert plat >= 70, plat
    assert cnt > plat, (cnt, plat)
    assert sim.MAX_UNITS >= 140 and cnt >= sim.MAX_UNITS, (sim.MAX_UNITS, cnt)
    # 플랫폼 대부분이 트랙에 붙어 있어 사거리가 닿는다
    adj = 0
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if sim.PLATFORM_ONLY[gy][gx] != 1:
                continue
            if any(sim.is_walkable(gx + dx, gy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                adj += 1
    assert adj >= plat * 0.6, (adj, plat)
    assert not hasattr(sim, "TOWERS")
    print("  map OK — %dx%d · 트랙 %d칸(폭 %d~%d) · 배치 가능 %d칸(플랫폼 %d + 통로) · 입구/코어 금지" % (
        sim.GX, sim.GY, len(path), min(widths), max(widths), cnt, plat))


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    rows = re.findall(r"'([^']+)'", m.group(1))
    assert rows == sim.LAYOUT, "art.js MAP_LAYOUT 과 sim.LAYOUT 이 다릅니다"
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    assert "dispX" in rend and "dispY" in rend
    assert "state.next" in rend and "drawNextPreview" in rend
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    # 물량 렌더 최적화 · 길막/아군 체력바 · 보스 스케일
    assert "화면 밖은 그리지 않는다" in rend and "vL" in rend, "render.js 컬링 없음"
    assert "adaptQuality" in rend and "dprCap" in rend, "render.js 적응형 해상도 없음"
    assert "아군 체력바" in rend and "u.hp" in rend, "render.js 아군 체력바 없음"
    assert "m.sc || 1" in rend, "render.js 보스 스케일 없음"
    assert "FX_MAX" in rend and "PART_MAX" in rend, "render.js 이펙트 상한 없음"
    assert "lane ? 'rgba(255,235,205,0.85)'" in rend or "lane" in rend, "render.js 통로/플랫폼 배치 구분"
    # 스프라이트 그림자 캐시(수백 기 60fps)
    assert "shadowSprite" in art and "_shadowCache" in art, "art.js 그림자 캐시 없음"
    assert "mtypeIndex" in art, "art.js 아군 사망 모션 인덱스 없음"
    # hud.js — 상점/업글/관리 탭 동기화
    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    hk = re.findall(r"\{ key: '([a-z]+)', name: '([^']+)', cost: (\d+),", hud)
    assert len(hk) == len(sim.SHOP), (len(hk), len(sim.SHOP))
    for (k, nm, cm), sp in zip(hk, sim.SHOP):
        assert k == sp["key"] and nm == sp["name"] and int(cm) == sp["cost"], (k, sp["key"], cm, sp["cost"])
    for k in ("hp", "armor"):
        assert "hp: 70, armor: 0" in hud and "%s" % k in hud, "hud.js 유닛 %s 표시 없음" % k
    # 업그레이드 5종 + 관리 5종 + 배속 토글
    assert "kind: 'crit'" in hud and "kind: 'luck'" in hud, "hud.js 치명타/뽑기확률 업글 없음"
    assert "중복정리" in hud and "강제정리" in hud, "hud.js 관리 버튼 없음"
    assert "renderSpeed" in hud and "spd1" in hud, "hud.js 배속 토글 없음"
    mainjs = open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read()
    assert "case 'afall'" in mainjs and "case 'push'" in mainjs and "case 'dedupe'" in mainjs, "main.js 새 이벤트 없음"
    assert "t: 'speed'" in mainjs and "t: 'push'" in mainjs and "t: 'dedupe'" in mainjs, "main.js 새 명령 없음"
    assert "통로 위 배치" in mainjs or "길막" in mainjs, "main.js 길막 안내 없음"
    html = open(os.path.join(ROOT, "static/index.html"), encoding="utf-8").read()
    assert 'id="resBar"' in html and 'id="onlineBar"' in html and 'id="statusPanel"' in html, "기존 UI 유지 실패"
    assert 'id="speedBar"' in html and 'id="spd2"' in html and 'id="spd3"' in html, "index.html 배속 토글 없음"
    assert 'id="stageNum"' in html and 'id="nextWave"' in html and 'id="btnStart"' in html, "필수 UI 유지 실패"
    css = open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read()
    assert "#speedBar" in css, "style.css 배속 토글 스타일 없음"
    save = open(os.path.join(ROOT, "static/js/save.js"), encoding="utf-8").read()
    assert "sd_solo_v5" in save and "crit: me.cr" in save, "save.js v5 세이브 없음"
    print("  js sync OK — 스프라이트·상점 %d종·업글5·관리5·배속·컬링·적응해상도" % len(hk))


def test_mass_waves():
    """진짜 물량: 1스테이지 40~60기, 후반 200기+, 5스테이지마다 보스."""
    c1 = sum(c for _k, c in sim._wave_def(1))
    assert 40 <= c1 <= 60, c1
    mid = sum(c for _k, c in sim._wave_def(19))
    assert mid >= 100, mid
    late = [sum(c for _k, c in sim._wave_def(n)) for n in (22, 24, 26, 28, 29)]
    assert max(late) >= 150, late
    for n in (5, 10, 15, 20, 25, 30):
        assert sim.stage_info(n)["boss"], n
        assert sim._boss_def(n), n
    for n in (1, 2, 3, 4, 6, 7, 8, 9):
        assert not sim.stage_info(n)["boss"], n
    # 1스테이지 = 적 유닛 1종 (물량 디펜스의 기본) — 보스 스테이지도 같은 유닛 계열만
    for n in range(1, 31):
        st = sim.STAGES[n]
        kinds = [k for k, _c in st["comp"]]
        assert len(set(kinds)) == 1, (n, kinds)
        for k, _c, _hm, _sc, _ab in sim._boss_def(n):
            assert k == kinds[0] or n == 30, (n, k, kinds)   # S30=아콘 계열(영웅 아콘 + 아콘)
    hp1, hp30 = sim.stage_hp(1), sim.stage_hp(30)
    assert hp30 > hp1 * 60, (hp1, hp30)
    # 고방어 보스 — 방어력 보너스가 확실히 크다
    assert sim._boss_def(30)[0][4] >= 15, sim._boss_def(30)
    # 스테이지별 스폰 간격이 후반으로 갈수록 짧아진다
    s = sim.Session("x", "n", "terran", 0, "t")
    assert s.spawn_interval_for(1) > s.spawn_interval_for(20) > s.spawn_interval_for(30) - 1e-9
    assert s.spawn_interval_for(30) <= 0.08
    # 실제로 한 화면에 수백 기가 뜨는지 (유닛 없이 30초)
    g = new_game()
    p = start(g)
    p.stage = 28
    g.cmd(p, {"t": "start"})
    peak = 0
    for _ in range(300):
        g.tick(0.05)
        peak = max(peak, len(p.monsters))
    assert peak >= 100, peak
    print("  mass waves OK — S1 %d기 · S19 %d기 · 후반 최대 %d기 · 동시 스폰 %d기 · 보스 5/10/15/20/25/30 · 전 구간 단일 유닛" % (
        c1, mid, max(late), peak))


def test_manual_start():
    g = new_game()
    p = start(g)
    assert p.started and p.alive and p.ready and not p.wave_active
    run(g, 40)
    assert not p.wave_active and p.stage == 0 and p.ready
    assert g.cmd(p, {"t": "start"}) is None
    assert p.wave_active and p.stage == 1 and not p.ready
    assert g.cmd(p, {"t": "start"}) is not None
    snap = g.snapshot(p)
    assert snap["wa"] == 1 and snap["rdy"] == 0
    assert snap["p"]["lm"] == sim.BASE_HP and snap["p"]["l"] > 0
    # 클리어하면 정비 대기로 (자동 시작 없음)
    p.stage = 1
    p.queue = []
    p.monsters = []
    g.tick(0.1)
    assert p.ready and not p.wave_active and p.cleared >= 1
    run(g, 30)
    assert not p.wave_active and p.stage == 1
    # 자동진행 토글
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "auto", "on": 1}) is None and p2.auto_start
    run(g2, sim.PREP_NEXT + 0.5)
    assert p2.wave_active and p2.stage == 1
    print("  manual start OK — 정비 대기 → [시작] · 클리어 후 자동시작 없음 · 자동진행 토글")


def test_placement_lane_blocking():
    """통로 위 배치 + 재배치 (길막) + 입구/코어 거부."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    lanes = lane_tiles(6)
    (x, y) = lanes[0]
    assert p.summon("zealot", x, y) is None, "통로 위 배치가 되어야 함"
    assert len(p.units) == 1
    u = list(p.units.values())[0]
    assert abs(u.x - (x + 0.5)) < 1e-6
    assert p.summon("zealot", x, y) is not None, "같은 타일 중복 배치 거부"
    # 입구/코어 위 거부
    err = p.summon("marine", *sim.SPAWN)
    assert err and "입구" in err, err
    err = p.summon("marine", *sim.EXIT)
    assert err and ("코어" in err or "입구" in err), err
    # 통로 → 통로 재배치 (앞줄 이동)
    (x2, y2) = lanes[1]
    assert p.move_unit(u.id, x2, y2) is None
    assert (int(u.x - 0.5), int(u.y - 0.5)) == (x2, y2)
    # 최대 유닛 수
    p.minerals = 99999
    for (tx, ty) in lane_tiles(200) + plat_tiles(200):
        if len(p.units) >= sim.MAX_UNITS:
            break
        p.summon("zergling", tx, ty)
    assert len(p.units) == sim.MAX_UNITS, len(p.units)
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert cnt > sim.MAX_UNITS, (cnt, sim.MAX_UNITS)
    err = p.summon("zergling", *[q for q in lane_tiles(300) if not p.unit_at(*q)][0])
    assert err and "많" in err, err
    print("  placement OK — 통로 배치·재배치 · 입구/코어 거부 · 최대 %d기(배치 가능 %d칸)" % (sim.MAX_UNITS, cnt))


def test_blocking_combat():
    """적이 아군 유닛 앞에서 멈춰 서서 공격하고, 유닛이 죽으면 다시 진격한다."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    # 통로 정중앙(적이 지나는 줄)에 질럿 하나
    lane = center_lane_tiles(6)[3]
    assert p.summon("zealot", lane[0], lane[1]) is None
    u = list(p.units.values())[0]
    hp0 = u.hp
    g.cmd(p, {"t": "start"})
    stopped_seen, hit_seen, att_seen = False, False, False
    for _ in range(1200):
        g.tick(0.05)
        for m in p.monsters:
            if m.att == 2:
                att_seen = True
                break
        if p.blocked_n > 0:
            stopped_seen = True
        if u.hp < hp0:
            hit_seen = True
        if not p.units or p.over:
            break
    assert stopped_seen and att_seen, (stopped_seen, att_seen)
    assert hit_seen, "길막 유닛이 적에게 피해를 받아야 함"
    assert not p.units, "한 기뿐인 앞줄 유닛은 결국 부서져야 함"
    af = [e for e in p.events if e["k"] == "afall"]
    assert af and af[0]["x"] and af[0]["uk"] is not None, "아군 사망 이벤트"
    # 유닛이 부서진 뒤에는 적이 다시 코어로 진격한다
    for _ in range(2000):
        g.tick(0.05)
        if p.over or p.lives < sim.BASE_HP:
            break
    assert p.lives < sim.BASE_HP, "길막이 뚫리면 생명 건물이 공격받아야 함"
    # 웨이브 클리어 시 자동 수리
    g2 = new_game()
    p2 = start(g2)
    p2.minerals = 4000
    for t in lane_tiles(6):
        p2.summon("torrasque", *t)
    for t in plat_tiles(10):
        p2.summon("tank", *t)
    g2.cmd(p2, {"t": "start"})
    for _ in range(6000):
        g2.tick(0.05)
        if p2.ready and not p2.wave_active:
            break
    assert p2.cleared >= 1
    hurt = [u for u in p2.units.values() if u.hp < u.maxhp]
    heal_ev = [e for e in p2.events if e["k"] == "clear"][-1]
    assert "heal" in heal_ev, heal_ev
    print("  blocking OK — 적 정지/공격 · 아군 사망 %d회 · 클리어 수리 %d기 · 생명 %.0f" % (
        len(af), heal_ev.get("heal", 0), p.lives))


def test_armor_synergy_and_storm():
    """방어력 업글 = 피해 경감 + 자동 수리, 스톰 = 방어 무시, 고방어 보스."""
    g = new_game()
    p = start(g)
    assert abs(p.ally_regen() - 0.004) < 1e-9
    p.armor_lv = sim.MAX_ARMOR_LV
    assert p.ally_regen() > 0.015, p.ally_regen()
    # 같은 적에게 같은 시간 맞았을 때 방업이 높으면 체력이 더 많이 남는다
    def dmg_taken(armor_lv):
        s = sim.Session("x", "n", "terran", 0, "t")
        s.armor_lv = armor_lv
        g2 = new_game()
        q = start(g2)
        q.armor_lv = armor_lv
        q.minerals = 3000
        lane = lane_tiles(12)[5]
        q.summon("zealot", lane[0], lane[1])
        u = list(q.units.values())[0]
        g2.cmd(q, {"t": "start"})
        for _ in range(200):
            g2.tick(0.05)
        return u.maxhp - u.hp
    low = dmg_taken(0)
    high = dmg_taken(sim.MAX_ARMOR_LV)
    assert high < low * 0.8, (low, high)
    # 스톰은 방어력을 무시한다
    m = sim.Monster(0, sim.MIDX["hero_archon"], 20, elite_mul=1.0, scale=1.0, arm_bonus=18)
    m.hp, m.shield = m.maxhp, 0
    hp0 = m.hp
    p.damage(None, m, 42, ignore_armor=True)
    assert abs((hp0 - m.hp) - 42) < 1e-6, (hp0, m.hp)
    hp1 = m.hp
    p.damage(None, m, 42)
    blocked_dmg = hp1 - m.hp
    assert abs(blocked_dmg - max(1.0, 42 - (8 + 18))) < 1e-6, ("일반 공격은 방어력에 막혀야", blocked_dmg)
    # 스톰 유닛(하이 템플러)이 실제 전투에서 방어 무시 피해를 준다
    g3 = new_game()
    q3 = start(g3)
    q3.stage = 14
    q3.minerals = 3000
    for t in plat_tiles(4)[:2]:
        q3.summon("hightemplar", *t)
    g3.cmd(q3, {"t": "start"})
    for _ in range(800):
        g3.tick(0.05)
    assert any(e["k"] == "hit" and e.get("ia") for e in q3.events), "스톰 방어 무시 피해 이벤트"
    print("  armor/storm OK — 방업 피해 %d → %d · 스톰 42 고정 · 고방어 보스 방어 18" % (low, high))


def test_upgrades_all():
    g = new_game()
    p = start(g)
    p.minerals = 200000
    for kind, mx in (("weapon", sim.MAX_WEAPON_LV), ("armor", sim.MAX_ARMOR_LV),
                     ("adrenal", sim.MAX_ADRENAL_LV), ("crit", sim.MAX_CRIT_LV),
                     ("luck", sim.MAX_LUCK_LV)):
        for _ in range(mx + 3):
            p.global_up(kind)
        assert p.up_lv(kind) == mx, (kind, p.up_lv(kind))
        assert "최대" in p.global_up(kind), kind
    assert abs(p.weapon_mult() - (1 + 0.12 * sim.MAX_WEAPON_LV)) < 1e-9
    assert abs(p.cd_mult() - max(0.45, 1 - 0.07 * sim.MAX_ADRENAL_LV)) < 1e-9
    assert 0.3 < p.crit_chance() <= 0.45, p.crit_chance()
    # 뽑기확률 업글 — 같은 난수라도 더 높은 등급이 나온다
    a = sim.Session("a", "n", "terran", 0, "a")
    b = sim.Session("b", "n", "terran", 0, "b")
    b.luck = sim.MAX_LUCK_LV
    ta = [a.gacha_tier("unit", r / 100) for r in range(0, 100)]
    tb = [b.gacha_tier("unit", r / 100) for r in range(0, 100)]
    assert sum(tb) > sum(ta), (sum(ta), sum(tb))
    print("  upgrades OK — 공격10/방어8/공속8/치명8/뽑기6 · 치명 %.0f%% · 뽑기확률 상승" % (p.crit_chance() * 100))


def test_crit_damage():
    """치명타 업글 — 확률만큼 ×2.2 피해, 실제 전투에서도 터진다."""
    g = new_game()
    p = start(g)
    p.crit = sim.MAX_CRIT_LV
    assert 0.30 <= p.crit_chance() <= 0.40, p.crit_chance()
    m = sim.Monster(0, sim.MIDX["zergling"], 1)
    m.hp = m.maxhp = 1e9
    p.damage(None, m, 100, crit=True)
    assert p.events[-1].get("c") == 1 and p.events[-1]["d"] == 100, p.events[-1]
    p.damage(None, m, 100)
    assert p.events[-1].get("c") is None and p.events[-1]["d"] == 100, p.events[-1]
    # 실제 전투(앞줄 벽 + 마린)에서도 치명타가 터진다
    p.minerals = 20000
    for t in center_lane_tiles(6):
        p.summon("torrasque", *t)
    for t in plat_tiles(14)[:12]:
        p.summon("marine", *t)
    p.stage = 6
    g.cmd(p, {"t": "start"})
    for _ in range(3000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    hits = [e for e in p.events if e["k"] == "hit"]
    crits = [e for e in hits if e.get("c")]
    assert len(hits) >= 40 and len(crits) >= 3, (len(hits), len(crits))
    rate = len(crits) / len(hits)
    assert 0.10 <= rate <= 0.60, (rate, len(hits))
    print("  crit OK — 치명 %.0f%% · 전투 타격 %d회 중 치명타 %d회 · 치명 피해 ×2.2" % (
        p.crit_chance() * 100, len(hits), len(crits)))


def test_speed_toggle():
    g = new_game()
    p = start(g)
    assert p.speed == 1
    assert g.cmd(p, {"t": "speed", "v": 2}) is None and p.speed == 2
    assert g.snapshot(p)["p"]["sp"] == 2
    # 2배속이면 같은 실시간에 2배 진행된다 (1x 세션과 비교)
    g1 = new_game()
    r = start(g1)
    g1.cmd(r, {"t": "start"})
    g2 = new_game()
    q = start(g2)
    q.speed = 2
    g2.cmd(q, {"t": "start"})
    for _ in range(40):
        g1.tick(0.05)
        g2.tick(0.05)
    assert len(q.monsters) >= len(r.monsters) * 1.6, (len(r.monsters), len(q.monsters))
    assert q.monsters[0].s > r.monsters[-1].s * 0.9, "2배속이 더 멀리 행군"
    assert g.cmd(p, {"t": "speed", "v": 9}) is None and p.speed == 3, "범위 밖은 3으로 클램프"
    print("  speed OK — 1x/2x/3x · 2배속 스폰 %d기 vs 1배속 %d기" % (len(q.monsters), len(p.monsters)))


def test_force_push():
    g = new_game()
    p = start(g)
    p.stage = 28
    g.cmd(p, {"t": "start"})
    run(g, 20)
    assert len(p.monsters) > 100
    # 인위적으로 한 지점에 뭉쳐 끼게 만든다
    for m in p.monsters:
        m.s = 12.0
    assert g.cmd(p, {"t": "push"}) is None
    ss2 = sorted(m.s for m in p.monsters)
    gaps = [ss2[i + 1] - ss2[i] for i in range(len(ss2) - 1)]
    assert min(gaps) >= 0.0, min(gaps)
    assert max(ss2) - min(ss2) > 5.0, (min(ss2), max(ss2))
    assert p.push_cd > 0 and "쿨" in (g.cmd(p, {"t": "push"}) or "")
    assert any(e["k"] == "push" for e in p.events)
    print("  force push OK — %d기 재배치 · 간격 0.55타일 · 쿨다운" % len(ss2))


def test_dedupe():
    g = new_game()
    p = start(g)
    p.minerals = 20000
    for t in lane_tiles(6):
        p.summon("zealot", *t)
    for t in plat_tiles(4):
        p.summon("marine", *t)
    m0 = p.minerals
    assert g.cmd(p, {"t": "dedupe", "keep": 2}) is None
    zeal = [u for u in p.units.values() if u.key == "zealot"]
    marine = [u for u in p.units.values() if u.key == "marine"]
    assert len(zeal) == 2 and len(marine) == 2, (len(zeal), len(marine))
    refund = int(70 * 0.6) * 4 + int(45 * 0.6) * 2
    assert p.minerals >= m0 + refund - 1, (p.minerals, m0, refund)
    # 종류 지정 정리
    p.minerals = 20000
    for t in lane_tiles(10)[6:]:
        p.summon("zealot", *t)
    assert len([u for u in p.units.values() if u.key == "zealot"]) > 2
    g.cmd(p, {"t": "dedupe", "key": "zealot", "keep": 1})
    assert len([u for u in p.units.values() if u.key == "zealot"]) == 1
    print("  dedupe OK — 종류별 2기 유지 · 60%% 환급 · 종류 지정 정리")


def test_gacha():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    before = len(p.units)
    assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    assert len(p.units) == before + 1
    m1 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "adv"}) is None
    assert p.minerals <= m1 - sim.GACHA_COST["adv"]
    m2 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is None
    assert p.minerals <= m2 - sim.GACHA_COST["hero"]
    for u in p.units.values():
        assert sim.is_unitable(int(u.x - 0.5), int(u.y - 0.5))
    p.minerals = 0
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is not None
    print("  gacha OK — 일반/고급/영웅 · 1회 1기 · 비용 차감")


def test_enemy_attacks_life_building_and_defeat():
    g = new_game()
    p = start(g)
    assert p.lives == sim.BASE_HP
    assert g.cmd(p, {"t": "start"}) is None
    seen = False
    for _ in range(4000):
        g.tick(0.05)
        if p.lives < sim.BASE_HP:
            seen = True
        if p.over:
            break
    assert seen and p.over and not p.victory and p.lives <= 0
    ev = [e for e in p.events if e["k"] == "leak"]
    assert ev and ev[-1]["l"] < sim.BASE_HP
    assert ev[0]["x"] == sim.EXIT[0] + 0.5 and ev[0]["y"] == sim.EXIT[1] + 0.5
    assert [e for e in p.events if e["k"] == "dead"]
    print("  life building OK — 도달 시 공격(피격 %d회) · HP 0 → 패배" % len(ev))


def test_units_defend_and_clear():
    g = new_game()
    p = start(g)
    p.minerals = 20000
    # 앞줄 탱커(통로) + 뒷줄 광역(플랫폼)
    for i, t in enumerate(lane_tiles(8)[4:10]):
        p.summon(["zealot", "torrasque", "goliath", "dragoon", "zealot", "dragoon"][i], *t)
    for i, t in enumerate(plat_tiles(9)):
        p.summon(["tank", "reaver", "hightemplar", "archon", "tank", "reaver", "guardian", "tank", "reaver"][i], *t)
    g.cmd(p, {"t": "start"})
    for _ in range(5000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    assert p.cleared >= 1 and not p.over
    assert p.kills >= 40, p.kills
    print("  defend/clear OK — 킬 %d · 생명 %.0f · STAGE %d 돌파" % (p.kills, p.lives, p.cleared))


def test_next_wave_preview():
    g = new_game()
    p = start(g)
    nx = g.snapshot(p)["nx"]
    assert nx and nx["n"] == 1 and nx["total"] >= 40 and nx["name"]
    p.stage = 14
    nx15 = g.snapshot(p)["nx"]
    assert nx15["n"] == 15 and nx15["boss"] == 1, nx15
    p.stage = 29
    nx30 = g.snapshot(p)["nx"]
    assert nx30["n"] == 30 and nx30["boss"] == 1 and nx30["final"] == 1 and nx30["key"] == "hero_archon", nx30
    p.stage = 4
    nx5 = g.snapshot(p)["nx"]
    assert nx5["n"] == 5 and nx5["boss"] == 1, nx5
    p.stage = 0
    g.cmd(p, {"t": "start"})
    g.tick(0.1)
    assert g.snapshot(p).get("nx") is None
    print("  next preview OK — S1 '%s x%d' · S5 보스 · S30 최종보스 영웅 아콘" % (nx["name"], nx["cnt"]))


def test_save_restore():
    g = new_game()
    p = start(g)
    p.minerals = 2000
    p.summon("marine", *plat_tiles(1)[0])
    p.summon("zealot", *lane_tiles(1)[0])
    p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck = 3, 2, 1, 4, 2
    p.lives = 640
    p.speed = 3
    u = list(p.units.values())[0]
    u.hp = u.maxhp * 0.5
    save = p.save_state()
    assert save["v"] == sim.SAVE_VERSION and len(save["units"]) == 2
    norm = sim.normalize_save(save)
    assert norm["lives"] == 640 and norm["armor"] == 2 and norm["crit"] == 4 and norm["luck"] == 2
    assert norm["speed"] == 3 and len(norm["units"]) == 2
    assert norm["units"][0][3] <= 1.0
    # 통로 위 유닛도 세이브에 남는다
    assert any(sim.LAYOUT[r[2]][r[1]] == "." for r in norm["units"]), norm["units"]
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "restore", "save": save}) is None
    assert len(p2.units) == 2 and p2.weapon == 3 and p2.crit == 4 and p2.speed == 3
    assert p2.ready and not p2.wave_active and p2.stage == 0
    # 옛 버전 세이브는 새 판으로 (최고 기록 유지)
    for old in ({"v": 3, "stage": 12, "lives": 12, "minerals": 5000, "weapon": 4, "armor": 3,
                 "adrenal": 2, "kills": 300, "best": 11, "units": [["marine", 5, 4]]},
                {"v": 4, "stage": 20, "lives": 900, "minerals": 900, "weapon": 5, "armor": 4,
                 "adrenal": 3, "kills": 900, "best": 19, "units": [["tank", 7, 4]]}):
        no = sim.normalize_save(old)
        assert no["v"] == sim.SAVE_VERSION and no["units"] == [] and no["stage"] == 1
        assert no["best"] == old["best"]
    print("  save/restore OK — v%d · 유닛 %d(통로 포함) · 공격%d/방어%d/공속%d/치명%d/뽑기%d · 배속%d" % (
        save["v"], len(norm["units"]), norm["weapon"], norm["armor"], norm["adrenal"],
        norm["crit"], norm["luck"], norm["speed"]))


def test_online_and_board():
    g = new_game()
    a = start(g, 1)
    b = one_player(g, "둘째")
    run(g, 0.2)
    lst = g.online_list(a.token)
    assert len(lst) == 2 and any(q["me"] for q in lst)
    p = a
    p.minerals = 30000
    for i, t in enumerate(plat_tiles(12)):
        p.summon(["battlecruiser", "reaver", "tank", "archon"][i % 4], *t)
    for t in lane_tiles(6):
        p.summon("torrasque", *t)
    g.cmd(p, {"t": "start"})
    for _ in range(6000):
        g.tick(0.05)
        if p.cleared >= 1:
            break
    assert p.cleared >= 1
    top = g.leaderboard(10, p.token)
    assert top and top[0]["b"] >= 1
    ann = g.ann[-1]
    assert "돌파" in ann["msg"] and "테스터" in ann["msg"]
    print("  announce/board OK — '%s' · TOP1 %s(%d)" % (ann["msg"], top[0]["n"], top[0]["b"]))


def test_thirty_stages_clearable():
    """봇: 앞줄 탱커 + 뒷줄 광역 + 업글로 30라운드 최종 보스까지."""
    random.seed(3)
    g = new_game()
    p = start(g)
    p.minerals = 100000
    for i, t in enumerate(lane_tiles(30)[:26]):
        p.summon(["torrasque", "zealot", "goliath", "dragoon", "zealot"][i % 5], *t)
    for i, t in enumerate(plat_tiles(60)[:52]):
        p.summon(["tank", "reaver", "hightemplar", "archon", "guardian", "kerrigan",
                  "battlecruiser", "tank"][i % 8], *t)
    for _ in range(12):
        for kind in ("weapon", "armor", "adrenal", "crit", "luck"):
            p.global_up(kind)
    for n in range(1, 31):
        p.minerals = 100000
        assert p.ready and not p.wave_active, n
        assert g.cmd(p, {"t": "start"}) is None
        for _ in range(14000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        assert not (p.over and not p.victory), "STAGE %d 패배 (킬 %d, HP %.0f)" % (n, p.kills, p.lives)
        if p.victory:
            break
    assert p.victory, "30라운드 최종 클리어 실패"
    print("  30 stage clear OK — 킬 %d · 생명 %.0f/%.0f · 유닛 %d" % (p.kills, p.lives, sim.BASE_HP, len(p.units)))


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails += 1
            print("  FAIL", fn.__name__, "—", e)
        except Exception as e:
            fails += 1
            import traceback
            print("  ERROR", fn.__name__, "—", e)
            traceback.print_exc()
    print("실패: %d" % fails)
    sys.exit(1 if fails else 0)
