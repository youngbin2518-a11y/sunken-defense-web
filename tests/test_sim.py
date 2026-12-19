"""개인 물량막기 5.0 서버 시뮬레이션 자동 테스트 — 원작 《개인 물량 막기 1 A2.3 hell》 23라운드 정합 개편판.

실행: python3 tests/test_sim.py

  5.0 규칙
  · ⚔️ 방어 전투 구역: 76×70 대확장 회색 애쉬월드 — 10칸 폭 사각 소용돌이 통로 + 4개 코너 10×10 섹터(1~4구역) + 생명 건물(코어, HP 1000)
    유닛 1기 = 2×2 타일(4칸) — 섹터마다 5×5 슬롯 25기 자리 (섹터 100타일 = 25슬롯)
    (평행 통로 사이 절벽 20~23칸 · 최장 사거리 18칸도 절벽 너머를 쏘지 못한다)
  · 💠 유닛 선택 구역: 1구역→2구역→3구역→4구역 순서로 각 구역의 유닛 세트(비콘) 1개씩 총 4회 편성 (각 세트=5기 → 총 20기)
  · 🏛️ 업그레이드 건물 구역: 4종족/분류 × 공격력·방어력 = 8종 — 에볼루션 챔버(저그 공/방) ·
       프로토스 코어·파일런(프로토스 공/방) · 사이언스 퍼실리티(테란 보병 공/방) · 테란 아머리(테란 기계 공/방)
  · 🎲 정비 시간 추가 뽑기: Round 1 돌파 후 다음 라운드 시작 전(!wave_active && picks_done)에 미네랄 120(선택권 우선)으로 유닛 1기
       (지정 섹터/자동 섹터 배치) · 최대 인구수는 라운드 돌파마다 +2 자동 확장(20→45) · 정비 시간 판매·중복정리(60% 환급)
  · 원작 scenario.chk 그대로 23라운드 · 라운드마다 480기(동시 150기 상한 · 30기 배치 · 통로 9레인 폭 전체) · 11라운드만 1,120기 → 총 11,680기
    R1 공생충 → R2 저글링 → R3 히드라 → R4 질럿 → R5 드라군 → R6 골리앗 → R7 아콘 → R8 시즈탱크 → R9 울트라 →
    R10 포식자 → R11 추적 도살자 → R12 아이어 광전사 → R13 불멸자 → R14 암흑 기사 → R15 스파르타 중대 →
    R16 공성 파괴단 → R17 토라스크 → R18 사라 케리건 → R19 황혼 집정관 → R20 심판관 → R21 감염된 케리건 →
    R22 감염된 듀란 → Final 23 짐 레이너 (UNIx HP·armor·무기 데미지 → MONSTERS)
  · 상점 소환 없음 · 패시브 수입 없음 · 전사 병력은 라운드 돌파 시 복귀 · 라운드 돌파마다 선택권(🎫) +1 적립 → 추가 뽑기(도박)
  · Round 1~Final 23 · 세이브 v13
"""
import math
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


def pick_all(g, p, form=(1, 1, 1, 0)):
    """표준 편성: 1→2→3→4구역 순서로 세트 선택 (질럿 선봉대·기계화 소대·시즈 포격대·스톰 성소)."""
    for sec in (1, 2, 3, 4):
        err = g.cmd(p, {"t": "pick", "sec": sec, "set": int(form[sec - 1])})
        assert err is None, err


def finish_round(g, p, secs=2000):
    for _ in range(int(secs / 0.05)):
        g.tick(0.05)
        if p.over or (p.ready and not p.wave_active):
            break


# ---------------------------------------------------------------------------
def test_map():
    assert (sim.GX, sim.GY) == (76, 70), (sim.GX, sim.GY)
    assert sim.LANE_W == 10
    assert sim.SPAWN == (0, 5) and sim.EXIT == (41, 35)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    assert set(''.join(sim.LAYOUT)) == set('#.SE')
    assert sim.SECTOR_N == 4 and len(sim.SECTOR_ROWS) == sim.GY
    sec_area = {k: 0 for k in (1, 2, 3, 4)}
    for y in range(sim.GY):
        for x in range(sim.GX):
            ch, sx = sim.LAYOUT[y][x], sim.SECTOR[y][x]
            if ch == '#':
                assert sx == 0
            elif sx in (1, 2, 3, 4):
                assert ch == '.'
                sec_area[sx] += 1
    # 코너 섹터 = 10×10 타일(100칸) × 4 = 400칸
    assert sec_area == {1: 100, 2: 100, 3: 100, 4: 100}, sec_area
    assert all(sim.SECTOR[y][x] == 1 for y in range(0, 10) for x in range(66, 76))
    assert all(sim.SECTOR[y][x] == 2 for y in range(60, 70) for x in range(0, 10))
    assert all(sim.SECTOR[y][x] == 3 for y in range(30, 40) for x in range(0, 10))
    assert all(sim.SECTOR[y][x] == 4 for y in range(30, 40) for x in range(30, 40))
    floor_n = sum(1 for row in sim.LAYOUT for ch in row if ch != '#')
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert floor_n == 2650 and cnt == 400, (floor_n, cnt)
    assert {k: len(v) for k, v in sim.SECTOR_TILES.items()} == {1: 100, 2: 100, 3: 100, 4: 100}
    # 2×2 슬롯 모델 — 섹터마다 5×5 = 25슬롯(앵커 짝수 정렬, 4타일 모두 같은 섹터 안)
    assert sim.UNIT_TILES == 2 and sim.SLOT_N == 5
    assert {k: len(v) for k, v in sim.SECTOR_SLOTS.items()} == {1: 25, 2: 25, 3: 25, 4: 25}
    for sec, slots in sim.SECTOR_SLOTS.items():
        assert len(set(slots)) == 25
        for (ax, ay) in slots:
            assert ax % 2 == 0 and ay % 2 == 0 and sim.is_slot_anchor(ax, ay)
            assert all(sim.SECTOR[ay + dy][ax + dx] == sec for dy in (0, 1) for dx in (0, 1)), (sec, ax, ay)
            cx, cy = sim.slot_center(ax, ay)
            assert (int(cx), int(cy)) == (ax, ay) or sim.unit_anchor(type("U", (), {"x": cx, "y": cy})()) == (ax, ay)
        assert sim.SLOT_GEOM[slots[0]][0] >= 0.0
    assert sim.slot_anchor(67, 5) == (66, 4) and sim.slot_anchor(66, 4) == (66, 4)
    assert sim.slot_center(66, 4) == (67.0, 5.0)
    # 진행거리 순서 1→2→3→4
    rng = {k: (min(sim.TILE_S[t] for t in v), max(sim.TILE_S[t] for t in v)) for k, v in sim.SECTOR_TILES.items()}
    assert rng[1][1] < rng[2][0] and rng[2][1] < rng[3][0] and rng[3][1] < rng[4][0], rng
    # 섹터 한도: max(5, ceil(최대 인구수/4)) — 20→5 … 40→10 (슬롯 25개 안에서)
    assert [sim.sector_cap_for(v) for v in (17, 20, 24, 28, 32, 36, 40)] == [5, 5, 6, 7, 8, 9, 10]
    # 평행 통로 사이 절벽 벽('#') 두께 — 상단↙안쪽 20칸 · 안쪽↙하단 20칸 · 안쪽 끝↔오른쪽 23칸 (모두 20칸 이상)
    assert sum(1 for y in range(10, 30) if sim.LAYOUT[y][40] == '#') == 20
    assert sum(1 for y in range(40, 60) if sim.LAYOUT[y][40] == '#') == 20
    assert sum(1 for x in range(43, 66) if sim.LAYOUT[35][x] == '#') == 23
    assert sim.LAYOUT[5][30] == '.' and sim.LAYOUT[35][20] == '.' and sim.LAYOUT[15][30] == '#' and sim.LAYOUT[35][41] == 'E' and sim.LAYOUT[5][0] == 'S' and sim.LAYOUT[65][0] == '.'
    assert sim.CLIFF_T_TOP == 20 and sim.CLIFF_T_BOT == 20 and sim.CLIFF_T_RIGHT == 23
    assert min(sim.CLIFF_T_TOP, sim.CLIFF_T_BOT, sim.CLIFF_T_RIGHT) >= 20
    assert abs(sim.CL_LEN - 256.47) < 1.0, sim.CL_LEN
    assert sim.SPEED_SCALE > 2.0, "확장 통로 길이에 맞춘 적 이동속도 배율"
    print("  map OK — 76×70 10칸 소용돌이 · 코너 4섹터(10×10=100칸×4=%d · 2×2 슬롯 25×4) · 입구(0,5)→코어(41,35) · 절벽 20/20/23칸" % cnt)


