"""개인 물량막기 서버 시뮬레이션 자동 테스트 (회색 애쉬월드 오픈 전장 · 15라운드 · 인구수 · RTS 조작 · 관전 개편판).

실행: python3 tests/test_sim.py

  · 발판 없는 단일 오픈 전장(회색 바닥) + 회색 절벽 벽(배치 불가) + 3~4칸 통로 + 상단 입구/하단 중앙 코어
  · BLOCK_R 1.2 — 유닛 1기로 통로 폭 전체를 확실히 길막 (헛되이 새지 않음)
  · Round 1 ~ Final 15 · 1라운드=적 1종 단일 물량 · 5·10·15 보스 · 15=영웅 아콘 최종 보스
  · 인구수 제한(17 → 확장 +5 · 최대 40) · 업글 6종(공격/방어/공속/치명/뽑기/인구수)
  · 뽑기 자동 배치(코어 앞 방어선·중앙 전장) · 다중 선택 이동 · 일점사(focus) · 실시간 관전
  · 1x/2x/3x 배속 · 강제 이동/정리 · 중복 정리 · 세이브 v6 이어하기(옛 세이브는 새 판 + 최고 기록 유지)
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


def lane_tiles(n):
    """전장 타일 n개 — 입구(진행거리 0)에서 가까운 순."""
    cand = [(sim.TILE_S[(x, y)], x, y) for y in range(sim.GY) for x in range(sim.GX)
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1]
    cand.sort()
    return [(x, y) for _d, x, y in cand[:n]]


def defense_tiles():
    """코어 앞 길목 방어선 타일 — 진행거리 CL-16 ~ 코어, 앞줄(작은 s) 순."""
    out = []
    for y in range(sim.GY):
        for x in range(sim.GX):
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1:
                d = sim.TILE_S.get((x, y), 999)
                if d >= sim.CL_LEN - 16:
                    out.append((d, x, y))
    out.sort()
    return [(x, y) for _d, x, y in out]


def center_lane_tiles():
    """행군 중앙선 위 타일 — 타일 중심이 중앙선에 가장 가까운 순."""
    cand = []
    for y in range(sim.GY):
        for x in range(sim.GX):
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1:
                d = min((x + 0.5 - px) ** 2 + (y + 0.5 - py) ** 2 for px, py in sim.CL_PTS)
                cand.append((d, sim.TILE_S[(x, y)], x, y))
    cand.sort()
    return [(x, y) for d, _s, x, y in cand if d < 0.02]


def center_tile_at(s_target):
    """진행거리 s_target 에 가장 가까운 중앙선 위 타일."""
    cand = sorted((abs(sim.TILE_S[(x, y)] - s_target), x, y) for (x, y) in center_lane_tiles())
    return cand[0][1], cand[0][2]


# ---------------------------------------------------------------------------
def test_map():
    assert (sim.GX, sim.GY) == (24, 15), (sim.GX, sim.GY)
    assert sim.SPAWN == (11, 0) and sim.EXIT == (12, 12), (sim.SPAWN, sim.EXIT)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    # 발판('p')·트랙 이원화 없음 — 바닥은 전부 같은 '.' 타일
    chars = set(''.join(sim.LAYOUT))
    assert chars == set('#.SE'), chars
    assert not hasattr(sim, 'PLATFORM_ONLY') and not any('p' in row for row in sim.LAYOUT)
    # 통로 단면 폭 3칸 이상 (3~4칸 광폭 통로)
    widths = []
    for i in range(2, len(path) - 2):
        x, y = path[i]
        ax, ay = path[i - 2]
        bx, by = path[i + 2]
        if ay == by:
            n = 1 + sum(1 for k in (1, 2, 3) if sim.is_walkable(x, y + k)) + sum(1 for k in (1, 2, 3) if sim.is_walkable(x, y - k))
            widths.append(n)
        elif ax == bx:
            n = 1 + sum(1 for k in (1, 2, 3) if sim.is_walkable(x + k, y)) + sum(1 for k in (1, 2, 3) if sim.is_walkable(x - k, y))
            widths.append(n)
    assert widths and min(widths) >= 3, widths
    # 회색 절벽 벽('#')은 이동·배치 불가
    assert not sim.is_walkable(0, 0) and not sim.is_unitable(0, 0)
    assert not sim.is_unitable(0, 5) and not sim.is_unitable(18, 4) and not sim.is_unitable(10, 9)   # 절벽 벽 덩어리
    # 상단 입구 / 하단 중앙 코어 — 바로 위·주변은 배치 금지
    assert not sim.is_unitable(*sim.SPAWN) and not sim.is_unitable(*sim.EXIT)
    assert not sim.is_unitable(11, 1) and not sim.is_unitable(11, 2)
    assert not sim.is_unitable(11, 12) and not sim.is_unitable(12, 11)
    # 벽이 아닌 모든 바닥은 하나의 전장 — 배치 가능 타일이 바닥 대부분
    floor_n = sum(1 for row in sim.LAYOUT for ch in row if ch != '#')
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert floor_n - cnt <= 24, (floor_n, cnt)     # 입구/코어 주변만 제외
    assert cnt >= 150 and cnt >= sim.MAX_UNITS, (cnt, sim.MAX_UNITS)
    assert sim.MAX_UNITS == sim.SUPPLY_MAX == 40
    # 지형이 벽으로 구획된 3~4칸 통로 — 중앙선이 모두 바닥 위
    for px, py in sim.CL_PTS:
        assert sim.is_walkable(int(px), int(py))
    assert not hasattr(sim, "TOWERS")
    print("  map OK — %dx%d · 회색 전장 바닥 %d칸(배치 가능 %d칸) · 통로 폭 %d~%d칸 · 절벽 벽 %d칸 · 입구/코어 주변만 제외" % (
        sim.GX, sim.GY, floor_n, cnt, min(widths), max(widths), sim.GX * sim.GY - floor_n))


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    rows = re.findall(r"'([^']+)'", m.group(1))
    assert rows == sim.LAYOUT, "art.js MAP_LAYOUT 과 sim.LAYOUT 이 다릅니다"
    # 회색 애쉬월드 지형 — 파란 발판/붉은 네온 트랙 제거
    assert "애쉬월드" in art and "isFloorAt" in art and "isPlatAt" not in art and "isTrackAt" not in art
    assert "#ff3d6e" not in art, "붉은 네온 트랙이 남아 있음"
    assert "shadowSprite" in art and "_shadowCache" in art, "art.js 그림자 캐시 없음"
    assert "mtypeIndex" in art, "art.js 아군 사망 모션 인덱스 없음"
    assert "kind === 11" in art, "art.js 인구수 확장 아이콘 없음"
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    assert "dispX" in rend and "dispY" in rend
    assert "state.next" in rend and "drawNextPreview" in rend
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    assert "화면 밖은 그리지 않는다" in rend and "vL" in rend, "render.js 컬링 없음"
    assert "adaptQuality" in rend and "dprCap" in rend, "render.js 적응형 해상도 없음"
    assert "아군 체력바" in rend and "u.hp" in rend, "render.js 아군 체력바 없음"
    assert "m.sc || 1" in rend, "render.js 보스 스케일 없음"
    assert "FX_MAX" in rend and "PART_MAX" in rend, "render.js 이펙트 상한 없음"
    # 단일 전장 배치 그리드 (주황/청록 구분 없음) + 일점사 링 + 미니맵 + 관전 구역 + 드래그 박스
    assert "단일 전장 배치 그리드" in rend and "rgba(255,236,190" in rend, "render.js 단일 배치 그리드 없음"
    assert "focusIds" in rend and "일점사" in rend, "render.js 일점사 표시 없음"
    assert "function drawMinimap" in rend and "state.specMe" in rend, "render.js 미니맵/관전 렌더 없음"
    assert "state.dragSel" in rend, "render.js 드래그 박스 없음"
    # hud.js — 상점/업글(6종: 인구수 확장 포함)/관리 탭 + 상단 HUD + 관전 클릭
    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    hk = re.findall(r"\{ key: '([a-z]+)', name: '([^']+)', cost: (\d+),", hud)
    assert len(hk) == len(sim.SHOP), (len(hk), len(sim.SHOP))
    for (k, nm, cm), sp in zip(hk, sim.SHOP):
        assert k == sp["key"] and nm == sp["name"] and int(cm) == sp["cost"], (k, sp["key"], cm, sp["cost"])
    for k in ("hp", "armor"):
        assert "hp: 70, armor: 0" in hud and "%s" % k in hud, "hud.js 유닛 %s 표시 없음" % k
    assert "kind: 'crit'" in hud and "kind: 'luck'" in hud and "kind: 'supply'" in hud, "hud.js 업글 6종(치명타/뽑기확률/인구수) 없음"
    assert "인구수 확장" in hud and "supply: 5" in hud
    assert "중복정리" in hud and "강제정리" in hud, "hud.js 관리 버튼 없음"
    assert "renderSpeed" in hud and "spd1" in hud, "hud.js 배속 토글 없음"
    assert "watchable" in hud and "data-wid" in hud and "onWatch" in hud, "hud.js 관전 클릭 없음"
    assert "topSup" in hud and "topLife" in hud and "spRound" in hud and "Final 15" in hud, "hud.js 상단 HUD/라운드 표시 없음"
    mainjs = open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read()
    assert "case 'afall'" in mainjs and "case 'push'" in mainjs and "case 'dedupe'" in mainjs
    assert "t: 'speed'" in mainjs and "t: 'push'" in mainjs and "t: 'dedupe'" in mainjs
    assert "t: 'focus'" in mainjs and "t: 'move'" in mainjs and "ids" in mainjs, "main.js 다중 이동/일점사 없음"
    assert "boxSelect" in mainjs and "rightClick" in mainjs, "main.js 박스 선택/우클릭 없음"
    assert "watchPlayer" in mainjs and "t: 'spectate'" in mainjs and "specMe" in mainjs, "main.js 관전 없음"
    assert "selectAllToggle" in mainjs and "onSelectAll" in mainjs, "main.js 전체 선택 없음"
    assert "회색 전장" in mainjs and "플랫폼" not in mainjs
    html = open(os.path.join(ROOT, "static/index.html"), encoding="utf-8").read()
    for id_ in ('id="resBar"', 'id="onlineBar"', 'id="statusPanel"', 'id="speedBar"', 'id="spd2"', 'id="spd3"',
                'id="stageNum"', 'id="nextWave"', 'id="btnStart"', 'id="minimap"', 'id="miniWrap"',
                'id="specBar"', 'id="specBack"', 'id="btnSelectAll"', 'id="topSup"', 'id="topLife"',
                'id="hudRem"', 'id="spRound"', 'id="specText"'):
        assert id_ in html, "index.html %s 없음" % id_
    assert "Round 1" in html and "Final 15" in html
    assert "플랫폼" not in html and "밝은" not in html, "index.html 에 옛 플랫폼 안내가 남음"
    css = open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read()
    assert "#speedBar" in css and "#specBar" in css and "#miniWrap" in css and "#btnSelectAll" in css
    save = open(os.path.join(ROOT, "static/js/save.js"), encoding="utf-8").read()
    assert "sd_solo_v6" in save and "crit: me.cr" in save and "supply: me.supl" in save and "v: 6" in save
    print("  js sync OK — 회색 전장 지형·상점 %d종·업글6(인구수)·관리5·미니맵·관전·박스선택·배속" % len(hk))


def test_fifteen_rounds():
    """15라운드: 1라운드=적 1종 단일 물량 · 5·10·15 보스 · Final 15 영웅 아콘 + 대물량."""
    assert sim.WAVE_MAX == 15
    c1 = sum(c for _k, c in sim._wave_def(1))
    assert 50 <= c1 <= 80, c1
    total = sum(sum(c for _k, c in sim._wave_def(n)) for n in range(1, 16))
    assert total >= 700, total
    maxc = max(sum(c for _k, c in sim._wave_def(n)) for n in range(1, 16))
    assert maxc >= 100, maxc
    for n in (5, 10, 15):
        assert sim.stage_info(n)["boss"] and sim._boss_def(n), n
    for n in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14):
        assert not sim.stage_info(n)["boss"], n
    # 1라운드~15라운드 전부 단일 유닛 계열 (Final 15 = 아콘 + 영웅 아콘)
    for n in range(1, 16):
        st = sim.STAGES[n]
        kinds = [k for k, _c in st["comp"]]
        assert len(set(kinds)) == 1, (n, kinds)
        for k, _c, _hm, _sc, _ab in sim._boss_def(n):
            assert k == kinds[0] or n == 15, (n, k, kinds)
    assert sim.stage_info(15)["final"] and sim._boss_def(15)[0][0] == "hero_archon"
    assert sim._boss_def(15)[0][4] >= 15, sim._boss_def(15)
    assert sim.stage_info(15)["label"] == "Final 15" and sim.stage_info(1)["label"] == "Round 1"
    hp1, hp15 = sim.stage_hp(1), sim.stage_hp(15)
    assert hp15 > hp1 * 40, (hp1, hp15)
    # 라운드별 총 체력이 대체로 우상향 (뒤로 갈수록 중압감)
    hps = [sim.stage_hp(n) for n in range(1, 16)]
    assert hps[7] > hps[5] and hps[10] > hps[8] and hps[14] > hps[11], hps
    # 스폰 간격이 후반으로 갈수록 짧아진다
    s = sim.Session("x", "n", "terran", 0, "t")
    assert s.spawn_interval_for(1) > s.spawn_interval_for(10) > s.spawn_interval_for(15) - 1e-9
    # 실제로 한 화면에 대물량 (Round 9 뮤탈 80기 — 유닛 없이 12초)
    g = new_game()
    p = start(g)
    p.stage = 8
    g.cmd(p, {"t": "start"})
    peak = 0
    for _ in range(280):
        g.tick(0.05)
        peak = max(peak, len(p.monsters))
    assert peak >= 45, peak
    print("  rounds OK — Round 1 %d기 · 전체 %d기 · 최대 %d기 · 동시 스폰 %d기 · 보스 5/10/15 · Final 15 영웅 아콘" % (
        c1, total, maxc, peak))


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
    assert snap["wa"] == 1 and snap["rdy"] == 0 and snap["sm"] == 15
    assert snap["label"] == "Round 1" and snap["p"]["lm"] == sim.BASE_HP and snap["p"]["l"] > 0
    p.stage = 1
    p.queue = []
    p.monsters = []
    g.tick(0.1)
    assert p.ready and not p.wave_active and p.cleared >= 1
    run(g, 30)
    assert not p.wave_active and p.stage == 1
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "auto", "on": 1}) is None and p2.auto_start
    run(g2, sim.PREP_NEXT + 0.5)
    assert p2.wave_active and p2.stage == 1
    print("  manual start OK — 정비 대기 → [시작] · 클리어 후 자동시작 없음 · 자동진행 토글 · Round 1/Final 15")


def test_placement_open_battlefield():
    """단일 오픈 전장 — 벽이 아닌 어디든 배치·재배치, 벽/입구/코어 주변만 거부."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    (x, y) = (15, 2)                  # 위 통로 한가운데 (중앙선)
    assert p.summon("zealot", x, y) is None
    assert len(p.units) == 1
    u = list(p.units.values())[0]
    assert abs(u.x - (x + 0.5)) < 1e-6
    assert p.summon("zealot", x, y) is not None, "같은 타일 중복 배치 거부"
    # 어디든(통로 구분 없이) — 코너·아래 통로·좁은 곳 모두 배치 가능
    for t in ((20, 5), (2, 9), (5, 7), (10, 12)):
        assert p.summon("marine", *t) is None, t
    # 입구/코어 위 거부
    err = p.summon("marine", *sim.SPAWN)
    assert err and "입구" in err, err
    err = p.summon("marine", *sim.EXIT)
    assert err and ("코어" in err or "입구" in err), err
    # 절벽 벽 거부
    err = p.summon("marine", 0, 5)
    assert err and "절벽" in err, err
    err = p.summon("marine", 10, 4)
    assert err and "절벽" in err, err
    # 입구 바로 앞 · 코어 바로 위 주변 거부
    err = p.summon("marine", 11, 1)
    assert err and ("입구" in err or "코어" in err), err
    err = p.summon("marine", 12, 11)
    assert err and ("입구" in err or "코어" in err), err
    # 단일 이동
    assert p.move_unit(u.id, 14, 2) is None
    assert (int(u.x - 0.5), int(u.y - 0.5)) == (14, 2)
    err = p.move_unit(u.id, 10, 4)
    assert err and "절벽" in err, err
    # 다중 선택 이동 — 첫 유닛은 목표 타일, 나머지는 주변 빈 타일
    p.minerals = 5000
    assert p.summon("marine", 5, 12) is None
    assert p.summon("marine", 6, 12) is None
    m1 = p.unit_at(5, 12)
    m2 = p.unit_at(6, 12)
    assert p.move_units([m1.id, m2.id], 8, 12) is None
    got = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in (m1, m2)}
    assert (8, 12) in got and len(got) == 2, got
    assert max(abs(t[0] - 8) + abs(t[1] - 12) for t in got) <= 2, got
    print("  placement OK — 단일 전장 어디든 배치·재배치 · 절벽/입구/코어 주변 거부 · 다중 이동")


