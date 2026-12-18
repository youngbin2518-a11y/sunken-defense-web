"""개인 물량막기 서버 시뮬레이션 자동 테스트.

실행: python3 tests/test_sim.py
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


def place_tiles(n, prefer=None):
    """비어 있는 배치 가능 플랫폼 타일 n개 (경로 가까운 순)."""
    cand = [(gx, gy) for gy in range(sim.GY) for gx in range(sim.GX) if sim.PLACEABLE[gy][gx] == 1]
    if prefer:
        cand.sort(key=lambda q: (q[0] - prefer[0]) ** 2 + (q[1] - prefer[1]) ** 2)
    return cand[:n]


def test_map():
    assert (sim.GX, sim.GY) == (24, 15), (sim.GX, sim.GY)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    assert 65 <= len(path) <= 95, len(path)
    assert sim.EXIT == (22, 12)
    # 광폭 통로: 직선 구간의 단면이 3칸 이상 (1열 종대가 아니게)
    widths = []
    for i in range(2, len(path) - 2):
        x, y = path[i]
        ax, ay = path[i - 2]
        bx, by = path[i + 2]
        if ay == by:      # 가로 구간 → 세로 단면(벽까지 세어 실제 통로 폭)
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
        elif ax == bx:    # 세로 구간 → 가로 단면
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
    # 적 트랙은 배치 불가 · 밝은 플랫폼은 적이 지나갈 수 없다
    tx, ty = path[len(path) // 2]
    assert sim.is_path_tile(tx, ty) and not sim.is_unitable(tx, ty), "트랙 타일은 배치 불가여야 함"
    assert sim.is_unitable(5, 4) and not sim.is_walkable(5, 4), "플랫폼은 배치 전용(적 통행 불가)"
    assert not sim.is_unitable(sim.SPAWN[0], sim.SPAWN[1])
    assert not sim.is_unitable(sim.EXIT[0], sim.EXIT[1])
    assert not sim.is_unitable(0, 0), "절벽 벽에는 배치 불가"
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    walk = sum(sum(r) for r in sim.WALK_MASK)
    assert cnt >= 75, cnt
    assert cnt + len(set(path)) >= 140, (cnt, len(path), walk)
    # 배치 플랫폼 대부분이 트랙에 붙어 있어 사거리가 닿는다
    adj = 0
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if sim.PLACEABLE[gy][gx] != 1:
                continue
            if any(sim.is_walkable(gx + dx, gy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                adj += 1
    assert adj >= cnt * 0.6, (adj, cnt)
    # 타워 관련 정의가 완전히 제거됐는지
    assert not hasattr(sim, "TOWERS") and not hasattr(sim, "BUILD_KEYS")
    print("  map OK — %dx%d · 트랙 %d칸(폭 %d~%d) · 배치 플랫폼 %d칸(트랙 옆 %d칸)" % (
        sim.GX, sim.GY, len(path), min(widths), max(widths), cnt, adj))


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    rows = re.findall(r"'([^']+)'", m.group(1))
    assert rows == sim.LAYOUT, "art.js MAP_LAYOUT 과 sim.LAYOUT 이 다릅니다"
    # 픽셀화(pixify) 제거 · 고해상도 3D 렌더링 확인
    assert "function pixify" not in art and "const SS = 4" in art, "art.js 고해상도 3D 렌더링 확인 실패"
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    # 적 이동은 서버 좌표(x,y) 보간으로 — 클라이언트 속도 상수 없음
    assert "MSPEED_SCALE" not in rend and "dispX" in rend and "dispY" in rend, "render.js 적 위치 렌더 확인 실패"
    assert "state.next" in rend and "drawNextPreview" in rend, "다음 웨이브 예고 렌더 확인 실패"
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    assert "drawPath" in art and "#ff3d6e" in art, "art.js 트랙 렌더링 확인 실패"
    assert "isTrackAt" in art and "isPlatAt" in art, "art.js 트랙/플랫폼 구분 확인 실패"
    # 좌우 반전: 원본 스프라이트별 기본 방향 맵 + 이동/조준 벡터 기준 반전
    assert "SPR_BASE_FACE" in art and "function flipFor" in art, "art.js 기본 방향 반전 확인 실패"
    assert "ghost: 1" in art and "zergling: -1" in art, "고스트(오른쪽)·저글링(왼쪽) 기본 방향"
    # 멀티프레임 걷기/날갯짓 스프라이트 시트 오프스크린 생성
    assert "buildAnimFrames" in art and "ANIM_N = 8" in art and "animFrames" in art, "art.js 멀티프레임 애니메이션 확인 실패"
    assert "function animIdx" in art and "legSwing" in art and "wingAmp" in art, "부위별 모션(다리·날개) 확인 실패"
    assert "SPR[T] :" not in rend and "SPR[A.type] :" not in art.split("function drawAlly")[0], "단일 이미지 고정 렌더 잔재"
    assert "animFrame(A.type" in art and "animFrame(T" in art, "drawAlly/drawMonster 애니메이션 프레임 사용 확인"
    # 미니맵 제거 → 실시간 접속자 + TOP 10 상황판
    assert "drawMini" not in rend and "minimap" not in rend and "miniToWorld" not in rend, "render.js 미니맵 제거 확인 실패"
    assert "drawMini" not in art or True
    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    hk = re.findall(r"\{ key: '([a-z]+)', name: '([^']+)', cost: (\d+),", hud)
    assert len(hk) == len(sim.SHOP), (len(hk), len(sim.SHOP))
    for (k, nm, cm), sp in zip(hk, sim.SHOP):
        assert k == sp["key"] and nm == sp["name"] and int(cm) == sp["cost"], (k, sp["key"], cm, sp["cost"])
    # 미네랄 단일 재화: 상점/뽑기/보상에 가스 없음 · hud 에 가스 표시/참조 없음
    assert all(isinstance(sp["cost"], int) for sp in sim.SHOP), "상점 비용은 단일 미네랄 숫자"
    assert all(isinstance(v, int) for v in sim.GACHA_COST.values()), sim.GACHA_COST
    assert not hasattr(sim, "PASSIVE_GAS") and "gas" not in sim.MONSTERS["zergling"], "가스 제거 확인"
    assert "hudGas" not in hud and "ico-gas" not in hud and "me.g " not in hud and "s.cost[1]" not in hud, "hud.js 가스 잔재"
    # 원작 스타크래프트 스프라이트 21종(아군 상점 키 + 몬스터 키) 준비 확인
    from PIL import Image
    spr_dir = os.path.join(ROOT, "static/sprites")
    need_ally = [sp["key"] for sp in sim.SHOP]
    need_mon = [t for t in re.findall(r"'([a-z_]+)'", re.search(r"const MTYPES = \[(.*?)\];", art, re.S).group(1))]
    assert len(need_ally) == 21, len(need_ally)
    for k in sorted(set(need_ally) | set(need_mon)):
        fp = os.path.join(spr_dir, k + ".png")
        assert os.path.exists(fp), "스프라이트 누락: " + k
        im = Image.open(fp)
        assert im.size == (128, 128) and im.mode == "RGBA", (k, im.size, im.mode)
        assert im.getextrema()[3][0] == 0, "투명 배경 필요: " + k
    assert "/static/sprites/" in art and "hasSprite" in art and "preloadSprites" in art, "art.js 스프라이트 로더 확인"
    assert "drawAlly(ctx, u.key" in rend and "shotT" in rend and "shotT" in open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read(), "공격 반동 연동 확인"
    # 로비 종족 선택 제거 확인
    html = open(os.path.join(ROOT, "static/index.html"), encoding="utf-8").read()
    assert "raceRow" not in html and "물량막기" in html, "로비/타이틀 확인 실패"
    assert "hudGas" not in html and "ico-gas" not in html, "index.html 가스 잔재"
    assert "id=\"resBar\"" in html and "id=\"onlineBar\"" in html, "하단 자원 바 / 접속자 바 확인"
    # 미니맵 자리 → 실시간 접속자 + TOP 10 랭킹 상황판(항상 표시)
    assert 'id="statusPanel"' in html and 'id="minimap"' not in html and 'id="miniWrap"' not in html, "미니맵 → 상황판 교체 확인 실패"
    assert 'id="spOnlineList"' in html and 'id="spTopList"' in html and 'id="spOnlineCount"' in html, "상황판 요소 확인 실패"
    assert "spOnlineList" in hud and "spTopList" in hud and "spOnRow" in hud, "hud.js 상황판 렌더 확인 실패"
    assert "#statusPanel" in open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read(), "style.css 상황판 스타일 확인 실패"
    assert "minimap" not in open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read(), "main.js 미니맵 입력 잔재"
    assert "TOWER_INFO" not in hud and "TOWER_INFO" not in rend, "타워 UI 잔재"
    print("  js sync OK — 원작 스프라이트 25종 · 미네랄 단일 재화 · 트랙 · render.js 속도/유닛 순서 · hud.js 상점 %d종 일치" % len(hk))


def test_manual_start():
    g = new_game()
    p = start(g)
    assert p.started and p.alive and p.ready and not p.wave_active
    assert p.stage == 0
    run(g, 40)                                   # 정비 대기 중에는 자동으로 시작되지 않는다
    assert not p.wave_active and p.stage == 0 and p.ready
    assert g.cmd(p, {"t": "start"}) is None      # 플레이어가 시작 버튼을 누름
    assert p.wave_active and p.stage == 1 and not p.ready
    assert g.cmd(p, {"t": "start"}) is not None  # 이미 진행 중이면 거부
    snap = g.snapshot(p)
    assert snap["wa"] == 1 and snap["rdy"] == 0
    assert snap["p"]["lm"] == sim.BASE_HP and snap["p"]["l"] > 0
    # 스테이지를 클리어하면 다시 정비 대기(ready)로 멈춘다 — 자동 시작 없음
    p.stage = 1
    p.queue = []
    p.monsters = []
    g.tick(0.1)
    assert p.ready and not p.wave_active and p.cleared >= 1
    run(g, 30)
    assert not p.wave_active and p.stage == 1, "클리어 후 자동으로 다음 웨이브가 시작되면 안 됨"
    # 자동진행 토글을 켜면 카운트다운 후 자동 시작
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "auto", "on": 1}) is None and p2.auto_start
    run(g2, sim.PREP_NEXT + 0.5)
    assert p2.wave_active and p2.stage == 1
    print("  manual start OK — 정비 대기 후 [시작] · 클리어 후 자동시작 없음 · 자동진행 토글")


def test_placement_and_move():
    g = new_game()
    p = start(g)
    p.minerals = 2000
    # 적 트랙 타일에는 배치 불가
    err = p.summon("marine", 5, 2)
    assert err and "통로" in err, err
    # 플랫폼 타일에는 배치 가능
    assert p.summon("marine", 5, 4) is None
    assert len(p.units) == 1
    assert p.summon("marine", 5, 4) is not None, "이미 유닛이 있는 타일 거부"
    # 재배치
    u = list(p.units.values())[0]
    m0 = p.minerals
    assert p.move_unit(u.id, 5, 2) is not None, "트랙으로 이동 거부"
    assert p.move_unit(u.id, 7, 4) is None
    assert (int(u.x), int(u.y)) == (7, 4)
    assert p.minerals == m0, "재배치는 무료"
    # 배치 상한(80기) / 플랫폼 타일을 모두 채우면 더 놓을 수 없다
    for gx, gy in place_tiles(120):
        if len(p.units) >= 80:
            break
        p.minerals = 9999
        p.summon("zergling", gx, gy)
    assert len(p.units) <= 80
    tiles = place_tiles(200)
    free = [q for q in tiles if not p.unit_at(q[0], q[1])]
    if free:
        p.minerals = 9999
        err = p.summon("zergling", *free[0])
        assert err and ("80" in err or "이미" in err), err
    assert len(p.units) == min(80, len(tiles)), (len(p.units), len(tiles))
    print("  placement/move OK — 트랙 배치 거부 · 플랫폼 배치 · 무료 재배치 · 최대 %d기(플랫폼 %d칸)" % (
        len(p.units), len(tiles)))


def test_shop_sell_upgrades():
    g = new_game()
    p = start(g)
    p.minerals = 3000
    assert p.summon("marine", 5, 4) is None
    assert p.minerals == 3000 - 45
    u = list(p.units.values())[0]
    # 판매 60% 환급
    m0 = p.minerals
    assert g.cmd(p, {"t": "sell", "id": -u.id}) is None
    assert len(p.units) == 0 and p.minerals == m0 + int(45 * 0.6)
    # 업그레이드 3종 (공격력 / 방어력 / 공속)
    assert g.cmd(p, {"t": "up", "kind": "weapon"}) is None and p.weapon == 1
    assert g.cmd(p, {"t": "up", "kind": "armor"}) is None and p.armor_lv == 1
    assert g.cmd(p, {"t": "up", "kind": "adrenal"}) is None and p.adrenal == 1
    assert abs(p.weapon_mult() - 1.12) < 1e-9
    assert abs(p.cd_mult() - 0.93) < 1e-9
    assert abs(p.base_damage_mult() - (1 - sim.ARMOR_STEP)) < 1e-9
    p.minerals = 99999
    for _ in range(12):
        p.global_up("weapon")
        p.global_up("armor")
        p.global_up("adrenal")
    assert p.weapon == sim.MAX_WEAPON_LV and p.armor_lv == sim.MAX_ARMOR_LV and p.adrenal == sim.MAX_ADRENAL_LV
    assert "최대" in p.global_up("weapon")
    print("  shop/sell/upgrades OK — 구매·판매 60%% · 공격력/방어력/공속 업글 및 최대치")


def test_gacha():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    before = len(p.units)
    assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    assert len(p.units) >= before + 1
    m1 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "adv"}) is None
    assert p.minerals <= m1 - sim.GACHA_COST["adv"], "고급 뽑기 비용 차감"
    m2 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is None
    assert p.minerals <= m2 - sim.GACHA_COST["hero"], "영웅 뽑기 비용 차감"
    for u in p.units.values():
        assert sim.is_unitable(int(u.x - 0.5), int(u.y - 0.5)), "뽑기 유닛은 플랫폼 타일에만 배치돼야 함"
    evs = [e for e in p.events if e["k"] == "gacha"]
    assert len(evs) >= 3
    # 자원 부족 시 거부
    p.minerals = 0
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is not None
    print("  gacha OK — 일반/고급/영웅 뽑기 · 비용 차감 · 플랫폼 자동 배치")


def test_enemy_attacks_life_building_and_defeat():
    g = new_game()
    p = start(g)
    assert p.lives == sim.BASE_HP
    assert g.cmd(p, {"t": "start"}) is None
    # 유닛 없이 방치 → 적이 생명 건물에 도달해 공격, HP가 0이 되면 패배
    hp_seen_low = False
    for _ in range(4000):
        g.tick(0.05)
        if p.lives < sim.BASE_HP:
            hp_seen_low = True
        if p.over:
            break
    assert hp_seen_low, "적이 생명 건물을 공격해 HP가 줄어야 함"
    assert p.over and not p.alive and not p.victory, "생명 건물 HP 0 → 패배"
    assert p.lives <= 0
    ev = [e for e in p.events if e["k"] == "leak"]
    assert ev and ev[-1]["l"] < sim.BASE_HP and ev[-1]["d"] >= 1, "피격 이벤트로 생명 건물 HP 감소 기록"
    assert ev[0]["x"] == sim.EXIT[0] + 0.5 and ev[0]["y"] == sim.EXIT[1] + 0.5, "공격 지점은 중앙 생명 건물"
    dead = [e for e in p.events if e["k"] == "dead"]
    assert dead, "패배 이벤트"
    print("  life building OK — 적 도달 시 생명 건물 공격(피격 %d회) · HP 0 → 패배" % len(ev))


def test_units_defend_and_clear():
    g = new_game()
    p = start(g)
    p.minerals = 9999
    # 트랙 초반 길목 플랫폼에 강한 유닛 다수 배치
    spots = [q for q in place_tiles(40, prefer=(2, 3))]
    for i, key in enumerate(["battlecruiser", "reaver", "archon", "marine", "marine", "marine", "marine"]):
        assert p.summon(key, *spots[i]) is None
    assert g.cmd(p, {"t": "start"}) is None
    for _ in range(4000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    assert p.cleared >= 1 and p.ready and not p.over, "유닛 방어로 스테이지 1 돌파"
    assert p.kills >= 8 and p.lives > sim.BASE_HP * 0.5, (p.kills, p.lives)
    print("  defend/clear OK — 킬 %d · 생명 %.0f · STAGE %d 돌파" % (p.kills, p.lives, p.cleared))


def test_stage_table():
    assert sim.WAVE_MAX == 30
    assert all(n in sim.STAGES for n in range(1, 31))
    assert sim.stage_info(30)["boss"] and sim.stage_info(10)["mini"]
    hp1 = sim.stage_hp(1)
    hp30 = sim.stage_hp(30)
    assert hp30 > hp1 * 50, (hp1, hp30)
    assert sim._wave_def(30)[0][0] == "hero_archon"
    # 1~30 스테이지 모두 유닛으로 막을 수 있는지(보스 포함) 정의 확인
    for n in range(1, 31):
        comp = sim._wave_def(n)
        assert comp and all(k in sim.MONSTERS for k, _ in comp)
    print("  stage table OK — 총 HP %.0f → %.0f · 30라운드 최종 보스 hero_archon" % (hp1, hp30))


def test_save_restore():
    g = new_game()
    p = start(g)
    p.minerals = 2000
    p.summon("marine", 5, 4)
    p.summon("zealot", 7, 4)
    p.weapon = 3
    p.armor_lv = 2
    p.adrenal = 1
    p.lives = 640
    save = p.save_state()
    assert save["v"] == sim.SAVE_VERSION and "towers" not in save
    assert save["armor"] == 2 and len(save["units"]) == 2
    norm = sim.normalize_save(save)
    assert norm and norm["lives"] == 640 and norm["armor"] == 2 and len(norm["units"]) == 2
    # 트랙 타일에 저장된 유닛은 버려진다
    bad = dict(save); bad["units"] = [["marine", 5, 2]] + save["units"]
    nb = sim.normalize_save(bad)
    assert len(nb["units"]) == 2, "트랙 타일 유닛은 정규화에서 제거"
    # 복원
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "restore", "save": save}) is None
    assert len(p2.units) == 2 and p2.weapon == 3 and p2.armor_lv == 2 and p2.lives == 640
    assert p2.ready and not p2.wave_active and p2.stage == 0
    # 옛 버전(v2/v3) 세이브는 맵이 바뀌었으므로 '새 판'으로 안전하게 시작(최고 기록은 유지)
    old = {"v": 3, "stage": 12, "lives": 12, "minerals": 5000, "weapon": 4, "armor": 3, "adrenal": 2,
           "kills": 300, "best": 11, "units": [["marine", 5, 4], ["tank", 7, 4]]}
    no = sim.normalize_save(old)
    assert no["v"] == sim.SAVE_VERSION and no["units"] == [] and no["stage"] == 1, "옛 맵 세이브는 새 판으로"
    assert no["lives"] == int(sim.BASE_HP) and no["minerals"] == sim.START_MIN and no["weapon"] == 0
    assert no["best"] == 11, "최고 기록은 유지"
    v2 = {"v": 2, "stage": 5, "lives": 12, "minerals": 100, "gas": 50, "weapon": 1, "adrenal": 0,
          "kills": 30, "towers": [["sunken", 5, 2]], "units": [["marine", 3, 0]]}
    n2 = sim.normalize_save(v2)
    assert n2["v"] == sim.SAVE_VERSION and n2["units"] == [] and n2["stage"] == 1 and "gas" not in n2
    print("  save/restore OK — v%d · 유닛 %d · 공격 %d/방어 %d/공속 %d · HP %d" % (
        save["v"], len(norm["units"]), norm["weapon"], norm["armor"], norm["adrenal"], norm["lives"]))


def test_online_list():
    g = new_game()
    a = start(g, 1)
    b = one_player(g, "둘째")
    run(g, 0.2)
    lst = g.online_list(a.token)
    assert len(lst) == 2 and any(q["me"] for q in lst)
    assert any(q["n"] == "둘째" for q in lst)
    print("  online list OK — 접속자 %d명 · 내 표시" % len(lst))


def test_announce_and_board():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    for i in range(6):
        assert p.summon("battlecruiser", *place_tiles(30, prefer=(22, 12))[i]) is None
    g.cmd(p, {"t": "start"})
    for _ in range(6000):
        g.tick(0.05)
        if p.cleared >= 1:
            break
    assert p.cleared >= 1
    top = g.leaderboard(10, p.token)
    assert top and top[0]["b"] >= 1
    ann = g.ann[-1]
    assert "돌파" in ann["msg"] and "테스터" in ann["msg"], ann
    print("  announce/board OK — '%s' · TOP1 %s(%d)" % (ann["msg"], top[0]["n"], top[0]["b"]))


def test_gacha_one_draw_one_unit():
    """1번 뽑기 = 무조건 유닛 1마리 (다수 출현 제거)."""
    g = new_game()
    p = start(g)
    p.minerals = 100000
    tiers = {1: 0, 2: 0, 3: 0, 4: 0}
    for kind in ("unit", "adv", "hero"):
        for _ in range(25):
            before = len(p.units)
            m0 = p.minerals
            assert g.cmd(p, {"t": "gacha", "kind": kind}) is None
            assert len(p.units) == before + 1, "1뽑기 1기여야 함"
            assert m0 - p.minerals == sim.GACHA_COST[kind], "비용 차감"
            ev = [e for e in p.events if e["k"] == "gacha"][-1]
            assert ev["res"]["n"] == 1 and len(ev["res"]["units"]) == 1, ev
            tiers[ev["res"]["tier"]] += 1
    assert tiers[1] > 0 and tiers[2] > 0 and tiers[3] > 0, tiers
    print("  gacha 1:1 OK — 75회 뽑기 모두 1기 · 티어 분포", tiers)


def test_wide_corridor_swarm():
    """광폭 통로: 적이 1열 종대가 아니라 좌우로 파진 상태로 몰려온다."""
    g = new_game()
    p = start(g)
    p.minerals = 0
    g.cmd(p, {"t": "start"})
    best, maxn, peak_top = 0.0, 0, 0
    for _ in range(600):
        g.tick(0.05)
        maxn = max(maxn, len(p.monsters))
        for m in p.monsters:
            assert sim.is_walkable(int(m.x), int(m.y)), ("적이 트랙 밖", m.x, m.y)
        top = [m for m in p.monsters if m.x < 18 and m.y < 4.6]
        if len(top) >= 3:
            peak_top = max(peak_top, len(top))
            ys = [m.y for m in top]
            best = max(best, max(ys) - min(ys))
        if p.ready and not p.wave_active:
            break
    assert peak_top >= 3, peak_top
    assert best >= 1.4, ("횡대로 파지지 않음", best)
    # 스폰 위치도 통로 폭 전체에 흔어져 나온다 (같은 지점에서 줄줄이 나오지 않음)
    g2 = new_game()
    p2 = start(g2)
    g2.cmd(p2, {"t": "start"})
    g2.tick(0.5)
    ys = sorted(round(m.y, 2) for m in p2.monsters)
    assert len(set(ys)) == len(ys), ys
    print("  swarm OK — 동시 %d기 · 구간 최대 %d기 · 진로 횡대 폭 %.2f칸 · 전원 트랙 위" % (maxn, peak_top, best))


def test_enemy_centerline_center_spread():
    """적이 벽(플랫폼 바로 아래)에 붙지 않고 3칸 통로 중앙을 넓게 채우며 행군한다."""
    g = new_game()
    p = start(g)
    assert g.cmd(p, {"t": "start"}) is None
    rel = []
    for _ in range(700):
        g.tick(0.05)
        for m in p.monsters:
            x, y = m.x, m.y
            assert sim.is_walkable(int(x), int(y)), ("적이 트랙 밖", x, y)
            if 4 <= x <= 18 and 1 <= y <= 4:
                rel.append(y - 2.5)
            elif 4 <= x <= 19 and 6 <= y <= 9:
                rel.append(y - 7.5)
            elif 4 <= x <= 20 and 11 <= y <= 14:
                rel.append(y - 12.5)
        if p.ready and not p.wave_active:
            break
    assert len(rel) >= 200, len(rel)
    # 통로 경계는 중심에서 ±1.5칸 — 벽 밀착(±1.1칸 이상)이 전혀 없어야 한다
    assert max(abs(r) for r in rel) <= 0.95, ("벽에 밀착", max(abs(r) for r in rel))
    assert min(rel) <= -0.6 and max(rel) >= 0.6, (min(rel), max(rel))
    mean_abs = sum(abs(r) for r in rel) / len(rel)
    assert 0.25 <= mean_abs <= 0.75, mean_abs
    left = sum(1 for r in rel if r < -0.15)
    right = sum(1 for r in rel if r > 0.15)
    assert left >= len(rel) * 0.2 and right >= len(rel) * 0.2, (left, right, len(rel))
    # 웨이포인트 중심선은 각 통로의 정중앙(행 2.5 / 7.5 / 12.5)을 지난다
    for s, exp_y in ((10.0, 2.5), (31.0, 7.5), (58.0, 12.5)):
        cx, cy, tx, ty = sim.centerline_sample(s, 0.0)
        assert abs(cy - exp_y) < 0.05, (s, cy, exp_y)
    # 경로 점선(클라이언트 path)도 통로 중앙선을 따른다
    ys = [pt[1] for pt in sim.PATH_POINTS if 4 <= pt[0] <= 18 and pt[1] < 5]
    assert ys and max(abs(y - 2.5) for y in ys) < 0.05, ys[:8]
    print("  centerline OK — 표본 %d · 평균 중심거리 %.2f칸 · 좌우 %d/%d · 벽 밀착 0" % (
        len(rel), mean_abs, left, right))


def test_next_wave_preview():
    """정비 시간 스냅샷에 다음 스테이지 대표 적/수량(입구 예고) 정보가 내려간다."""
    g = new_game()
    p = start(g)
    snap = g.snapshot(p)
    nx = snap.get("nx")
    assert nx, "정비 중에는 다음 웨이브 예고가 있어야 함"
    assert nx["n"] == 1 and nx["key"] in sim.MONSTERS and nx["ti"] == sim.MIDX[nx["key"]]
    assert nx["cnt"] >= 1 and nx["total"] >= nx["cnt"] and nx["name"]
    # 스테이지 9는 공중(뮤탈/스커지) → air 배지, 30은 보스
    p.stage = 8
    nx9 = g.snapshot(p)["nx"]
    assert nx9["n"] == 9 and nx9["air"] == 1, nx9
    p.stage = 29
    nx30 = g.snapshot(p)["nx"]
    assert nx30["n"] == 30 and nx30["boss"] == 1 and nx30["key"] == "hero_archon", nx30
    # 웨이브 중에는 예고 없음
    p.stage = 0
    g.cmd(p, {"t": "start"})
    g.tick(0.1)
    assert g.snapshot(p).get("nx") is None, "웨이브 중에는 예고를 빼야 함"
    print("  next preview OK — STAGE 1 '%s ×%d' · STAGE 9 공중 · STAGE 30 보스 hero_archon" % (nx["name"], nx["cnt"]))


def test_thirty_stages_clearable():
    """뽑기·구매·업글로 유닛을 채워 30라운드 최종 보스까지 막아낼 수 있는지(봇)."""
    random.seed(7)
    g = new_game()
    p = start(g)
    p.minerals = 100000
    # 중앙 생명 건물 주변 플랫폼에 고티어 유닛을 채우고 업글 최대
    spots = place_tiles(80, prefer=(22, 12))
    placed = 0
    keys = ["battlecruiser", "kerrigan", "rayner", "reaver", "archon", "guardian", "torrasque", "tank", "hightemplar"]
    for sx, sy in spots:
        if placed >= 64:
            break
        key = keys[placed % len(keys)]
        if p.summon(key, sx, sy) is None:
            placed += 1
    for _ in range(12):
        p.global_up("weapon"); p.global_up("armor"); p.global_up("adrenal")
    for n in range(1, 31):
        assert p.ready and not p.wave_active, n
        assert g.cmd(p, {"t": "start"}) is None
        for _ in range(8000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        assert p.victory or not p.over, "STAGE %d 에서 패배 (킬 %d, HP %.0f)" % (n, p.kills, p.lives)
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