def test_range_safety_expanded_cliffs():
    """확장 전장 핵심 조건 — 가장 긴 사거리(18칸 시즈탱크)도 절벽 너머 다른 통로·스폰 입구를 쏘지 못한다."""
    max_rng = max(s["range"] for s in sim.SHOP)
    assert abs(max_rng - 18.0) < 1e-9, max_rng
    floor_tiles = [(x, y) for y in range(sim.GY) for x in range(sim.GX) if sim.LAYOUT[y][x] != '#']

    def crosses_wall(ax, ay, bx, by):
        d = math.hypot(bx - ax, by - ay)
        n = max(1, int(d / 0.2))
        for i in range(1, n):
            t = i / n
            x = int(ax + (bx - ax) * t)
            y = int(ay + (by - ay) * t)
            if sim.LAYOUT[y][x] == '#':
                return True
        return False

    # 유닛은 2×2 슬롯(타일 4칸)을 차지 — 슬롯의 네 타일 중심에서 쏴도 절벽을 넘지 못해야 한다
    checked = 0
    for sec, slots in sim.SECTOR_SLOTS.items():
        for (ax, ay) in slots:
            for (ox, oy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
                px, py = ax + ox, ay + oy
                if not crosses_wall(ax + 1.0, ay + 1.0, px + 0.5, py + 0.5):
                    pass
                axw, ayw = px + 0.5, py + 0.5
                for (tx, ty) in floor_tiles:
                    if sim.SECTOR[ty][tx] == sec:
                        continue
                    if crosses_wall(ax + 1.0, ay + 1.0, axw, ayw):
                        continue
                    d = math.hypot(tx + 0.5 - axw, ty + 0.5 - ayw)
                    if d <= max_rng:
                        assert not crosses_wall(axw, ayw, tx + 0.5, ty + 0.5), \
                            ("절벽 너머 사거리 침범", sec, (ax, ay), (tx, ty), round(d, 2))
                        checked += 1
    # 대표 거리: 3구역 ↔ 상단 통로 29.5타일, 4구역 ↔ 상단 통로 30타일, 2구역 ↔ 안쪽 통로 29.5타일 — 모두 18타일 초과
    assert abs(34.5 - 5.0) > max_rng and abs(35.5 - 5.5) > max_rng and abs(65.5 - 35.5) > max_rng
    assert checked > 20000, checked
    print("  cliffs/range OK — 절벽 20·20·23칸 · 최장 사거리 18칸 절벽 너머 침범 0 (검사 쌍 %d)" % checked)


def test_r1_r3_no_spawn_sniping():
    """Round 1~3 — 3·4구역(안쪽 코너·코어 앞, 시즈탱크·스톰 포함) 유닛은 스폰 직후 상단 통로의 적을 사격하지 못한다."""
    g = new_game()
    p = start(g)
    pick_all(g, p, (1, 1, 1, 0))       # 3구역 시즈 포격대(탱크 18칸) · 4구역 스톰 성소(하이템플러)
    # ---- 1) 직접 표적 판정: 상단 통로(스폰 입구·우상단 접근로)·오른쪽 세로·하단 통로의 적은 3·4구역 사거리 밖 ----
    spawn_side = [(2, 5), (10, 5), (25, 5), (45, 5), (60, 5), (71, 12), (71, 30), (71, 50), (71, 62), (40, 65), (10, 65)]
    for u in p.units.values():
        sec = sim.sector_of(*sim.unit_anchor(u))
        if sec not in (3, 4):
            continue
        rng = sim.SHOP[sim.SIDX[u.key]]["range"]
        air = sim.SHOP[sim.SIDX[u.key]]["air"]
        for (mx, my) in spawn_side:
            m = sim.Monster(90000 + int(mx), sim.MIDX["broodling"], 1)
            m.x, m.y = mx + 0.5, my + 0.5
            p.monsters = [m]
            tgt = p.pick_target(u.x, u.y, rng, air)
            assert tgt is None, ("%d구역 %s 이(가) 스폰 쪽 적을 사격" % (sec, u.key), (mx, my), round(math.hypot(m.x - u.x, m.y - u.y), 2), rng)
        # 같은 안쪽 통로의 적은 정상적으로 사격 가능 (테스트 유효성)
        if sec == 3 and rng >= 8.0:
            m = sim.Monster(90001, sim.MIDX["broodling"], 1)
            m.x, m.y = 12.5, 35.5
            p.monsters = [m]
            assert p.pick_target(u.x, u.y, rng, air) is not None, ("%d구역 %s 안쪽 통로 표적 없음" % (sec, u.key), u.x, u.y, rng)
        p.monsters = []
    # ---- 2) 실제 Round 1~3 진행: 어떤 사격도 스폰 직후 구간(s<44)에 닿지 않는다 ----
    shots = []                          # (섹터, 대상 적의 진행거리 s)

    orig_emit = p.emit

    def spy(ev):
        if ev.get("k") == "sh" and ev.get("t", 1) < 0:
            ux, uy = ev.get("x", 0), ev.get("y", 0)
            sec = sim.sector_of(int(ux), int(uy))
            ts = sim.nearest_dist(sim.CL_PTS, ev.get("tx", 0), ev.get("ty2", 0))
            shots.append((sec, ts))
        orig_emit(ev)

    p.emit = spy
    for stage in (1, 2, 3):
        shots.clear()
        assert g.cmd(p, {"t": "start"}) is None
        for _ in range(40000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        assert not p.over and p.cleared == stage, (stage, p.cleared, p.lives)
        assert shots, "Round %d 아군 사격 이벤트 없음" % stage
        min_all = min(ts for _sec, ts in shots)
        assert min_all > 44.0, ("스폰 입구 근처에서 사격됨", stage, round(min_all, 1))
        for sec in (3, 4):
            sec_shots = [ts for sc, ts in shots if sc == sec]
            if sec_shots:               # 초반 라운드는 1·2구역에서 다 막혀 3·4구역까지 오지 않을 수도 있다 — 온 경우엔 반드시 왼쪽 통로(S2 이후 s>190)만
                assert min(sec_shots) > 190.0, ("%d구역이 상단/오른쪽 통로 적을 사격" % sec, stage, round(min(sec_shots), 1), len(sec_shots))
        for sec in (1, 2):
            sec_shots = [ts for sc, ts in shots if sc == sec]
            assert sec_shots, ("Round %d %d구역 사격 없음" % (stage, sec))
            assert min(sec_shots) > (44.0 if sec == 1 else 170.0), (sec, stage, round(min(sec_shots), 1))
    print("  range safety OK — R1~R3 3·4구역(탱크·스톰)은 스폰·상단 통로 적을 쏘지 않는다 (직접 표적 판정 0 · 실제 사격 최소 s %.1f)" % min_all)


def test_sets_and_buildings():
    """💠 1~4구역 유닛 세트(비콘) · 🏛️ 업그레이드 건물 4동(4종족/분류 × 공/방 = 8업글)."""
    assert len(sim.SELECT_SETS) == 4
    for sec, opts in enumerate(sim.SELECT_SETS, 1):
        assert len(opts) == 4, (sec, len(opts))
        ids = set()
        for s_ in opts:
            assert s_["name"] and s_["desc"] and s_["tag"]
            assert s_["id"] not in ids
            ids.add(s_["id"])
            total = 0
            for key, c in s_["units"]:
                assert key in sim.SIDX, (sec, s_["id"], key)
                assert c >= 1
                total += c
            assert total == sim.SET_UNITS_PER_SET == 5, (sec, s_["id"], total)
    net = sim.SELECT_SETS_NET
    assert len(net) == 4 and all(len(x) == 4 for x in net)
    for sec in range(4):
        for j, s_ in enumerate(net[sec]):
            assert s_["i"] == j and s_["n"] == sim.SELECT_SETS[sec][j]["name"]
            assert sum(c for _si, c in s_["u"]) == 5
            for si, c in s_["u"]:
                assert 0 <= si < len(sim.SHOP) and c >= 1

    # 업그레이드 8종 = 4분류(저그/프로토스/테란 보병/테란 기계) × 공격력·방어력
    assert len(sim.UPG_KINDS) == 8
    assert set(sim.UPG_KINDS) == set(sim.UPG_ATK_KINDS) | set(sim.UPG_DEF_KINDS)
    assert len(sim.UPG_ATK_KINDS) == 4 and len(sim.UPG_DEF_KINDS) == 4
    assert sim.UPG_NAME["zerg_atk"] == "저그 공격력" and sim.UPG_NAME["zerg_def"] == "저그 방어력"
    assert sim.UPG_NAME["protoss_atk"] == "프로토스 공격력" and sim.UPG_NAME["protoss_def"] == "프로토스 방어력"
    assert sim.UPG_NAME["terran_bio_atk"] == "테란 보병 공격력" and sim.UPG_NAME["terran_bio_def"] == "테란 보병 방어력"
    assert sim.UPG_NAME["terran_mech_atk"] == "테란 기계 공격력" and sim.UPG_NAME["terran_mech_def"] == "테란 기계 방어력"
    # 건물 4동 × 2종 매핑: 아머리=테란 기계 · 에볼루션 챔버=저그 · 사이언스 퍼실리티=테란 보병 · 코어·파일런=프로토스
    assert len(sim.BUILDINGS) == 4
    seen = []
    for b in sim.BUILDINGS:
        assert b["name"] and b["eng"] and b["desc"]
        assert len(b["ups"]) == 2
        seen += b["ups"]
    assert sorted(seen) == sorted(sim.UPG_KINDS) and len(seen) == 8
    for kind in sim.UPG_KINDS:
        assert kind in sim.UPG_NAME
        assert sim.Session.UPG_MAX[kind] >= 1 and sim.Session.UPG_COST[kind][0] > 0
        assert 0 <= sim.building_of_up(kind) <= 3
    assert sim.BUILDINGS[0]["ups"] == ["terran_mech_atk", "terran_mech_def"]
    assert sim.BUILDINGS[1]["ups"] == ["zerg_atk", "zerg_def"]
    assert sim.BUILDINGS[2]["ups"] == ["terran_bio_atk", "terran_bio_def"]
    assert sim.BUILDINGS[3]["ups"] == ["protoss_atk", "protoss_def"]
    assert [b["n"] for b in sim.BUILDINGS_NET] == ["테란 아머리", "에볼루션 챔버", "사이언스 퍼실리티", "프로토스 코어·파일런"]
    # 유닛 분류 태그 (브리프 지정)
    want = {
        "zerg": {"zergling", "hydralisk", "mutalisk", "lurker", "guardian", "torrasque", "kerrigan"},
        "protoss": {"zealot", "dragoon", "darktemplar", "hightemplar", "reaver", "archon"},
        "terran_bio": {"marine", "firebat", "ghost"},
        "terran_mech": {"vulture", "goliath", "tank", "rayner", "battlecruiser"},
    }
    assert all(s_["cls"] in sim.ALLY_CLASSES for s_ in sim.SHOP)
    for cls, keys in want.items():
        assert {s_["key"] for s_ in sim.SHOP if s_["cls"] == cls} == keys, (cls, sorted(keys))
    print("  sets/buildings OK — 4구역 × 4세트(각 5기) · 4분류 × 공/방 = 8업글 · 유닛 분류 태그 21종")
def test_pick_order_and_formation():
    """편성 규칙: 1→2→3→4구역 순서·중복 금지·4회로 완성·고른 즉시 해당 섹터에 5기 배치."""
    g = new_game()
    p = start(g)
    assert p.picks == [-1, -1, -1, -1] and p.next_pick_sector() == 1 and not p.picks_done()
    assert p.minerals == 0 and p.supply_cap() == sim.SUPPLY_START == 20
    # 편성 전에는 라운드 시작 불가
    err = g.cmd(p, {"t": "start"})
    assert err and "1~4구역" in err and "0/4" in err, err
    # 순서 위반: 1구역 전에 2구역은 거부
    err = g.cmd(p, {"t": "pick", "sec": 2, "set": 0})
    assert err and "1구역" in err, err
    assert p.picks == [-1, -1, -1, -1] and len(p.units) == 0
    # 없는 세트 인덱스 거부
    assert g.cmd(p, {"t": "pick", "sec": 1, "set": 9}) is not None
    assert g.cmd(p, {"t": "pick", "sec": 1, "set": -1}) is not None
    # 정상: 1구역 세트 1 → 해당 섹터에 5기 자동 배치
    assert g.cmd(p, {"t": "pick", "sec": 1, "set": 1}) is None
    assert p.picks == [1, -1, -1, -1] and p.next_pick_sector() == 2
    assert len(p.units) == 5 and p.sector_counts()[1] == 5
    keys = {u.key for u in p.units.values()}
    assert keys == {"zealot", "dragoon"} and sum(1 for u in p.units.values() if u.key == "zealot") == 3
    for u in p.units.values():
        assert sim.sector_of(int(u.x), int(u.y)) == 1
    # 중복(이미 고른 1구역) / 순서 위반(3구역) 거부
    assert g.cmd(p, {"t": "pick", "sec": 1, "set": 0}) is not None
    assert g.cmd(p, {"t": "pick", "sec": 3, "set": 0}) is not None
    assert g.cmd(p, {"t": "pick", "sec": 2, "set": 0}) is None
    assert g.cmd(p, {"t": "pick", "sec": 3, "set": 1}) is None
    assert g.cmd(p, {"t": "pick", "sec": 4, "set": 0}) is None
    assert p.picks == [1, 0, 1, 0] and p.picks_done() and p.next_pick_sector() == 0
    assert len(p.units) == 20 and p.sector_counts() == {1: 5, 2: 5, 3: 5, 4: 5}
    assert p.supply_used() == 20 and p.supply_cap() == 20
    # 5번째 선택은 거부
    err = g.cmd(p, {"t": "pick", "sec": 1, "set": 0})
    assert err and "완료" in err, err
    # 이제 라운드 시작 가능
    assert g.cmd(p, {"t": "start"}) is None
    assert p.wave_active and p.stage == 1
    print("  pick/formation OK — 1→2→3→4 순서·중복 금지·4회 완성(20기·섹터 5/5/5/5)·편성 전 시작 차단")


def test_no_infinite_summon():
    """5.0: 상점 무한 소환 제거 — 자원은 전투 보상으로만. 패시브 수입 0."""
    g = new_game()
    p = start(g)
    pick_all(g, p)
    # 상점 소환은 여전히 거부 (유닛은 비콘 편성 + 정비 시간 추가 뽑기로만)
    for k in ("zergling", "marine", "battlecruiser"):
        err = g.cmd(p, {"t": "summon", "k": k, "x": 35, "y": 2})
        assert err and "5.0" in err, err
    assert len(p.units) == 20
    # 패시브 수입 없음 — 정비 대기 10초를 보내도 자원 0
    p.minerals = 0
    run(g, 10)
    assert p.minerals == 0, p.minerals
    # 라운드 시작 → 킬·돌파 보상으로만 자원이 늘어난다 (원작 R1 공생충 480기)
    assert g.cmd(p, {"t": "start"}) is None
    finish_round(g, p)
    assert not p.over and p.cleared == 1
    assert p.kills == 480 and p.minerals > 0, (p.kills, p.minerals)
    m_after = p.minerals
    assert m_after >= 60 + 22 * 1, m_after      # 돌파 보너스 이상
    assert m_after == 480 * 1 + (60 + 22), m_after   # 공생충 1 × 480(킬보상 0.65배) + R1 돌파 82
    assert p.tickets == 1, p.tickets                # 원작 "선택권 적립" — 라운드 돌파 +1
    # 정비 중에도 자원이 저절로 늘지 않는다
    run(g, 5)
    assert abs(p.minerals - m_after) < 1e-6, (p.minerals, m_after)
    # 일꾼 수입·보상 없음
    assert p.civ == 0
    print("  no-summon OK — 상점 소환 거부 · 패시브 수입 0 · 킬·돌파 보상만 (R1 후 %d)" % int(m_after))


def test_gacha_between_stages_and_supply():
    """🎲 정비 시간 추가 뽑기 — 선택권 우선/미네랄 120 · 섹터 지정/자동 · 최대 인구 자동 확장(+2/라운드)."""
    g = new_game()
    p = start(g)
    err = g.cmd(p, {"t": "gacha", "sector": 1})
    assert err and ("편성" in err or "미네랄" in err), err
    pick_all(g, p, (1, 1, 1, 0))
    assert len(p.units) == 20 and p.supply_cap() == sim.SUPPLY_START == 20
    # 인구 20/20 가득 → 인구 부족 + 라운드 돌파 자동 확장(+2) 안내
    p.minerals = 500
    err = g.cmd(p, {"t": "gacha", "sector": 1})
    assert err and "인구 부족" in err and "라운드를 돌파하면" in err and ("+%d" % sim.SUPPLY_STEP) in err, err
    assert len(p.units) == 20 and p.minerals == 500
    p.minerals = 0
    # 전투 중에는 추가 뽑기 불가
    assert g.cmd(p, {"t": "start"}) is None
    p.minerals = 500
    err = g.cmd(p, {"t": "gacha", "sector": 1})
    assert err and "전투 중" in err, err
    finish_round(g, p)
    assert p.cleared == 1 and p.ready and not p.wave_active
    # 인구 자동 확장: Round 1 돌파 → 20 + 2 = 22 (업그레이드 명령 없음)
    assert p.supply_cap() == 22 and p.sector_cap() == sim.sector_cap_for(22) == 6
    assert p.tickets == 1, p.tickets
    m0 = p.minerals
    cnt3 = p.sector_count(3)
    # 선택권 1장 먼저 사용 · 미네랄 유지
    assert g.cmd(p, {"t": "gacha", "sector": 3}) is None
    assert len(p.units) == 21 and p.sector_count(3) == cnt3 + 1
    assert p.tickets == 0 and abs(p.minerals - m0) < 1e-6, (p.tickets, p.minerals, m0)
    # 선택권이 없으면 미네랄 120 차감
    assert g.cmd(p, {"t": "gacha", "sector": 3}) is None
    assert len(p.units) == 22 and abs(p.minerals - (m0 - sim.GACHA_COST)) < 1e-6, (p.minerals, m0)
    # 22/22 가득 → 더는 불가 (라운드 돌파로 +2)
    p.minerals = 1000
    p.tickets = 1
    err = g.cmd(p, {"t": "gacha", "sector": 3})
    assert err and "인구 부족" in err and len(p.units) == 22 and p.tickets == 1, err
    # 선택권 0 + 자원 0 → 미네랄 부족 안내
    p.cleared = 2
    p.tickets = 0
    p.minerals = 0
    err = g.cmd(p, {"t": "gacha", "sector": 1})
    assert err and "미네랄" in err, err
    assert p.supply_cap() == 24
    # 자동 확장 곡선: 기본 20 → 돌파 1회 +2 → 최대 45
    for c, cap in ((0, 20), (1, 22), (2, 24), (5, 30), (10, 40), (12, 44), (13, 45), (23, 45)):
        p.cleared = c
        assert p.supply_cap() == cap, (c, p.supply_cap())
    assert sim.sector_cap_for(20) == 5 and sim.sector_cap_for(45) == 12
    # Ask: 선택한 섹터가 가득 차면 다른 빈 섹터 자동 선택 (최대 인구 45·섹터 한도 12)
    p.cleared = 23
    p.minerals = 5000
    p.tickets = 0
    while p.sector_count(1) < p.sector_cap():
        assert p.spawn_unit_random("marine", 1) is not None
    assert len(p.units) < p.supply_cap()
    n0 = len(p.units)
    assert g.cmd(p, {"t": "gacha", "sector": 1}) is None
    assert len(p.units) == n0 + 1
    gres = [e for e in p.events if e["k"] == "gacha"][-1]["res"]
    assert gres["sec"] != 1 and gres["auto"] == 1, gres
    print("  gacha OK — 정비 시간 전용 · 선택권 우선/미네랄 %d · 섹터 지정/자동 · 인구 자동 확장 20→45" % sim.GACHA_COST)
def test_prep_sell_and_dedupe():
    """정비 시간 판매·중복정리 — 상점가 60% 환급, 전투 중에는 금지."""
    g = new_game()
    p = start(g)
    pick_all(g, p, (1, 0, 0, 0))
    u = next(iter(p.units.values()))
    spec = sim.SHOP[sim.SIDX[u.key]]
    m0 = p.minerals
    # 전투 중 판매 금지
    assert g.cmd(p, {"t": "start"}) is None
    err = g.cmd(p, {"t": "sell", "id": -u.id})
    assert err and "전투 중" in err, err
    finish_round(g, p)
    assert p.ready and not p.wave_active
    # 정비 시간 판매 → 60% 환급 · 유닛 제거 (R1 에서 전사해 복귀한 유닛이 있을 수 있어 현재 유닛을 다시 고른다)
    u = next(iter(p.units.values()))
    spec = sim.SHOP[sim.SIDX[u.key]]
    m1 = p.minerals
    assert g.cmd(p, {"t": "sell", "id": -u.id}) is None
    assert u.id not in p.units and len(p.units) == 19
    assert abs(p.minerals - (m1 + int(spec["cost"] * 0.6))) < 1e-6, (p.minerals, m1, spec["cost"])
    # 중복 정리: 같은 유닛 3기를 만들고 keep=2 → 1기 판매 60% 환급
    p.minerals = 0
    for _ in range(3):
        v = p.spawn_unit_random("marine", 2)
        assert v is not None
    before = sum(1 for x in p.units.values() if x.key == "marine")
    if before >= 3:
        assert g.cmd(p, {"t": "dedupe", "key": "marine", "keep": 2}) is None
        after = sum(1 for x in p.units.values() if x.key == "marine")
        assert after == 2 and before - after == 1, (before, after)
        assert p.minerals == int(sim.SHOP[sim.SIDX["marine"]]["cost"] * 0.6)
    print("  prep sell/dedupe OK — 정비 시간 전용 · 60% 환급")


def test_battle_clear_and_revive():
    """방어: 완성된 병력이 섹터에 배치되어 라운드를 막고, 전사한 병력은 돌파 시 복귀한다."""
    g = new_game()
    p = start(g)
    pick_all(g, p, (1, 1, 1, 0))
    assert g.cmd(p, {"t": "start"}) is None
    run(g, 4)
    assert p.wave_active and len(p.monsters) + len(p.queue) > 0
    assert p.blocked_n >= 0
    # 전투 중에는 편성 변경 금지
    finish_round(g, p)
    assert p.cleared == 1 and not p.over and p.lives > 0
    assert len(p.units) == 20, len(p.units)
    assert len(p.fallen) == 0
    assert p.kills == 480, p.kills
    # 강제로 병력 2기를 전사 처리 → 다음 라운드 클리어 시 복귀
    us = sorted(p.units.values(), key=lambda u: u.id)[:2]
    for u in us:
        p.fallen.append((u.key, int(u.x), int(u.y)))
        p.units.pop(u.id)
    assert len(p.units) == 18
    p.minerals = 0
    assert g.cmd(p, {"t": "start"}) is None
    # 전투 중 편성(비콘) 변경 거부
    if p.wave_active:
        err = g.cmd(p, {"t": "pick", "sec": 1, "set": 0})
        assert err is not None
    finish_round(g, p)
    assert not p.over and p.cleared == 2
    assert len(p.units) == 20 and len(p.fallen) == 0, (len(p.units), len(p.fallen))
    assert p.kills == 480 + 480, p.kills
    print("  battle/revive OK — R1·R2 돌파 · 전사 2기 복귀(20기 유지) · 킬 %d · 생명 %.0f" % (p.kills, p.lives))


def test_upgrades_buildings():
    """🏛️ 4종족/분류 × 공격력·방어력 8종 — 비용·최대·분류 격리 적용 + 원작 scenario.chk TTK 비율."""
    g = new_game()
    p = start(g)
    pick_all(g, p, (0, 1, 1, 0))          # 화염 방화 소대(테란 보병) + 기계화(테란 기계) + 시즈 + 스톰(프로토스)
    fb = next(u for u in p.units.values() if u.key == "firebat")
    go = next(u for u in p.units.values() if u.key == "goliath")
    # 자원 0 → 거부
    for kind in sim.UPG_KINDS:
        err = g.cmd(p, {"t": "up", "kind": kind})
        assert err and "부족" in err, (kind, err)
    # 8종 모두 1레벨 구매: 비용 차감 · 레벨 +1 · 자기 분류에만 효과
    for kind in sim.UPG_KINDS:
        cls, stat = sim.UPG_CLASS[kind], sim.UPG_STAT[kind]
        atk0 = {c: p.atk_mult_cls(c) for c in sim.ALLY_CLASSES}
        hpm0 = {c: p.unit_hp_mult(k) for c, k in (("terran_bio", "firebat"), ("terran_mech", "goliath"), ("protoss", "zealot"), ("zerg", "zergling"))}
        hp_fb, hp_go = fb.maxhp, go.maxhp
        lv0 = p.up_lv(kind)
        cost = p.up_cost(kind)
        p.minerals = cost + 7
        assert g.cmd(p, {"t": "up", "kind": kind}) is None, kind
        assert p.up_lv(kind) == lv0 + 1
        assert abs(p.minerals - 7) < 1e-6, (kind, p.minerals, cost)
        assert g.cmd(p, {"t": "up", "kind": kind}) is not None
        if stat == "atk":
            assert abs(p.atk_mult_cls(cls) - (1.0 + sim.ATK_STEP * (lv0 + 1))) < 1e-9
            for c2 in sim.ALLY_CLASSES:
                if c2 != cls:
                    assert abs(p.atk_mult_cls(c2) - atk0[c2]) < 1e-12, (kind, c2)
        else:
            for c2 in sim.ALLY_CLASSES:
                k2 = {"terran_bio": "firebat", "terran_mech": "goliath", "protoss": "zealot", "zerg": "zergling"}[c2]
                if c2 == cls:
                    assert p.unit_hp_mult(k2) > hpm0[c2] + 1e-9, (kind, c2)
                    assert abs(p.unit_hp_mult(k2) / hpm0[c2] - (1.0 + sim.DEF_HP_STEP)) < 1e-9
                else:
                    assert abs(p.unit_hp_mult(k2) - hpm0[c2]) < 1e-12, (kind, c2)
            if cls == "terran_bio":
                assert fb.maxhp > hp_fb
            if cls == "terran_mech":
                assert go.maxhp > hp_go
    assert all(p.up_lv(k) == 1 for k in sim.UPG_KINDS)
    # 최대 레벨 제한
    for kind in sim.UPG_KINDS:
        setattr(p, kind, p.UPG_MAX[kind])
        p.minerals = 999999
        err = g.cmd(p, {"t": "up", "kind": kind})
        assert err and "최대" in err, (kind, err)
    assert g.cmd(p, {"t": "up", "kind": "unknown"}) is not None
    assert g.cmd(p, {"t": "up", "kind": "weapon"}) is not None      # 옛 8종 업글 제거됨

    # === 원작 scenario.chk UNIx TTK/히트 비율 ===
    # 23라운드 UNIx 원본: 공생충 HP 1700·방2 / 저글링 2600·방2 / 히드라 3300·방4,
    # 화염방사(파이어뱃) 피해 1500(+240/Lv) → 원작 2방 / 2방 / 3방
    fb_spec = sim.ALLY_SPECS[sim.SIDX["firebat"]]
    assert fb_spec["cls"] == "terran_bio"
    for nm, n, hits in (("broodling", 1, 2), ("zergling", 2, 2), ("hydralisk", 3, 3)):
        ms = sim.MONSTERS[nm]
        hp = ms["hp"] * sim.wave_scale(n)
        dmg = fb_spec["dmg"] * sim.ALLY_DMG_MUL - ms["armor"]
        got = math.ceil(hp / dmg)
        assert got == hits, (nm, "화염방사 히트수", got, "기대", hits, hp, dmg)
    # 원작 적→아군: 저글링 4기에게 화염방사병 1기가 약 4~5초, 공생충 4기에게 약 8초에 녹는다
    fire_hp = fb_spec["hp"] * sim.ALLY_HP_MUL
    mit0 = min(sim.MAX_DMG_REDUCTION, fb_spec["armor"] * sim.ARMOR_BASE_DR)
    for nm, n, lo, hi in (("broodling", 1, 6.0, 11.0), ("zergling", 2, 3.0, 7.0), ("hydralisk", 3, 3.0, 7.0)):
        adps = sim.MONSTERS[nm]["dps"] * (1.0 + sim.ALLY_DMG_GROWTH * (n - 1)) * sim.ENEMY_ALLY_DMG_MUL
        ttk = fire_hp / (adps * (1.0 - mit0) * sim.MAX_ATTACKERS)
        assert lo <= ttk <= hi, (nm, "적→화염방사병 TTK", round(ttk, 2))
    # 같은 4기여도 저글링이 공생충보다 ~2배 빠르게 녹인다(원작 Claws 8f vs Toxic Spores 15f)
    ttk_b = fire_hp / (sim.MONSTERS["broodling"]["dps"] * sim.ENEMY_ALLY_DMG_MUL * (1 - mit0) * sim.MAX_ATTACKERS)
    ttk_z = fire_hp / (sim.MONSTERS["zergling"]["dps"] * (1 + sim.ALLY_DMG_GROWTH) * sim.ENEMY_ALLY_DMG_MUL * (1 - mit0) * sim.MAX_ATTACKERS)
    assert ttk_z < ttk_b * 0.65, (ttk_b, ttk_z)
    # 방어력 업그레이드는 그 분류(테란 보병)의 생존 시간을 늘린다
    gq = new_game()
    q = start(gq)
    pick_all(gq, q)
    lv = 5
    setattr(q, "terran_bio_def", lv)
    hp_mult = q.unit_hp_mult("firebat")
    mit5 = min(sim.MAX_DMG_REDUCTION, fb_spec["armor"] * sim.ARMOR_BASE_DR + lv * sim.DEF_ARMOR_STEP)
    ttk5 = fire_hp * hp_mult / (sim.MONSTERS["zergling"]["dps"] * (1 + sim.ALLY_DMG_GROWTH) * sim.ENEMY_ALLY_DMG_MUL * (1 - mit5) * sim.MAX_ATTACKERS)
    assert ttk5 > ttk_z * 1.5, (ttk_z, ttk5)
    print("  upgrades/buildings OK — 8종 비용/최대/분류 격리 · 화염방사 공생충·저글링 2방/히드라 3방 · 저글링4기→화염방사병 %.1fs" % ttk_z)
def test_save_restore():
    """세이브 v13 — 2×2 슬롯 편성·새 8종 업그레이드 복원, 구 v12 세이브는 새 판(최고 기록 유지)."""
    assert sim.SAVE_VERSION == 13
    g = new_game()
    p = start(g)
    pick_all(g, p, (1, 1, 1, 0))
    p.minerals = 3000
    assert g.cmd(p, {"t": "up", "kind": "zerg_atk"}) is None
    assert g.cmd(p, {"t": "up", "kind": "protoss_def"}) is None
    p.minerals = 123
    p.kills = 77
    p.tickets = 3
    sv = p.save_state()
    assert sv["v"] == 13 and sv["picks"] == [1, 1, 1, 0] and sv["tickets"] == 3
    assert sv["zerg_atk"] == 1 and sv["protoss_def"] == 1 and sv["terran_bio_atk"] == 0
    assert all(k in sv for k in sim.UPG_KINDS)
    assert len(sv["units"]) == 20
    assert all(row[1] % 2 == 0 and row[2] % 2 == 0 and sim.is_slot_anchor(row[1], row[2]) for row in sv["units"])
    norm = sim.normalize_save(sv)
    assert norm and norm["picks"] == [1, 1, 1, 0] and norm["v"] == 13
    assert norm["zerg_atk"] == 1 and norm["protoss_def"] == 1
    snapped = sim.normalize_save(dict(sv, units=[["marine", 67, 5, 1.0], ["marine", 10, 10, 1.0]]))
    assert snapped["units"] == [["marine", 66, 4, 1.0]], snapped["units"]
    g2 = new_game()
    p2 = one_player(g2, "복원")
    g2.new_run(p2, 1, norm)
    assert p2.picks == [1, 1, 1, 0] and p2.picks_done() and len(p2.units) == 20
    assert p2.up_lv("zerg_atk") == 1 and p2.up_lv("protoss_def") == 1 and p2.minerals == 123 and p2.tickets == 3
    assert p2.supply_cap() == 20
    for u in p2.units.values():
        ax, ay = sim.unit_anchor(u)
        assert (u.x, u.y) == sim.slot_center(ax, ay) and sim.is_slot_anchor(ax, ay)
    assert g2.cmd(p2, {"t": "start"}) is None
    # stage 2(=Round 1 돌파 후) 세이브 복원 → 이번 판 돌파 수 1 → 최대 인구 22 자동 확장
    g3 = new_game()
    p3 = one_player(g3, "복원2")
    g3.new_run(p3, 1, sim.normalize_save(dict(sv, stage=2)))
    assert p3.stage == 1 and p3.ready and p3.supply_cap() == 22 and len(p3.units) == 20
    # 옛 v12 세이브 → 새 판(진행 초기화, 최고 기록 유지) · v13 8종 업그레이드 0
    old = {"v": 12, "stage": 5, "best": 4, "lives": 700, "minerals": 900, "weapon": 3, "units": [["marine", 79, 4, 1.0]]}
    norm_old = sim.normalize_save(old)
    assert norm_old["v"] == 13 and norm_old["stage"] == 1 and norm_old["best"] == 4
    assert norm_old["picks"] == [-1, -1, -1, -1] and norm_old["units"] == []
    assert all(norm_old[k] == 0 for k in sim.UPG_KINDS) and norm_old["minerals"] == 0
    bad = dict(sv, picks=[1, -1, 2, 3])
    assert sim.normalize_save(bad)["picks"] == [1, -1, -1, -1]
    # 업그레이드 값 최대 레벨 클램프
    hi = dict(sv, zerg_atk=99, terran_mech_def=99)
    nm = sim.normalize_save(hi)
    assert nm["zerg_atk"] == sim.MAX_ATK_LV == 15 and nm["terran_mech_def"] == sim.MAX_DEF_LV == 10
    print("  save v13 OK — 편성/8종 업글/유닛(2×2 슬롯) 복원 · 구 v12 은 새 판(최고 %d 유지)" % norm_old["best"])
def test_move_focus_speed_push_spectate():
    """기존 RTS 기능 유지: 이동(2×2 슬롯) · 스왑 · 일점사 · 배속 · 강제정리 · 관전 · 온라인/TOP10 · 채팅."""
    g = new_game()
    a = start(g)
    pick_all(g, a)
    # 섹터 안 빈 2×2 슬롯으로 이동
    free = [(x, y) for (x, y) in sim.SECTOR_SLOTS[1] if not a.unit_at(x, y)]
    uids = list(a.units)
    uid = uids[0]
    u = a.units[uid]
    tx, ty = free[0]
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": tx, "y": ty}) is None
    assert sim.unit_anchor(u) == (tx, ty) and (u.x, u.y) == sim.slot_center(tx, ty)
    # 홀수 타일 좌표를 보내도 그 타일이 속한 슬롯으로 스냅된다
    free2 = [(x, y) for (x, y) in sim.SECTOR_SLOTS[1] if not a.unit_at(x, y)][0]
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": free2[0] + 1, "y": free2[1] + 1}) is None
    assert sim.unit_anchor(u) == free2
    # 같은 섹터 다른 유닛 슬롯으로 단일 move → 두 유닛의 자리 맞바꾸기(스왑)
    uid2 = uids[1]
    u2 = a.units[uid2]
    assert sim.sector_of(*sim.unit_anchor(u2)) == 1
    a_old, b_old = sim.unit_anchor(u), sim.unit_anchor(u2)
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": b_old[0], "y": b_old[1]}) is None
    assert sim.unit_anchor(u) == b_old and sim.unit_anchor(u2) == a_old, (sim.unit_anchor(u), sim.unit_anchor(u2))
    # 같은 섹터 안 모든 슬롯을 같은 유닛은 중복 점유하지 않는다 (2×2 = 타일 4칸 단위)
    assert a.unit_at(b_old[0] + 1, b_old[1] + 1) is u and a.unit_at(a_old[0], a_old[1]) is u2
    # 일반 통로(섹션 0)로는 이동 불가
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": 10, "y": 5}) is not None
    # 일점사
    assert g.cmd(a, {"t": "start"}) is None
    run(g, 2)
    assert a.monsters
    mid = a.monsters[0].id
    assert g.cmd(a, {"t": "focus", "ids": [uid], "mid": mid}) is None
    assert a.units[uid].focus == mid
    assert g.cmd(a, {"t": "focus", "ids": [uid], "mid": 0}) is None
    assert a.units[uid].focus == 0
    # 강제정리 쿨다운
    assert g.cmd(a, {"t": "push"}) is None
    assert a.push_cd > 0
    assert g.cmd(a, {"t": "push"}) is not None
    # 배속 1x/2x/3x
    for v in (2, 3, 1):
        assert g.cmd(a, {"t": "speed", "v": v}) is None
        assert a.speed == v
    # 관전: 두 번째 플레이어 구역을 실시간 스냅샷(spec)으로
    b = one_player(g, "친구")
    g.new_run(b, 1)
    pick_all(g, b, (0, 1, 2, 0))
    assert g.cmd(a, {"t": "spectate", "id": b.id}) is None
    assert g.cmd(a, {"t": "speed", "v": 2}) is not None        # 관전 중 조작 잠금
    snap = g.snapshot(a)
    assert "spec" in snap and snap["spec"]["p"]["i"] == b.id and snap["watch"] == b.id
    assert "sets" not in snap["spec"] and snap["sets"]        # 내 스냅샷엔 정적 정의
    assert g.cmd(a, {"t": "spectate", "id": None}) is None and a.watch_id is None
    # 온라인 목록·TOP10
    onl = g.online_list(a.token)
    assert any(q["n"] == "친구" for q in onl) and any(q["me"] for q in onl)
    g.on_clear(b, 1)
    lb = g.leaderboard(10, a.token)
    assert lb and lb[0]["b"] == 1
    # 채팅 (관전 중에도 가능, 120자 제한, XSS 원문 보관)
    assert g.cmd(a, {"t": "chat", "m": "5.0 3구역 화이팅"}) is None
    assert g.cmd(a, {"t": "chat", "m": "   "}) is None
    longm = "가" * 200
    g.cmd(a, {"t": "chat", "m": longm})
    assert len(g.chat[-1]["m"]) == 120
    g.cmd(a, {"t": "chat", "m": "<img src=x onerror=alert(1)>"})
    assert g.chat[-1]["m"] == "<img src=x onerror=alert(1)>"
    s = g.snapshot(b)
    assert len(s["ch"]) >= 3
    print("  rts/spectate OK — 이동·일점사·강제정리·배속 · 관전 스냅샷 · TOP10/온라인 · 채팅")


def test_twentythree_rounds():
    """원작 A2.3 hell 23라운드 구성 — TRIG "N Wave" 유닛 순서·수량, UNIx 스탯 반영, 보스 없음(전 라운드 단일 웨이브)."""
    assert sim.WAVE_MAX == 23
    names = [sim._wave_def(n)[0][0] for n in range(1, 24)]
    assert names == ["broodling", "zergling", "hydralisk", "zealot", "dragoon", "goliath", "archon",
                     "siegetank", "ultralisk", "devouring_one", "hunter_killer", "fenix_zealot",
                     "fenix_dragoon", "darktemplar", "alan_goliath", "edmund_tank", "torrasque",
                     "kerrigan_ghost", "twilight_archon", "tassadar", "infested_kerrigan",
                     "infested_duran", "jim_vulture"], names
    cnt = {n: sum(c for _k, c in sim._wave_def(n)) for n in range(1, 24)}
    for n in range(1, 24):
        assert cnt[n] == (1120 if n == 11 else 480), (n, cnt[n])      # 40배치×12기, 11라운드만 12+44기
    total = sum(cnt.values())
    assert total == 23 * 480 + 640 == 11680, total
    for n in range(1, 24):
        assert not sim.stage_info(n)["boss"] and not sim._boss_def(n)
    assert sim.stage_info(23)["final"] and sim.stage_info(23)["label"] == "Final 23"
    assert sim.stage_info(1)["label"] == "Round 1"
    # UNIx 원문 스탯 표와 MONSTERS 가 같은 유닛 키를 공유
    # (초반 3종 공생충·저글링·히드라만 원작 화염방사 2·2·3방 TTK 비율에 맞춰 HP/방어도를 조정)
    EARLY_TUNED = {"broodling", "zergling", "hydralisk"}
    for k, (hp, sh, ar, wd, _w) in sim.A23_ORIG.items():
        assert k in sim.MIDX, k
        if k in EARLY_TUNED:
            continue
        assert abs(sim.MONSTERS[k]["hp"] - max(8, round((hp + sh) ** 0.55 * 0.50))) <= 1, (k, sim.MONSTERS[k]["hp"])
    assert sim.A23_ORIG["broodling"][0] == 1700 and sim.A23_ORIG["zergling"][0] == 2600 and sim.A23_ORIG["hydralisk"][0] == 3300
    # 원작 UNIx 순서대로 체력이 커진다(공생충 < 저글링 < 히드라 … < 짐 레이너)
    assert sim.MONSTERS["broodling"]["hp"] < sim.MONSTERS["zergling"]["hp"] < sim.MONSTERS["hydralisk"]["hp"]
    assert sim.MONSTERS["jim_vulture"]["hp"] > sim.MONSTERS["infested_duran"]["hp"] > sim.MONSTERS["torrasque"]["hp"]
    assert sim.MONSTERS["jim_vulture"]["armor"] == 10 and sim.MONSTERS["torrasque"]["armor"] == 7
    # 난이도 경사: 총 체력이 크고 Final 23 이 가장 무겁다
    assert sim.stage_hp(23) > sim.stage_hp(1) * 30
    assert sum(sim.stage_hp(n) for n in range(1, 24)) > 7_000_000  # 초반 3종 TTK 조정 후에도 23라운드 총 체력 7백만+
    # 스폰 상한(동시 150기)·30기 배치·0.10초 간격 · 통로 9레인 폭 전체(±4.2 = LANE_W*0.42)
    assert sim.SPAWN_CAP == 150 and sim.SPAWN_BURST == 30 and sim.SPAWN_BURST_INT == 0.10
    assert len(sim.LANE_SLOTS) == 9 and max(abs(l) for l in sim.LANE_SLOTS) == sim.LANE_W * 0.42
    assert sim.LANE_SLOTS[0] == 4.2 and sim.LANE_SLOTS[1] == -4.2 and 0.0 in sim.LANE_SLOTS
    # 다음 라운드 예고
    g = new_game()
    p = start(g)
    nxt = p.next_wave_info()
    assert nxt["n"] == 1 and nxt["key"] == "broodling" and nxt["cnt"] == 480 and nxt["label"] == "Round 1"
    assert nxt["total"] == 480
    print("  rounds OK — 원작 23라운드 · 총 %d기 · Final 23 짐 레이너 · UNIx 스탯 반영" % total)


def test_defeat_when_life_zero():
    """라이프 0 → 패배(over) · Final 23 돌파 → 승리(victory)."""
    g = new_game()
    p = start(g)
    pick_all(g, p)
    assert g.cmd(p, {"t": "start"}) is None
    run(g, 1)
    assert p.wave_active and not p.over
    # 생명 건물 HP 0 → 패배
    p.lives = 0.0
    g.tick(0.05)
    assert p.over and not p.alive and not p.victory
    # 승리 조건: 15라운드 돌파 시뮬레이션 (보스 제외 상태에서 클리어 처리)
    g2 = new_game()
    q = start(g2)
    pick_all(g2, q)
    q.stage = 23
    q.wave_active = True
    q.queue = []
    q.monsters = []
    q.ready = False
    g2.tick(0.05)
    assert q.over and q.victory and q.stage == 23
    print("  win/lose OK — 생명 0 패배 · Final 23 돌파 승리")


def test_layout_matches_js():
    """서버 ↔ 클라이언트(art/render/hud/main/index/css/save) 5.0 3구역 · 76×70 확장 전장 · 2×2 유닛 슬롯 · 카메라 스크롤/모바일 터치 동기 검증."""
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    js_lay = re.findall(r"'([^']*)'", m.group(1))
    assert js_lay == sim.LAYOUT, ("art.js MAP_LAYOUT != sim.LAYOUT", len(js_lay), len(sim.LAYOUT))
    sec_m = re.search(r"const MAP_SECTOR_ROWS = \[(.*?)\];", art, re.S)
    assert sec_m, "art.js MAP_SECTOR_ROWS 없음"
    js_sec = re.findall(r"'([^']*)'", sec_m.group(1))
    assert js_sec == sim.SECTOR_ROWS, "art.js MAP_SECTOR_ROWS != sim.SECTOR_ROWS"
    assert "GX = 76, GY = 70" in art and "SPAWN = [0, 5], EXIT = [41, 35]" in art
    assert "GX = 80, GY = 56" not in art and "EXIT = [32, 27]" not in art
    assert "x: 71.0 * 32, y: 5.0 * 32" in art and "x: 5.0 * 32, y: 65.0 * 32" in art
    assert "x: 5.0 * 32, y: 35.0 * 32" in art and "x: 35.0 * 32, y: 35.0 * 32" in art
    # 5.0 3구역 정의 — art.js ZONES / WGX / 비콘·건물 좌표 (전장 오른쪽에 select·upgrade)
    assert "battle:  { x: 0,  y: 0,  w: 76, h: 70" in art
    assert "select:  { x: 80, y: 0,  w: 24, h: 24" in art
    assert "upgrade: { x: 80, y: 28, w: 12, h: 12" in art
    assert "WGX = 104, WGY = 70" in art
    assert "const PIX = 3.2;" in art
    assert "const SELECT_PADS = { 1: { x: 1, y: 1 }, 2: { x: 12, y: 1 }, 3: { x: 1, y: 12 }, 4: { x: 12, y: 12 } };" in art
    assert "const UPGRADE_BLDS = [[83, 31], [89, 31], [83, 37], [89, 37]];" in art
    for fn in ("function beaconPos", "function bldPos", "function buildWorldLayout", "function drawBeacon",
               "function drawBuildingArt", "function drawBuildingIcon", "function makeMini"):
        assert fn in art, fn
    assert "terrainMini = { battle: makeMini('battle'), upgrade: makeMini('upgrade'), select: makeMini('select') };" in art
    assert "drawBeacon, drawBuildingArt, drawBuildingIcon" in art
    # 🏛️ 업그레이드 건물 4동 — SCR 리마스터 고화질 스프라이트(512×512 RGBA PNG) + art.js 연동
    assert "const BLD_SPR_KEYS = ['bld_armory', 'bld_evo', 'bld_science', 'bld_pylon'];" in art
    for fn in ("function preloadBuildingSprites", "function hasBuildingSprite", "function bldSpritesReady", "function drawBuildingVector"):
        assert fn in art, fn
    assert "ctx.drawImage(BLD_SPR[BLD_SPR_KEYS[idx]]" in art and "preloadBuildingSprites();" in art
    for key in ("bld_armory", "bld_evo", "bld_science", "bld_pylon"):
        fpath = os.path.join(ROOT, "static/sprites/%s.png" % key)
        assert os.path.isfile(fpath), fpath
        with open(fpath, "rb") as fh:
            hdr = fh.read(33)
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n", key
        w, h = int.from_bytes(hdr[16:20], "big"), int.from_bytes(hdr[20:24], "big")
        assert w >= 256 and h >= 256 and w == h, (key, w, h)
        assert hdr[25] == 6, (key, "RGBA PNG 아님", hdr[25])
    hud_src = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    for b in sim.BUILDINGS_NET:
        assert "n: '%s', s: '%s'" % (b["n"], b["s"]) in hud_src, ("hud.js BLD_FALLBACK 건물명 불일치", b["n"])
    assert "1|2 / 3|4" in art and "💠 유닛 선택 구역" in art and "🏛️ 업그레이드 건물" in art

    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    assert "const MINI_PANELS = {" in rend and "battle:" in rend and "select:" in rend and "upgrade:" in rend
    for fn in ("function focusZone", "function focusSector", "function centerOnWorld", "function panTiles",
               "function viewRect", "function clampTo", "function battleDefaultZoom", "function minimapBattleTile",
               "function moveHintInfo", "function drawMoveHints", "function drawDragDrop",
               "function drawSelectZone", "function drawUpgradeZone", "function drawMinimap",
               "function zoneAtWorld", "function beaconAt", "function buildingAt", "function minimapPanelAt"):
        assert fn in rend, fn
    # 카메라 스크롤 — 전투 구역 기본 줌(데스크톱 34~40타일 폭 / 모바일 가로 26~32타일 폭) · select/upgrade 는 fitView
    assert "const span = isMobileLand() ? 29 : 37;" in rend, "전투 구역 기본 줌 타일 폭"
    assert "function autoZoom()" in rend and "0.985" in rend
    assert "focusSector, centerOnWorld" in rend and "panTiles" in rend and "viewRect" in rend
    # 확대/축소 미세 감도(×1.025 / ×0.975 · 핀치 0.25배) · 화면 흔들림(shake) 완전 제거 · 2×2 슬롯 하이라이트
    assert "delta > 0 ? 1.025 : 0.975" in rend and "delta > 0 ? 1.06 : 0.94" not in rend
    assert "1 + (step - 1) * amt" in rend and "모바일 핀치 = 0.25배" in rend
    assert "shake = Math.max" not in rend and "shake * 10" not in rend
    assert "addShake(v) { /* 화면 흔들림 제거" in rend and "shake: () => 0" in rend
    assert "function slotOfUnit(u)" in rend and "y += 2" in rend and "x += 2" in rend and "S = 64" in rend
    assert "gx -= gx & 1; gy -= gy & 1;" in rend
    assert "const bw = 40, by = uy - Math.max(36, aboxDrawn * 0.62);" in rend
    assert "4.40 : 3.00" in rend and "4.20 : 3.20" in rend
    # 미니맵 뷰포트 사각형 프레임 + 확장 전장 좌표(MAP.GX * 32) 사용
    assert "zoneNow === 'battle'" in rend and "viewRect()" in rend and "rgba(235,252,255,0.96)" in rend
    assert "MAP.GX * 32" in rend and "MAP.GY * 32" in rend and "38 * 32" not in rend and "24 * 32" not in rend
    assert "const UPG_LABEL_KO = {" in rend
    for k in sim.UPG_KINDS:
        assert (k + ":") in rend.split("const UPG_LABEL_KO")[1].split("};")[0], k
    assert "focusZone, focusSector, centerOnWorld" in rend and "beaconAt, buildingAt, minimapPanelAt" in rend
    assert "drawSelectZone, drawUpgradeZone" in rend
    assert "state.zone" in rend and "state.hoverSel" in rend and "state.hoverBld" in rend and "state.bld" in rend
    assert "state.dragUnit" in rend and "state.dragUnit" in rend and "moveHintInfo" in rend
    assert "1|2 · 3|4" in rend
    assert "MAP.WZW" in rend and "ctx.drawImage(terrain, tx0, ty0" in rend
    # 모바일 선택 유닛 이동 칸 하이라이트 (빈 칸 = 초록 / 같은 섹터 다른 유닛 = 주황 ⇄ 스왑)
    assert "kind: 'empty'" in rend and "kind: 'swap'" in rend and "⇄" in rend
    assert "drawImage(terrain, 0, 0, MAP.WZW, MAP.WZH)" not in rend

    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    assert "const UPG_INFO = {" in hud
    ui_block = hud.split("const UPG_INFO = {")[1].split("};")[0]
    for kind in sim.UPG_KINDS:
        mm = re.search(r"%s:\s*\{ name: '([^']+)',\s*max: (\d+), base: (\d+), step: (\d+)" % kind, ui_block)
        assert mm, ("hud.js UPG_INFO 없음", kind)
        base, step = sim.Session.UPG_COST[kind]
        assert int(mm.group(2)) == sim.Session.UPG_MAX[kind], (kind, mm.group(2))
        assert (int(mm.group(3)), int(mm.group(4))) == (base, step), (kind, mm.groups())
        assert mm.group(1) == sim.UPG_NAME[kind], (kind, mm.group(1))
    assert "저그 공격력" in hud and "프로토스 공격력" in hud and "테란 보병 공격력" in hud and "테란 기계 공격력" in hud
    assert "+80% / Lv" in hud and "-8% / Lv" in hud and "+12% / Lv" in hud
    # 건물별 업그레이드 매핑도 서버 BUILDINGS_NET 과 동일
    for b in sim.BUILDINGS_NET:
        assert "ups: ['%s', '%s']" % (b["ups"][0], b["ups"][1]) in hud, b["n"]
        for k in b["ups"]:
            assert ("%s:" % k) in hud, k
    assert "const CLASS_NAME_KO = { zerg: '저그', protoss: '프로토스', terran_bio: '테란 보병', terran_mech: '테란 기계' };" in hud
    assert "const ZONE_LABEL = { battle: '⚔️ 방어 전장', select: '💠 유닛 선택', upgrade: '🏛️ 업그레이드' };" in hud
    for fn in ("function cardModel", "function onZoneChanged", "function rebuildCardIfNeeded", "function buildCommandCard", "function updateCmds", "function drawIcons"):
        assert fn in hud, fn
    assert "c.k === 'pick'" in hud and "c.k === 'bld'" in hud and "c.k === 'up'" in hud and "c.k === 'bldback'" in hud
    # 🎲 정비 시간 추가 뽑기 · 대상 섹터 선택 카드
    assert "const GACHA_COST = 120;" in hud and sim.GACHA_COST == 120
    assert "c.k === 'gacha'" in hud and "c.k === 'gsec'" in hud and "🎲 추가 뽑기" in hud
    assert "인구 부족" in hud and "라운드 돌파 시 최대 인구 +2 자동 확장" in hud and "인구수 확장 업그레이드" not in hud
    assert "gacha" in hud and "GACHA_COST," in hud
    assert "fm1" in hud and "formBar" in hud and "hudForm" in hud and "zoneNow" in hud
    assert "renderSpeed" in hud and "spd1" in hud and "watchable" in hud and "data-wid" in hud
    assert "initChat" in hud and "renderChat" in hud and "tx.textContent" in hud        # 실시간 채팅 유지
    assert "renderRank" in hud and "renderOnline" in hud and "spRound" in hud and "Final 23" in hud and "선택권" in hud
    assert "refreshBgmBtn" in hud

    mainjs = open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read()
    for fn in ("function setZone", "function setBld", "function doPick", "function updateZoneHover", "function setGachaSec",
               "function startUnitDrag", "function evalDragUnit", "function finishUnitDrag", "function tick"):
        assert fn in mainjs, fn
    # PC 카메라 — 방향키/WASD 팬 · Space+드래그 · 휠클릭(중간버튼) 드래그 · 미니맵 클릭/드래그 · 구역 칩 점프
    assert "const KEY_DIR = { w: 'up', arrowup: 'up', s: 'down', arrowdown: 'down', a: 'left', arrowleft: 'left', d: 'right', arrowright: 'right' };" in mainjs
    assert "spaceDown" in mainjs and "'spacepan'" in mainjs and "'mpan'" in mainjs
    assert "Renderer.panTiles" in mainjs and "Renderer.focusSector(sec, true)" in mainjs
    assert "Renderer.minimapBattleTile" in mainjs and "gotoMiniBattle" in mainjs and "pointermove" in mainjs
    # 모바일 터치 — 빈 바닥 10px 이상 드래그 = 카메라 팬 / 선택 유닛 드래그 = 드래그 앤 드롭(카메라 팬보다 우선) / 적·유닛 탭 판정 반경 확대
    assert "'unitdrag'" in mainjs and "'pantouch'" in mainjs and "'pinch'" in mainjs
    assert "mode === 'unitdrag'" in mainjs and "moved > 10" in mainjs and "moved > 6" in mainjs
    assert "nearestSelectedUnit(w.x, w.y, 2.4)" in mainjs
    assert "nearestUnitTile(w.x, w.y, touch ? 2.4 : 1.5)" in mainjs and "pickMonster(w.x, w.y, touch ? 1.25 : 0.75)" in mainjs
    assert "pickTile(w.x, w.y, touch ? 1.35 : 1.0)" in mainjs
    assert "function unitSlot(u)" in mainjs and "function slotAnchor(gx, gy)" in mainjs
    # 마우스 휠 확대/축소 방향 반전(위로=축소 · 아래로=확대) · 핀치(두 손가락)는 자연 방향 유지
    assert "Renderer.zoomAt(cp.x, cp.y, e.deltaY)" in mainjs and "-e.deltaY" not in mainjs
    assert "Renderer.zoomAt(mp.x, mp.y, d > pinchDist ? 1 : -1, 0.25)" in mainjs
    assert "×1.025" in mainjs and "×0.975" in mainjs and "×1.06" not in mainjs
    # 자리 바꾸기(스왑)는 단일 move 명령으로 — 서버가 두 유닛을 맞바꿈
    assert "Net.send({ t: 'move', ids: [d.swapId], x: d.sx, y: d.sy })" not in mainjs
    assert "moveUnitsTo([ids[0]], gx, gy)" in mainjs and "moveUnitsTo(d.ids, d.gx, d.gy)" in mainjs
    assert "slotAnchor(Math.floor(w.x / 32), Math.floor(w.y / 32))" in mainjs
    assert "Input.tick(dt)" in mainjs
    assert "isTyping(e)" in mainjs and "G.zone === 'battle'" in mainjs
    assert "onSectorChip:" in mainjs and "focusSector" in mainjs
    assert "{ t: 'gacha', kind: c.kind || 'unit', sector: G.gachaSec }" in mainjs
    assert "case 'gacha'" in mainjs and "gachaSec: 1" in mainjs
    assert "라운드를 돌파하면 최대 인구수가 +2 늘어납니다" in mainjs and "인구수 확장 업그레이드" not in mainjs
    assert "판매로 자리를 확보하세요" in mainjs
    # 업그레이드 단축키 Z/X — 건물의 첫 번째(공격력)/두 번째(방어력) 업그레이드
    assert "const kind = b && b.ups ? b.ups[k === 'z' ? 0 : 1] : null;" in mainjs
    assert "c.k === 'up'" in mainjs and "kind: c.kind" in mainjs
    assert "전투 중에는 추가 뽑기를 할 수 없습니다" in mainjs
    assert "{ t: 'pick', sec, set }" in mainjs and "case 'pick'" in mainjs and "case 'revive'" in mainjs
    assert "snap.sets" in mainjs and "snap.blds" in mainjs and "G.sets" in mainjs and "G.blds" in mainjs
    assert "pk: np.pk" in mainjs and "pkx: np.pkx" in mainjs
    assert "up: Object.fromEntries(Object.keys(HUD.UPG_INFO).map(k => [k, np[k] || 0]))" in mainjs
    assert "np.vit" not in mainjs and "np.spx" not in mainjs and "np.wp" not in mainjs
    assert "onZone:" in mainjs and "onPick:" in mainjs and "onBld:" in mainjs
    assert "Renderer.beaconAt" in mainjs and "Renderer.buildingAt" in mainjs and "Renderer.zoneAtWorld" in mainjs
    assert "minimapPanelAt" in mainjs and "focusZone" in mainjs
    assert "case 'afall'" in mainjs and "case 'push'" in mainjs and "t: 'speed'" in mainjs and "t: 'focus'" in mainjs
    assert "boxSelect" in mainjs and "rightClick" in mainjs and "watchPlayer" in mainjs and "t: 'spectate'" in mainjs
    assert "selectAllToggle" in mainjs and "onSelectAll" in mainjs and "onChat:" in mainjs
    assert "case 'clear'" in mainjs and "case 'wave'" in mainjs and "case 'leak'" in mainjs

    html = open(os.path.join(ROOT, "static/index.html"), encoding="utf-8").read()
    for id_ in ('id="resBar"', 'id="onlineBar"', 'id="statusPanel"', 'id="speedBar"', 'id="spd2"', 'id="spd3"',
                'id="stageNum"', 'id="nextWave"', 'id="btnStart"', 'id="minimap"', 'id="miniWrap"',
                'id="specBar"', 'id="specBack"', 'id="btnSelectAll"', 'id="topSup"', 'id="topLife"',
                'id="hudRem"', 'id="spRound"', 'id="specText"', 'id="formBar"', 'id="fm1"', 'id="fm2"',
                'id="fm3"', 'id="fm4"', 'id="cmdTabs"', 'id="cmdCard"', 'id="zoneBadge"', 'id="zoneNow"',
                'id="chatPanel"', 'id="chatInput"', 'id="chatSend"', 'id="btnChat"', 'id="btnBgm"',
                'id="rankPanel"', 'id="rankList"', 'id="spTopList"', 'id="spOnlineList"',
                'id="hudZA"', 'id="hudZD"', 'id="hudPA"', 'id="hudPD"', 'id="hudBA"', 'id="hudBD"', 'id="hudMA"', 'id="hudMD"',
                'id="hudUpg"'):
        assert id_ in html, "index.html %s 없음" % id_
    for z, lab in (("battle", "⚔️ 방어 전장"), ("select", "💠 유닛 선택"), ("upgrade", "🏛️ 업그레이드")):
        assert 'data-zone="%s"' % z in html and lab in html, (z, lab)
    assert '<canvas id="minimap" width="380" height="250"></canvas>' in html
    assert html.index('id="formBar"') < html.index('id="cmdTabs"') < html.index('id="cmdCard"')
    assert "1|2 / 3|4 비콘 패드" in html and "1구역 → 2구역 → 3구역 → 4구역" in html
    assert "5.0" in html and "Round 1 ~ Final 23" in html
    assert "추가 뽑기" in html and "선택권 1장" in html and "최대 인구 +2 자동 확장" in html and "20→45" in html and "11,680기+" in html and "A2.3 hell" in html
    assert "인구수 확장 업그레이드" not in html and "hudSpc" not in html and "hudVit" not in html and "hudWp" not in html
    # 4종족/분류 × 공/방 업그레이드 안내 (건물 4동 · 유닛 예시 · scenario.chk TTK 비율)
    for txt in ("4종족/분류", "에볼루션 챔버", "프로토스 코어·파일런", "사이언스 퍼실리티", "테란 아머리",
                "저그 공격력", "프로토스 공격력", "테란 보병 공격력", "테란 기계 공격력",
                "scenario.chk", "2방", "3방", "4~5초"):
        assert txt in html, ("index.html 안내 문구 없음", txt)
    assert "특수 업글" not in html and "보급 버프" not in html and "화력" not in html
    assert "실시간 채팅" in html and "실시간 관전" in html and "TOP 10" in html and "접속자" in html
    # 확장 전장 · 카메라 스크롤 · 모바일 드래그 앤 드롭 도움말
    assert "76×70 대확장" in html and "방향키/WASD" in html and "미니맵 클릭/드래그" in html
    assert "10칸 폭 통로" in html and "10×10 섹터" in html and "2×2 타일 4칸" in html
    assert "최대 동시 150기" in html and "위로 스크롤=축소" in html and "2.5% 속도" in html and "0.25배" in html and "50% 속도" not in html
    assert "유닛 드래그 앤 드롭" in html and "10px 이상" in html and "초록빛" in html

    css = open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read()
    assert "#formBar" in css and ".fchip" in css and ".fchip.done" in css and ".fchip.on" in css and ".fchip.gpick" in css
    assert "#cmdCard.n4" in css and "aspect-ratio:380/250" in css and "pointer-events:auto" in css
    assert "#speedBar" in css and "#miniWrap" in css and "#btnSelectAll" in css and "#specBar" in css

    save = open(os.path.join(ROOT, "static/js/save.js"), encoding="utf-8").read()
    assert "sd_solo_v13" in save and "v: 13" in save and "picks:" in save and "tickets: me.tk" in save
    for k in sim.UPG_KINDS:
        assert ("%s: u.%s || 0" % (k, k)) in save, k
    assert "weapon:" not in save and "special:" not in save and "supply:" not in save and "luck:" not in save
    assert "Math.round(u.x) - 1, Math.round(u.y) - 1" in save
    net = open(os.path.join(ROOT, "static/js/net.js"), encoding="utf-8").read()
    assert "function sendChat" in net
    audio = open(os.path.join(ROOT, "static/js/audio.js"), encoding="utf-8").read()
    assert "BGM_VOL" in audio and "toggleBgm" in audio
    # 🎲 정비 시간 추가 뽑기 — 유닛 선택 구역(편성 완료 후) 대상 섹터 표시 · 미니맵 유지
    assert "gachaSec" in rend and "추가 뽑기 대상" in rend
    print("  js sync OK — 76×70 확장 맵 · 2×2 유닛 슬롯 · 3구역 · 4분류×공/방 8업글(render/hud/main/index/css) · 휠 ×1.025/×0.975·핀치 0.25배 · 세이브 v13")


def _balance_job(args):
    """밸런스 봇 병렬 실행용 워커 (테스트 시간 단축 — 프로세스 4개)."""
    import balance
    fm, strategy = args
    p = balance.run_seed(0, fm, strategy=strategy)
    return {"fm": fm, "strategy": strategy, "form": list(balance.FORMATIONS[fm]), "cleared": p.cleared,
            "lives": p.lives, "victory": p.victory, "picks": list(p.picks), "units": len(p.units),
            "cap": p.supply_cap(), "up": {k: p.up_lv(k) for k in sim.UPG_KINDS}}


def test_balance_formations():
    """밸런스 봇: ① 방치(20기·업글/추가뽑기/길막 없음) → 중반 이전 패배, ② 길막 배치+업글+선택권 추가 뽑기 → Final 23 클리어.
    확장 맵(80×56)에서도 성립하도록 교전 구역 밖 이동속도 배율(SPEED_SCALE)과 업글 성장치를 조율했다."""
    import multiprocessing as mp
    jobs = [("A_질럿기계화스톰", "lazy"), ("C_벌쳐다크리버영웅", "lazy"), ("D_히드라뮤탈러커함대", "lazy"),
            ("A_질럿기계화스톰", "smart"), ("C_벌쳐다크리버영웅", "smart")]
    with mp.Pool(processes=min(4, len(jobs))) as pool:
        out = pool.map(_balance_job, jobs)
    R = {(r["fm"], r["strategy"]): r for r in out}
    # ① lazy — 20기 방치. 대표 편성 A 는 Round 8 이전(중반 이전)에 무너진다
    pa = R[("A_질럿기계화스톰", "lazy")]
    assert not pa["victory"] and pa["cleared"] <= 7, ("lazy A", pa["cleared"], pa["lives"])
    for fm in ("C_벌쳐다크리버영웅", "D_히드라뮤탈러커함대"):
        pl = R[(fm, "lazy")]
        assert not pl["victory"] and pl["cleared"] < (sim.WAVE_MAX + 1) // 2, (fm, pl["cleared"], pl["lives"])
    # ② smart — 길막 배치 + 분류별 공/방 업그레이드 + 정비 시간 추가 뽑기(인구 자동 확장) → Final 23 클리어
    for fm in ("A_질럿기계화스톰", "C_벌쳐다크리버영웅"):
        p = R[(fm, "smart")]
        assert p["victory"] and p["cleared"] == sim.WAVE_MAX == 23, (fm, p["cleared"], p["lives"])
        assert p["picks"] == p["form"]
        assert p["units"] > 20, p["units"]              # 정비 시간 추가 뽑기로 20기 초과
        assert p["cap"] == sim.SUPPLY_MAX == 45 and p["units"] == 45
        assert sum(p["up"][k] for k in sim.UPG_ATK_KINDS) >= 20, p["up"]
        assert sum(p["up"][k] for k in sim.UPG_DEF_KINDS) >= 10, p["up"]
    print("  balance OK — lazy 방치 A Round %d 패배 · smart 길막+분류별 공/방 업글+선택권 추가뽑기 2편성 Final 23 클리어(45기)" % (pa["cleared"] + 1))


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