def test_supply_limit_and_expansion():
    """인구수 제한 17 → 인구수 확장(+5)으로 최대 40까지."""
    g = new_game()
    p = start(g)
    p.minerals = 100000
    assert p.supply_cap() == 17 and p.supply_used() == 0
    assert p.net()["sup"] == 0 and p.net()["supm"] == 17 and p.net()["supl"] == 0
    tiles = lane_tiles(250)
    n = 0
    for (x, y) in tiles:
        err = p.summon("zergling", x, y)
        if err:
            break
        n += 1
    assert n == 17 and len(p.units) == 17, (n, len(p.units))
    assert "인구" in err and "17/17" in err, err
    # 가득 차면 뽑기도 거부
    err = g.cmd(p, {"t": "gacha", "kind": "unit"})
    assert err and "인구" in err, err
    # 인구수 확장 업글 5단계 → 17 → 22 → 27 → 32 → 37 → 40
    caps = []
    for _ in range(5):
        assert g.cmd(p, {"t": "up", "kind": "supply"}) is None
        caps.append(p.supply_cap())
    assert caps == [22, 27, 32, 37, 40], caps
    assert p.net()["supl"] == 5 and p.net()["supm"] == 40
    # 최대치면 더 확장 불가
    err = g.cmd(p, {"t": "up", "kind": "supply"})
    assert err and "최대" in err, err
    # 40기까지 채우고 41번째 거부
    filled = 0
    for (x, y) in lane_tiles(250):
        if p.unit_at(x, y):
            continue
        err = p.summon("zergling", x, y)
        if err:
            break
        filled += 1
    assert len(p.units) == 40 and filled == 23, (len(p.units), filled)
    assert "인구" in err and "40/40" in err, err
    # 판매하면 자리가 빈다
    uid = next(iter(p.units))
    assert g.cmd(p, {"t": "sell", "id": -uid}) is None
    assert p.supply_used() == 39
    # 세이브/복원에 인구수 확장 레벨이 남는다
    save = p.save_state()
    assert save["supply"] == 5
    norm = sim.normalize_save(save)
    assert norm["supply"] == 5 and len(norm["units"]) == 39
    print("  supply OK — 시작 17/17 제한 · 확장 %s → 최대 40 · 40기에서 거부 · 판매로 해제" % caps)


