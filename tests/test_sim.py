"""XY 성큰디펜스 서버 시뮬레이션 자동 테스트.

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


def one_player(g, nick="테스터", race="zerg", color=0):
    p, _ = g.join(nick, race, color, "tok-" + nick)
    return p


def start(g, stage=1):
    p = one_player(g)
    g.new_run(p, stage)
    return p


def run(g, seconds, dt=0.05):
    for _ in range(int(seconds / dt)):
        g.tick(dt)


def test_map():
    assert (sim.GX, sim.GY) == (28, 24), (sim.GX, sim.GY)
    assert sim.is_buildable(10, 2), "소용돌이 통로 바닥은 건설 가능해야 함"
    assert sim.is_buildable(10, 12), "중앙 코어 바닥은 건설 가능해야 함"
    assert not sim.is_buildable(4, 8), "고정 절벽 벽에는 건설 불가"
    assert not sim.is_walkable(4, 8), "절벽 벽은 이동 불가"
    assert not sim.is_buildable(sim.SPAWN[0], sim.SPAWN[1]), "입구에는 건설 불가"
    assert not sim.is_buildable(sim.EXIT[0], sim.EXIT[1]), "출구에는 건설 불가"
    cnt = sum(sum(sim.BUILDABLE[y]) for y in range(sim.GY))
    assert cnt > 300, cnt
    walls = sum(1 for y in range(sim.GY) for x in range(sim.GX) if sim.LAYOUT[y][x] == "#")
    assert walls > 200, walls
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    assert len(path) >= 100, len(path)          # 소용돌이 기본 경로 (기존 37칸의 3배 이상)
    # 세는 곳: (14, 12) 중앙 코어
    assert sim.EXIT == (14, 12)
    print("  map OK — %dx%d · 건설 타일 %d · 절벽 벽 %d · 기본 경로 %d칸" % (sim.GX, sim.GY, cnt, walls, len(path)))


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    rows = re.findall(r"'([^']+)'", m.group(1))
    assert rows == sim.LAYOUT, "art.js MAP_LAYOUT 과 sim.LAYOUT 이 다릅니다"
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    mm = re.search(r"MSPEED_SCALE\s*=\s*([0-9.]+)", rend)
    assert mm and abs(float(mm.group(1)) - sim.SPEED_SCALE) < 1e-6, "render.js MSPEED_SCALE 불일치"
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    hk = re.findall(r"\{ key: '([a-z]+)', name: '([^']+)', cost: \[(\d+), (\d+)\]", hud)
    assert len(hk) == len(sim.SHOP), (len(hk), len(sim.SHOP))
    for (k, nm, cm, cg), sp in zip(hk, sim.SHOP):
        assert k == sp["key"] and nm == sp["name"] and (int(cm), int(cg)) == tuple(sp["cost"]), (k, sp["key"])
    print("  js sync OK — art.js 배치 · render.js 속도/유닛 순서 · hud.js 상점 %d종 일치" % len(hk))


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
    run(g2, sim.PREP_FIRST + 0.5)
    assert p2.wave_active and p2.stage == 1
    print("  manual start OK — 정비 대기 후 [시작] · 클리어 후 자동시작 없음 · 자동진행 토글")


def test_maze_and_blocking():
    g = new_game()
    p = start(g)
    p.minerals = 4000
    base_len = len(p.path)
    assert base_len >= 100
    # 통로 위에 성큰을 세우면 경로가 옆 칸으로 비켜 길이가 늘어난다
    assert p.build("sunken", 10, 2) is None, "통로 타워 건설 실패"
    assert len(p.path) >= base_len + 2, (len(p.path), base_len)
    # 같은 x=10 통로의 나머지 한 칸을 막으면 길이 완전히 막혀 거부된다
    err = p.build("sunken", 10, 1)
    assert err and "막힙니다" in err, err
    assert sim.bfs_path(p.blocked_tiles()) is not None
    # 지그재그로 통로를 더 꼬면 경로가 계속 길어진다
    prev = len(p.path)
    for xy in [(14, 1), (18, 2), (22, 1)]:
        assert p.build("sunken", *xy) is None, xy
    assert len(p.path) > prev, (len(p.path), prev)
    print("  maze OK — 경로", base_len, "→", len(p.path), "· 차단 거부:", err[:22])


def test_build_upgrade_sell():
    g = new_game()
    p = start(g)
    m0 = p.minerals
    cost = p.cost_for("sunken")[0]
    assert p.build("sunken", 6, 2) is None
    assert abs(p.minerals - (m0 - cost)) < 0.6
    tw = list(p.towers.values())[0]
    assert p.build("sunken", 6, 2) is not None       # 중복
    assert p.build("sunken", 4, 8) is not None       # 절벽 벽
    p.minerals = 800
    p.gas = 300
    assert p.upgrade(tw.id) is None and tw.type == sim.TIDX["greater"]
    assert p.upgrade(tw.id) is None and tw.type == sim.TIDX["king"]
    assert p.upgrade(tw.id) is not None
    # 탐지탑 건설
    assert p.build("detector", 10, 2) is None
    assert any(sim.TOWERS[t.type]["key"] == "detector" for t in p.towers.values())
    before = p.minerals
    assert p.sell(tw.id) is None and tw.id not in p.towers
    assert p.minerals > before
    assert p.global_up("weapon") is None and p.weapon == 1
    assert p.global_up("adrenal") is None and p.adrenal == 1
    print("  build/upgrade/sell OK — 무기 x%.2f · 탐지탑 포함" % p.weapon_mult())


def test_shop_and_civilians():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    p.gas = 1000
    assert len(sim.SHOP) >= 20, len(sim.SHOP)
    m0 = p.minerals
    assert p.summon("marine", 10, 12) is None
    assert abs(p.minerals - (m0 - 45)) < 0.6, p.minerals
    assert p.summon("marine", 10, 12) is not None      # 같은 자리
    assert p.summon("hydralisk", 11, 12) is None
    assert p.summon("kerrigan", 12, 12) is None
    assert len(p.units) == 3
    # 절벽 벽 · 타워 타일 · 입구 주변에는 배치 불가
    assert p.summon("marine", 4, 8) is not None
    assert p.build("sunken", 6, 2) is None
    assert p.summon("marine", 6, 2) is not None
    assert p.summon("marine", 0, 2) is not None
    # 유닛은 길을 막지 않는다 (타워만 차단)
    for x in range(12, 22):
        p.minerals = 500
        p.build("sunken", x, 2)
    assert p.unit_at(10, 12) is not None
    # 킬 10당 시민 1기
    p.civ = 0
    p.kills_to_civ = 0
    for _ in range(10):
        m = sim.Monster(9999, sim.MIDX["zergling"], 1, d=5)
        p.monsters.append(m)
        p.kill(None, m)
    assert p.civ >= 1, p.civ
    print("  shop/civ OK — 유닛", len(p.units), "· 시민", p.civ, "· 상점", len(sim.SHOP), "종")


def test_gacha():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    p.gas = 500
    p.civ = 50
    m0 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    assert abs(p.minerals - (m0 - 90)) < 0.6, p.minerals
    assert len(p.units) >= 1
    c0 = p.civ
    assert g.cmd(p, {"t": "gacha", "kind": "civ"}) is None
    assert abs(p.civ - (c0 - 2)) < 0.01, p.civ
    # 여러 번 뽑으면 1기/다수/영웅 대박이 모두 나온다
    random.seed(20261218)
    kinds = set()
    for _ in range(140):
        p.units = {}
        p.minerals = 1000
        p.gas = 300
        assert p.gacha("hero") is None
        ev = [e for e in p.events if e["k"] == "gacha"][-1]["res"]
        kinds.add(ev["kind"])
        if ev["kind"] == "hero":
            assert any(SHOP["tier"] == 4 for SHOP in sim.SHOP if SHOP["name"] in ev["units"])
    assert kinds >= {"unit", "jackpot", "hero"}, kinds
    print("  gacha OK — 결과 종류", sorted(kinds))


def test_cloak_detection_scan():
    g = new_game()
    p = start(g)
    p.minerals = 5000
    p.gas = 500
    assert p.build("sunken", 10, 2) is None
    idx = next(i for i, (px, py) in enumerate(p.path)
               if (px - 10.5) ** 2 + (py - 2.5) ** 2 < 2.8 ** 2)
    m = sim.Monster(77, sim.MIDX["darktemplar"], 1, d=idx)
    m.speed = 0.0
    m.x, m.y, _, _ = sim.pos_on(p.path, m.d)
    p.monsters.append(m)
    hp0 = m.hp + m.shield
    for _ in range(30):
        p.tick(0.05)
    assert abs(m.hp + m.shield - hp0) < 0.01, "은신 유닛은 탐지 없이 맞지 않아야 한다"
    # 탐지탑을 세우면 탐지 범위 안에서 공격받는다
    assert p.build("detector", 12, 2) is None
    assert p.is_detected(m)
    for _ in range(40):
        p.tick(0.05)
    assert m.hp + m.shield < hp0, "탐지된 은신 유닛은 공격받아야 한다"
    # 전술 스캔: 탐지탑 없이도 10초간 모든 은신 유닛 탐지
    g2 = new_game()
    p2 = start(g2)
    p2.minerals = 3000
    assert p2.build("sunken", 10, 2) is None
    m2 = sim.Monster(78, sim.MIDX["ghost"], 1, d=idx)
    m2.speed = 0.0
    m2.x, m2.y, _, _ = sim.pos_on(p2.path, m2.d)
    p2.monsters.append(m2)
    hp2 = m2.hp
    for _ in range(20):
        p2.tick(0.05)
    assert m2.hp == hp2
    assert g2.cmd(p2, {"t": "scan"}) is None and p2.scan_t > 0
    for _ in range(30):
        p2.tick(0.05)
    assert m2.hp < hp2, "전술 스캔 중에는 은신 유닛이 공격받아야 한다"
    # 보호막 유닛(아콘)은 보호막이 먼저 깎인다
    m3 = sim.Monster(79, sim.MIDX["archon"], 1, d=5)
    assert m3.shield > 0 and m3.maxshield > 0
    hp_before = m3.hp
    p2.damage(None, m3, 40)
    assert m3.shield < m3.maxshield and m3.hp == hp_before
    print("  cloak/scan/shield OK — 탐지·전술 스캔·아콘 보호막")


def test_lotto():
    g = new_game()
    p = start(g)
    p.civ = 200
    kinds = {}
    for _ in range(120):
        err = g.lotto(p, "civ")
        assert err is None, err
        kinds[p.events[-1]["res"]["kind"]] = 1
    assert len(kinds) >= 2, kinds
    p.civ = 0
    assert g.lotto(p, "civ") is not None
    print("  lotto OK —", sorted(kinds))


def test_leak_and_death():
    g = new_game()
    p = start(g)
    assert g.cmd(p, {"t": "start"}) is None
    run(g, 1.0)
    assert p.stage == 1 and p.wave_active
    lives0 = p.lives
    run(g, 90)
    assert p.lives < lives0, (p.lives, lives0)
    p.lives = 1
    p.monsters = []
    p.queue = []
    m = sim.Monster(1234, sim.MIDX["zergling"], 1, d=len(p.path) - 0.2)
    p.monsters.append(m)
    run(g, 1.0)
    assert not p.alive and p.over
    print("  leak/death OK — 라이프", p.lives)


def test_stage_table():
    assert sim.WAVE_MAX == 30
    for n in range(1, sim.WAVE_MAX + 1):
        assert sim._wave_def(n) and sim.stage_info(n)["name"]
    for n in (10, 15, 20, 25):
        assert sim.stage_info(n)["mini"], n
    assert sim.stage_info(30)["boss"]
    hp = [sim.stage_hp(n) for n in range(1, sim.WAVE_MAX + 1)]
    assert hp[0] < hp[9] < hp[19] < hp[29]
    for a in (0, 10):
        assert sum(hp[a:a + 10]) / 10 < sum(hp[a + 10:a + 20]) / 10
    assert sim.MONSTERS["hero_archon"]["hp"] == 9999
    assert sim.MONSTERS["hero_archon"]["boss"]
    early = {k for k, _c in sim._wave_def(1)}
    assert not any(sim.MONSTERS[k]["air"] for k in early)
    late = {k for n in range(21, 31) for k, _c in sim._wave_def(n)}
    for key in ("ultralisk", "torrasque", "archon", "hero_archon"):
        assert key in late, key
    # 물량 웨이브: 대부분 스테이지가 15기 이상, 후반은 대량
    counts = [sum(c for _k, c in sim._wave_def(n)) for n in range(1, 31)]
    assert min(counts) >= 15, counts
    assert max(counts) >= 50, counts
    # 중후반 은신 유닛 (고스트·다크 템플러) 배치
    cloak_stages = [n for n in range(1, 31) if any(sim.MONSTERS[k].get("cloak") for k, _c in sim._wave_def(n))]
    assert 10 in cloak_stages and any(n >= 20 for n in cloak_stages), cloak_stages
    print("  stage table OK — 총 HP %d → %d · 물량 %d~%d기 · 은신 스테이지 %s" %
          (hp[0], hp[-1], min(counts), max(counts), cloak_stages))


def test_save_restore():
    g = new_game()
    p = start(g)
    p.minerals = 3000
    p.gas = 400
    p.civ = 5
    assert p.build("sunken", 8, 2) is None
    assert p.build("cannon", 10, 1) is None
    assert p.summon("hydralisk", 10, 12) is None
    p.stage = 12
    p.lives = 14
    s = p.save_state()
    assert s["stage"] == 12 and len(s["towers"]) == 2 and len(s["units"]) == 1, s
    norm = sim.normalize_save(s)
    g2 = new_game()
    p2 = start(g2)
    assert p2.load_save(norm)
    assert len(p2.towers) == 2 and len(p2.units) == 1
    assert p2.lives == 14 and p2.civ == s["civ"], (p2.civ, s["civ"])
    assert sim.normalize_save("nope") is None
    dirty = sim.normalize_save({"stage": 9, "towers": [["sunken", 8, 2], ["sunken", 8, 2], ["xxxx", 9, 4]],
                                "units": [["hydralisk", 10, 12], ["nope", 8, 8]], "lives": -3})
    assert dirty["stage"] == 9 and len(dirty["towers"]) == 1 and len(dirty["units"]) == 1, dirty
    # 예전 맵(v1) 세이브의 타워 좌표는 버린다
    old = sim.normalize_save({"v": 1, "stage": 5, "towers": [["sunken", 8, 2]], "units": [["hydralisk", 10, 12]]})
    assert old["stage"] == 5 and old["towers"] == [] and old["units"] == []
    # 저장된 타워가 길을 완전히 막으면 뒤에서부터 풀어 준다
    blocky = sim.normalize_save({"stage": 3, "towers": [["sunken", 10, 2], ["sunken", 10, 1]]})
    assert len(blocky["towers"]) == 1, blocky
    print("  save/restore OK — STAGE", norm["stage"], "타워", len(p2.towers), "유닛", len(p2.units))


def test_restore_command():
    g = new_game()
    p = one_player(g)
    save = dict(stage=7, best=6, lives=11, minerals=800, gas=120, civ=4, weapon=3, adrenal=2,
                towers=[["sunken", 8, 2], ["cannon", 10, 1]], units=[["hydralisk", 11, 12]])
    assert g.cmd(p, {"t": "restore", "save": save}) is None
    assert p.stage == 6 and p.lives == 11 and p.weapon == 3
    assert len(p.towers) == 2 and len(p.units) == 1 and p.civ == 4
    assert p.ready and not p.wave_active            # 이어하기도 정비 대기 상태
    assert g.cmd(p, {"t": "start"}) is None
    run(g, 0.5)
    assert p.stage == 7, p.stage
    g2 = new_game()
    p2 = one_player(g2)
    assert g2.cmd(p2, {"t": "restore", "save": {"stage": "x"}}) is not None
    print("  restore command OK — STAGE", p.stage)


def test_online_list():
    g = new_game()
    p1 = one_player(g, "영빈")
    g.new_run(p1, 1)
    assert g.cmd(p1, {"t": "start"}) is None
    p2, _ = g.join("철수", "terran", 1, "tok-철수")
    g.new_run(p2, 4)
    snap = g.snapshot(p2)
    names = {q["n"]: q for q in snap["online"]}
    assert "영빈" in names and "철수" in names, snap["online"]
    assert names["영빈"]["s"] == 1 and names["영빈"]["on"] == 1
    assert names["철수"]["s"] == 4 and names["철수"]["me"] == 1
    snap1 = g.snapshot(p1)
    assert any(q["n"] == "영빈" and q["me"] == 1 for q in snap1["online"])
    print("  online list OK —", [(q["n"], "S%d" % q["s"]) for q in snap["online"]])


def test_announce_and_board():
    g = new_game()
    p = start(g)
    p.stage = 5
    p.wave_active = True
    p.queue = []
    p.monsters = []
    g.tick(0.1)
    assert g.ann and "돌파" in g.ann[-1]["msg"], g.ann
    lb = g.leaderboard(10, p.token)
    assert lb and lb[0]["n"] == p.nick and lb[0]["b"] == 5, lb
    print("  announcement/board OK —", g.ann[-1]["msg"])


def test_thirty_stages_clearable():
    import balance
    r = balance.play(verbose=False, seed=20261218)
    assert r["victory"], {k: v for k, v in r.items() if k != "log"}
    assert r["stage"] == sim.WAVE_MAX
    print("  30 stage clear OK — 라이프", r["lives"], "· 킬", r["kills"], "· 타워", r["towers"],
          "· 유닛", r["units"], "· 무기", r["weapon"], "/ 공속", r["adrenal"], "· 경로", r["path"])


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except AssertionError as e:
                fails += 1
                print(f"  FAIL {name}: {e}")
            except Exception as e:
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"  ERROR {name}: {e}")
    print("실패:", fails)
    sys.exit(1 if fails else 0)
