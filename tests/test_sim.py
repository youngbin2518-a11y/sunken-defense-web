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
    assert (sim.GX, sim.GY) == (28, 24), (sim.GX, sim.GY)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    assert len(path) >= 100, len(path)
    assert sim.EXIT == (14, 12)
    # 적 트랙(경로 타일)은 배치 불가, 트랙이 아닌 플랫폼 타일은 배치 가능
    assert sim.is_path_tile(10, 2) and not sim.is_unitable(10, 2), "트랙 타일은 배치 불가여야 함"
    assert sim.is_unitable(10, 1), "트랙 옆 밝은 플랫폼 타일은 배치 가능해야 함"
    assert not sim.is_unitable(sim.SPAWN[0], sim.SPAWN[1])
    assert not sim.is_unitable(sim.EXIT[0], sim.EXIT[1])
    assert not sim.is_unitable(4, 8), "절벽 벽에는 배치 불가"
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    walk = sum(sum(r) for r in sim.WALK_MASK)
    assert cnt >= 180, cnt
    assert cnt + len(set(path)) >= 350, (cnt, len(path), walk)
    # 타워 관련 정의가 완전히 제거됐는지
    assert not hasattr(sim, "TOWERS") and not hasattr(sim, "BUILD_KEYS")
    print("  map OK — %dx%d · 트랙 %d칸 · 배치 플랫폼 %d칸" % (sim.GX, sim.GY, len(path), cnt))


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    rows = re.findall(r"'([^']+)'", m.group(1))
    assert rows == sim.LAYOUT, "art.js MAP_LAYOUT 과 sim.LAYOUT 이 다릅니다"
    # 픽셀화(pixify) 제거 · 고해상도 3D 렌더링 확인
    assert "function pixify" not in art and "const SS = 4" in art, "art.js 고해상도 3D 렌더링 확인 실패"
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    mm = re.search(r"MSPEED_SCALE\s*=\s*([0-9.]+)", rend)
    assert mm and abs(float(mm.group(1)) - sim.SPEED_SCALE) < 1e-6, "render.js MSPEED_SCALE 불일치"
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    assert "drawPath" in art and "#ff3d6e" in art, "art.js 트랙 렌더링 확인 실패"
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
    err = p.summon("marine", 10, 2)
    assert err and "통로" in err, err
    # 플랫폼 타일에는 배치 가능
    assert p.summon("marine", 10, 1) is None
    assert len(p.units) == 1
    assert p.summon("marine", 10, 1) is not None, "이미 유닛이 있는 타일 거부"
    # 재배치
    u = list(p.units.values())[0]
    m0 = p.minerals
    assert p.move_unit(u.id, 10, 2) is not None, "트랙으로 이동 거부"
    assert p.move_unit(u.id, 12, 1) is None
    assert (int(u.x), int(u.y)) == (12, 1)
    assert p.minerals == m0, "재배치는 무료"
    # 상한 80기
    for gx, gy in place_tiles(85):
        if len(p.units) >= 80:
            break
        p.minerals = 9999
        p.summon("zergling", gx, gy)
    assert len(p.units) <= 80
    free = [q for q in place_tiles(300) if not p.unit_at(q[0], q[1])]
    err = p.summon("zergling", *free[0])
    assert err and "80" in err, err
    print("  placement/move OK — 트랙 배치 거부 · 플랫폼 배치 · 무료 재배치 · 최대 80기")


def test_shop_sell_upgrades():
    g = new_game()
    p = start(g)
    p.minerals = 3000
    assert p.summon("marine", 10, 1) is None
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
    spots = [q for q in place_tiles(40, prefer=(2, 1))]
    for i, key in enumerate(["battlecruiser", "reaver", "archon", "marine", "marine", "marine", "marine"]):
        assert p.summon(key, *spots[i]) is None
    assert g.cmd(p, {"t": "start"}) is None
    for _ in range(4000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    assert p.cleared >= 1 and p.ready and not p.over, "유닛 방어로 스테이지 1 돌파"
    assert p.kills >= 10 and p.lives > sim.BASE_HP * 0.5, (p.kills, p.lives)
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
    p.summon("marine", 10, 1)
    p.summon("zealot", 12, 1)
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
    bad = dict(save); bad["units"] = [["marine", 10, 2]] + save["units"]
    nb = sim.normalize_save(bad)
    assert len(nb["units"]) == 2, "트랙 타일 유닛은 정규화에서 제거"
    # 복원
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "restore", "save": save}) is None
    assert len(p2.units) == 2 and p2.weapon == 3 and p2.armor_lv == 2 and p2.lives == 640
    assert p2.ready and not p2.wave_active and p2.stage == 0
    # 옛 버전(v2, 타워 저장)은 유닛만 안전하게 무시/복원
    old = {"v": 2, "stage": 5, "lives": 12, "minerals": 100, "gas": 50, "weapon": 1, "adrenal": 0,
           "kills": 30, "towers": [["sunken", 10, 2]], "units": [["marine", 3, 1]]}
    no = sim.normalize_save(old)
    assert no["v"] == sim.SAVE_VERSION and no["units"] == [] and no["lives"] == 12, "v2 저장은 유닛 좌표를 버리고 안전하게 복원"
    assert "gas" not in no and no["minerals"] == 100 + 50 * sim.GAS_TO_MIN, "구 저장의 가스는 미네랄로 환산"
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
        assert p.summon("battlecruiser", *place_tiles(30, prefer=(14, 12))[i]) is None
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


def test_thirty_stages_clearable():
    """뽑기·구매·업글로 유닛을 채워 30라운드 최종 보스까지 막아낼 수 있는지(봇)."""
    random.seed(7)
    g = new_game()
    p = start(g)
    p.minerals = 100000
    # 중앙 생명 건물 주변 플랫폼에 고티어 유닛을 채우고 업글 최대
    spots = place_tiles(80, prefer=(14, 12))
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