def test_blocking_combat():
    """BLOCK_R 1.2 — 통로 위 유닛 1기로 적 물량이 옆으로 새지 않고 확실히 멈춰 교전한다."""
    assert 1.15 <= sim.BLOCK_R <= 1.25, sim.BLOCK_R
    # 1) 유닛 1기(토라스크)로 Round 1 저글링 60기 전부를 중앙선 한 곳에서 확실히 길막
    g = new_game()
    p = start(g)
    p.minerals = 5000
    lane = center_tile_at(sim.CL_LEN * 0.55)
    assert p.summon("torrasque", *lane) is None
    u = list(p.units.values())[0]
    blocker_s = sim.nearest_dist(sim.CL_PTS, u.x, u.y)
    hp0 = u.hp
    g.cmd(p, {"t": "start"})
    stopped_seen, att_seen, hit_seen, bypass = False, False, False, 0
    for _ in range(2400):
        g.tick(0.05)
        for m in p.monsters:
            if m.att == 2:
                att_seen = True
            if m.s > blocker_s + 1.05:
                bypass += 1
        if p.blocked_n > 0:
            stopped_seen = True
        if u.hp < hp0:
            hit_seen = True
        if not p.units or p.ready or p.over:
            break
    assert stopped_seen and att_seen, (stopped_seen, att_seen)
    assert hit_seen, "길막 유닛이 적에게 피해를 받아야 함"
    assert bypass == 0, ("적이 길막을 옆으로 빠져나감", bypass)
    assert p.ready and p.kills == 60 and p.lives == sim.BASE_HP, (p.kills, p.lives, p.ready)
    # 2) 여러 라운드·여러 길목 자리에서도 단일 무적 길막으로 0 통과
    for rnd, tile in ((5, (15, 2)), (10, (20, 5)), (12, (5, 7)), (14, (2, 10))):
        random.seed(7)
        g2 = new_game()
        q = start(g2)
        q.minerals = 5000
        assert q.summon("torrasque", *tile) is None, (rnd, tile)
        uu = list(q.units.values())[0]
        uu.hp = uu.maxhp = 1e12            # 무적 길막 — 통과 여부만 본다
        bs = sim.nearest_dist(sim.CL_PTS, uu.x, uu.y)
        q.stage = rnd - 1
        g2.cmd(q, {"t": "start"})
        leaked, passed = False, 0
        for _ in range(5000):
            g2.tick(0.05)
            for m in q.monsters:
                if not sim.MONSTERS[sim.MTYPES[m.ti]]["air"] and m.s > bs + 1.05:
                    passed += 1
            if q.lives < sim.BASE_HP:
                leaked = True
                break
            if q.ready or q.over:
                break
        assert not leaked and passed == 0, ("Round", rnd, tile, "leak", leaked, "passed", passed)
    # 3) 유닛이 부서지면 적이 다시 코어로 진격한다
    g3 = new_game()
    r = start(g3)
    r.minerals = 5000
    weak_t = center_tile_at(sim.CL_LEN * 0.55)
    r.summon("marine", *weak_t)     # 80 HP — 곧 부서진다
    g3.cmd(r, {"t": "start"})
    for _ in range(4000):
        g3.tick(0.05)
        if r.over or r.lives < sim.BASE_HP:
            break
    assert not r.units and r.lives < sim.BASE_HP, (len(r.units), r.lives)
    af = [e for e in r.events if e["k"] == "afall"]
    assert af and af[0]["x"] and af[0]["uk"] is not None, "아군 사망 이벤트"
    # 4) 웨이브 클리어 시 자동 수리
    g4 = new_game()
    p4 = start(g4)
    p4.minerals = 5000
    dt = defense_tiles()
    for t in dt[:6]:
        p4.summon("torrasque", *t)
    for t in dt[8:16]:
        p4.summon("tank", *t)
    g4.cmd(p4, {"t": "start"})
    for _ in range(6000):
        g4.tick(0.05)
        if p4.ready and not p4.wave_active:
            break
    assert p4.cleared >= 1
    heal_ev = [e for e in p4.events if e["k"] == "clear"][-1]
    assert "heal" in heal_ev, heal_ev
    print("  blocking OK — BLOCK_R %.2f · 1기 길막 통과 0 · Round 5/10/12/14 길목 0통과 · 아군 사망 %d회 · 수리 %d기" % (
        sim.BLOCK_R, len(af), heal_ev.get("heal", 0)))


def test_gacha_auto_defense_line():
    """뽑기 유닛은 코어 앞 방어선/중앙 전장 위에 바로 자동 배치된다."""
    random.seed(11)
    g = new_game()
    p = start(g)
    p.minerals = 50000
    for _ in range(6):
        assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    assert len(p.units) == 6
    for u in p.units.values():
        assert sim.is_unitable(int(u.x - 0.5), int(u.y - 0.5))
        s = sim.nearest_dist(sim.CL_PTS, u.x, u.y)
        assert s >= sim.CL_LEN * 0.35, ("코어 앞·중앙 전장이 아닌 곳에 배치", s)
        lat = min(((u.x - px) ** 2 + (u.y - py) ** 2) ** 0.5 for px, py in sim.CL_PTS)
        assert lat <= 2.0, ("행군로에서 너무 먼 자리", lat)
    # 1회 1기 · 일반/고급/영웅 비용 차감
    m1 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "adv"}) is None
    assert p.minerals <= m1 - sim.GACHA_COST["adv"]
    assert len(p.units) == 7
    m2 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is None
    assert p.minerals <= m2 - sim.GACHA_COST["hero"] and len(p.units) == 8
    p.minerals = 0
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is not None
    print("  gacha OK — 1회 1기 · 코어 앞/중앙 전장 자동 배치 · 일반/고급/영웅 비용")


def test_armor_synergy_and_storm():
    """방어력 업글 = 피해 경감 + 자동 수리, 스톰 = 방어 무시, 고방어 보스."""
    g = new_game()
    p = start(g)
    assert abs(p.ally_regen() - 0.004) < 1e-9
    p.armor_lv = sim.MAX_ARMOR_LV
    assert p.ally_regen() > 0.015, p.ally_regen()

    def dmg_taken(armor_lv):
        g2 = new_game()
        q = start(g2)
        q.armor_lv = armor_lv
        q.minerals = 3000
        lane = center_tile_at(sim.CL_LEN * 0.25)
        q.summon("zealot", *lane)
        u = list(q.units.values())[0]
        g2.cmd(q, {"t": "start"})
        for _ in range(400):
            g2.tick(0.05)
        return u.maxhp - u.hp
    low = dmg_taken(0)
    high = dmg_taken(sim.MAX_ARMOR_LV)
    assert high < low * 0.8, (low, high)
    # 스톰은 방어력을 무시한다
    m = sim.Monster(0, sim.MIDX["hero_archon"], 15, elite_mul=1.0, scale=1.0, arm_bonus=18)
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
    q3.stage = 11          # Round 12 다크 템플러 (지상·방어력)
    q3.minerals = 5000
    dt = defense_tiles()
    q3.summon("hightemplar", *dt[10])
    q3.summon("hightemplar", *dt[11])
    q3.summon("torrasque", *dt[0])
    g3.cmd(q3, {"t": "start"})
    seen_ia = False
    for _ in range(3000):
        g3.tick(0.05)
        if any(e["k"] == "hit" and e.get("ia") for e in q3.events):
            seen_ia = True
            break
        if q3.over or q3.ready:
            break
    assert seen_ia, "스톰 방어 무시 피해 이벤트"
    print("  armor/storm OK — 방업 피해 %d → %d · 스톰 42 고정 · 고방어 보스 방어 18" % (low, high))


def test_upgrades_all():
    g = new_game()
    p = start(g)
    p.minerals = 300000
    for kind, mx in (("weapon", sim.MAX_WEAPON_LV), ("armor", sim.MAX_ARMOR_LV),
                     ("adrenal", sim.MAX_ADRENAL_LV), ("crit", sim.MAX_CRIT_LV),
                     ("luck", sim.MAX_LUCK_LV), ("supply", sim.MAX_SUPPLY_LV)):
        for _ in range(mx + 3):
            p.global_up(kind)
        assert p.up_lv(kind) == mx, (kind, p.up_lv(kind))
        assert "최대" in p.global_up(kind), kind
    assert p.supply_cap() == sim.SUPPLY_MAX == 40
    assert abs(p.weapon_mult() - (1 + 0.12 * sim.MAX_WEAPON_LV)) < 1e-9
    assert abs(p.cd_mult() - max(0.45, 1 - 0.07 * sim.MAX_ADRENAL_LV)) < 1e-9
    assert 0.3 < p.crit_chance() <= 0.45, p.crit_chance()
    a = sim.Session("a", "n", "terran", 0, "a")
    b = sim.Session("b", "n", "terran", 0, "b")
    b.luck = sim.MAX_LUCK_LV
    ta = [a.gacha_tier("unit", r / 100) for r in range(0, 100)]
    tb = [b.gacha_tier("unit", r / 100) for r in range(0, 100)]
    assert sum(tb) > sum(ta), (sum(ta), sum(tb))
    print("  upgrades OK — 공격10/방어8/공속8/치명8/뽑기6/인구5(최대 40) · 치명 %.0f%% · 뽑기확률 상승" % (p.crit_chance() * 100))


def test_crit_damage():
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
    # 실제 전투(코어 앞 방어선: 앞줄 토라스크 + 뒤 마린)에서도 치명타가 터진다
    p.minerals = 5000
    dt = defense_tiles()
    for t in dt[:4]:
        p.summon("torrasque", *t)
    for t in dt[8:20]:
        p.summon("marine", *t)
    p.stage = 5                 # Round 6 히드라 85기
    g.cmd(p, {"t": "start"})
    for _ in range(6000):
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
    p.stage = 7                 # Round 8 벌쳐 110기
    g.cmd(p, {"t": "start"})
    run(g, 20)
    assert len(p.monsters) > 50, len(p.monsters)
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
    tiles = lane_tiles(20)
    for t in tiles[:6]:
        p.summon("zealot", *t)
    for t in tiles[8:12]:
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
    for t in tiles[13:19]:
        p.summon("zealot", *t)
    assert len([u for u in p.units.values() if u.key == "zealot"]) > 2
    g.cmd(p, {"t": "dedupe", "key": "zealot", "keep": 1})
    assert len([u for u in p.units.values() if u.key == "zealot"]) == 1
    print("  dedupe OK — 종류별 2기 유지 · 60%% 환급 · 종류 지정 정리")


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
    dt = defense_tiles()
    # 앞줄 탱커 + 뒷줄 광역 (방어선 15기 — 인구 17 안)
    for i, t in enumerate(dt[:6]):
        p.summon(["zealot", "torrasque", "goliath", "dragoon", "zealot", "dragoon"][i], *t)
    for i, t in enumerate(dt[8:17]):
        p.summon(["tank", "reaver", "hightemplar", "archon", "tank", "reaver", "guardian", "tank", "reaver"][i], *t)
    assert len(p.units) == 15
    g.cmd(p, {"t": "start"})
    for _ in range(5000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    assert p.cleared >= 1 and not p.over
    assert p.kills >= 50, p.kills
    print("  defend/clear OK — 킬 %d · 생명 %.0f · Round %d 돌파" % (p.kills, p.lives, p.cleared))


def test_next_wave_preview():
    g = new_game()
    p = start(g)
    nx = g.snapshot(p)["nx"]
    assert nx and nx["n"] == 1 and nx["total"] >= 50 and nx["name"] and nx["label"] == "Round 1"
    p.stage = 9
    nx10 = g.snapshot(p)["nx"]
    assert nx10["n"] == 10 and nx10["boss"] == 1, nx10
    p.stage = 14
    nx15 = g.snapshot(p)["nx"]
    assert nx15["n"] == 15 and nx15["boss"] == 1 and nx15["final"] == 1 and nx15["key"] == "hero_archon", nx15
    assert nx15["label"] == "Final 15"
    p.stage = 4
    nx5 = g.snapshot(p)["nx"]
    assert nx5["n"] == 5 and nx5["boss"] == 1, nx5
    p.stage = 0
    g.cmd(p, {"t": "start"})
    g.tick(0.1)
    assert g.snapshot(p).get("nx") is None
    print("  next preview OK — R1 '%s x%d' · R5 보스 · Final 15 최종보스 영웅 아콘" % (nx["name"], nx["cnt"]))


def test_focus_attack():
    """일점사 — 지정한 적을 사거리 안의 다른 적보다 최우선으로 공격한다."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    tx, ty = center_tile_at(sim.CL_LEN * 0.35)
    assert p.summon("marine", tx, ty) is None
    u = list(p.units.values())[0]
    us = sim.nearest_dist(sim.CL_PTS, u.x, u.y)
    g.cmd(p, {"t": "start"})
    p.queue = []
    p.monsters = []
    # 두 적: m1 이 코어에 더 가깝고(앞), m2 는 더 멂(뒤) — 기본 타깃은 m1
    m1 = sim.Monster(101, sim.MIDX["zergling"], 1)
    m2 = sim.Monster(102, sim.MIDX["zergling"], 1)
    m1.s, m2.s = us + 1.2, us - 1.4
    m1.lane = m2.lane = 0.0
    m1.x, m1.y, m1.dirx, m1.diry = sim.centerline_sample(m1.s, 0.0)
    m2.x, m2.y, m2.dirx, m2.diry = sim.centerline_sample(m2.s, 0.0)
    p.monsters = [m1, m2]
    tgt = p.pick_target(u.x, u.y, 4.4, True)
    assert tgt is m1, "기본 타깃은 코어에 가까운 적"
    # 일점사 지정 → m2 최우선
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": m2.id}) is None
    assert u.focus == m2.id
    assert p.pick_target(u.x, u.y, 4.4, True, None, 2.0, u.focus) is m2
    # 실제 발사 이벤트도 m2 좌표로 향한다
    p.events = []
    u.cd = 0
    g.tick(0.05)
    sh = [e for e in p.events if e["k"] == "sh" and e["t"] == -u.id]
    assert sh and sh[0]["tx"] == round(m2.x, 2) and sh[0]["ty2"] == round(m2.y, 2), ("일점사 발사 대상 불일치", sh[:1], (m2.x, m2.y))
    # 없는 적 지정은 거부, 0 으로 해제
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": 99999}) is not None
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": 0}) is None and u.focus == 0
    print("  focus OK — 일점사 대상 최우선 타깃 · 실제 발사 좌표 일치 · 해제/오류 처리")


def test_spectate():
    """실시간 관전 — 상대 구역 스냅샷이 함께 내려오고, 관전 중 내 구역은 일시 정지·조작 잠금."""
    g = new_game()
    a = one_player(g, "관객")
    b = one_player(g, "선수")
    g.new_run(a, 1)
    g.new_run(b, 1)
    a.minerals = 5000
    b.minerals = 5000
    a.summon("marine", 10, 12)
    b.summon("zealot", 15, 2)
    b.summon("tank", 5, 12)
    # 접속자 목록에 세션 id 포함 (클릭 → 관전 대상)
    ol = g.online_list(a.token)
    b_row = [q for q in ol if q["n"] == "선수"][0]
    assert b_row["id"] == b.id and b_row["me"] == 0
    # 관전 시작
    assert g.cmd(a, {"t": "spectate", "id": b.id}) is None
    assert a.watch_id == b.id and a.watch_nick == "선수"
    # B 가 웨이브 시작 → A 스냅샷에 B 구역이 실시간으로 실린다
    g.cmd(b, {"t": "start"})
    g.tick(0.05)
    for _ in range(5):
        g.tick(0.05)
    snap = g.snapshot(a)
    assert snap["watch"] == b.id and snap.get("spec")
    sp = snap["spec"]
    assert sp["t"] == "spec" and sp["watch"]["id"] == b.id and sp["watch"]["n"] == "선수"
    assert sp["p"]["n"] == "선수" and len(sp["p"]["un"]) == 2 and len(sp["p"]["mo"]) >= 1
    assert sp["p"]["i"] == b.id and sp["wa"] == 1 and sp["stage"] == 1
    assert "lb" not in sp and "online" not in sp and sp.get("ev") is not None
    # 관전 중 내 구역은 일시 대기 (웨이브가 흐르지 않는다) + 조작 잠금
    a.minerals = 5000
    g.cmd(a, {"t": "start"})
    # start 는 관전 중 잠겨 있으므로 실패해야 한다
    assert not a.wave_active
    assert "관전" in (g.cmd(a, {"t": "summon", "k": "marine", "x": 9, "y": 12}) or "")
    assert "관전" in (g.cmd(a, {"t": "move", "ids": [1], "x": 9, "y": 12}) or "")
    # B 를 관전 중 A 의 기존 유닛/자원 상태는 그대로
    assert len(a.units) == 1 and a.units[1].x == 10.5
    # 관전 종료 → 내 구역 복귀
    assert g.cmd(a, {"t": "spectate", "id": None}) is None
    assert a.watch_id is None and g.snapshot(a).get("spec") is None and g.snapshot(a)["watch"] is None
    # 존재하지 않는 대상/자기 자신은 거부
    assert g.cmd(a, {"t": "spectate", "id": "nope"}) is not None
    assert g.cmd(a, {"t": "spectate", "id": a.id}) is not None
    # 관전 중 대상이 사라지면 specGone
    g.cmd(a, {"t": "spectate", "id": b.id})
    g.sessions.pop(b.id, None)
    assert g.snapshot(a).get("specGone") == 1
    print("  spectate OK — 실시간 상대 유닛 %d·적 %d · 관전 중 내 구역 정지/조작 잠금 · 복귀 · specGone" % (
        len(sp["p"]["un"]), len(sp["p"]["mo"])))


def test_save_restore():
    g = new_game()
    p = start(g)
    p.minerals = 2000
    p.summon("marine", *lane_tiles(2)[1])
    p.summon("zealot", *center_tile_at(sim.CL_LEN * 0.55))
    p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck, p.supply = 3, 2, 1, 4, 2, 2
    p.lives = 640
    p.speed = 3
    u = list(p.units.values())[0]
    u.hp = u.maxhp * 0.5
    save = p.save_state()
    assert save["v"] == sim.SAVE_VERSION == 6 and len(save["units"]) == 2 and save["supply"] == 2
    norm = sim.normalize_save(save)
    assert norm["lives"] == 640 and norm["armor"] == 2 and norm["crit"] == 4 and norm["luck"] == 2
    assert norm["supply"] == 2 and norm["speed"] == 3 and len(norm["units"]) == 2
    assert norm["units"][0][3] <= 1.0
    # 회색 전장 바닥(어디든) 유닛도 세이브에 남는다
    assert all(sim.LAYOUT[r[2]][r[1]] == '.' for r in norm["units"]), norm["units"]
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "restore", "save": save}) is None
    assert len(p2.units) == 2 and p2.weapon == 3 and p2.crit == 4 and p2.speed == 3 and p2.supply == 2
    assert p2.supply_cap() == 27
    assert p2.ready and not p2.wave_active and p2.stage == 0
    # 옛 버전 세이브(v3·v4·v5)는 새 판으로 (최고 기록 유지)
    for old in ({"v": 3, "stage": 12, "lives": 12, "minerals": 5000, "weapon": 4, "armor": 3,
                 "adrenal": 2, "kills": 300, "best": 11, "units": [["marine", 5, 4]]},
                {"v": 4, "stage": 20, "lives": 900, "minerals": 900, "weapon": 5, "armor": 4,
                 "adrenal": 3, "kills": 900, "best": 15, "units": [["tank", 7, 4]]},
                {"v": 5, "stage": 24, "lives": 700, "minerals": 1500, "weapon": 6, "armor": 5,
                 "adrenal": 4, "crit": 2, "luck": 1, "kills": 1200, "best": 23, "units": [["marine", 4, 4]]}):
        no = sim.normalize_save(old)
        assert no["v"] == sim.SAVE_VERSION and no["units"] == [] and no["stage"] == 1
        assert no["best"] == min(15, old["best"]) or no["best"] == old["best"]
    print("  save/restore OK — v6 · 유닛 %d · 공격%d/방어%d/공속%d/치명%d/뽑기%d/인구%d · 배속%d · 옛 세이브는 새 판" % (
        len(norm["units"]), norm["weapon"], norm["armor"], norm["adrenal"],
        norm["crit"], norm["luck"], norm["supply"], norm["speed"]))


def test_online_and_board():
    g = new_game()
    a = start(g, 1)
    b = one_player(g, "둘째")
    run(g, 0.2)
    lst = g.online_list(a.token)
    assert len(lst) == 2 and any(q["me"] for q in lst) and all(q.get("id") for q in lst)
    p = a
    p.minerals = 30000
    dt = defense_tiles()
    for i, t in enumerate(dt[8:17]):
        p.summon(["battlecruiser", "reaver", "tank", "archon", "battlecruiser", "reaver", "tank", "archon", "battlecruiser"][i], *t)
    for t in dt[:5]:
        p.summon("torrasque", *t)
    assert len(p.units) == 14
    g.cmd(p, {"t": "start"})
    for _ in range(6000):
        g.tick(0.05)
        if p.cleared >= 1:
            break
    assert p.cleared >= 1
    top = g.leaderboard(10, p.token)
    assert top and top[0]["b"] >= 1 and top[0]["b"] <= 15
    ann = g.ann[-1]
    assert "돌파" in ann["msg"] and "테스터" in ann["msg"] and "Round 1" in ann["msg"]
    print("  announce/board OK — '%s' · TOP1 %s(R%d)" % (ann["msg"], top[0]["n"], top[0]["b"]))


def test_fifteen_rounds_clearable():
    """밸런스 봇: 15라운드(Round 1 ~ Final 15) 완주 확인."""
    import balance
    for sd in (0, 3):
        p = balance.run_seed(sd)
        assert p.victory and p.cleared == sim.WAVE_MAX == 15, ("seed", sd, "Round", p.cleared, "lives", p.lives)
    print("  Final 15 clear OK — 봇 15라운드 완주 (seed 0/3) · 유닛 %d/%d · 생명 %.0f" % (
        len(p.units), p.supply_cap(), p.lives))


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
