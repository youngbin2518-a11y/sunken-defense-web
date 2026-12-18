"""개인 물량막기 5.0 서버 시뮬레이션 자동 테스트 — 3구역(방어 전장 · 유닛 선택 비콘 · 업그레이드 건물) 개편판.

실행: python3 tests/test_sim.py

  5.0 규칙
  · ⚔️ 방어 전투 구역: 38×24 회색 애쉬월드 — 5칸 폭 사각 소용돌이 통로 + 4개 코너 5×5 섹터(1~4구역) + 생명 건물(코어, HP 1000)
  · 💠 유닛 선택 구역: 1구역→2구역→3구역→4구역 순서로 각 구역의 유닛 세트(비콘) 1개씩 총 4회 편성 (각 세트=5기 → 총 20기)
  · 🏛️ 업그레이드 건물 구역: 테란 아머리(공격력·화력) · 에볼루션 챔버(방어력·체력) ·
       사이언스 퍼실리티(공속·특수) · 프로토스 코어·파일런(인구수 확장·보급 버프) — 전투 보상 자원만 사용
  · 무한 소환(뽑기·상점) 제거 · 패시브 수입 없음 · 전사한 병력은 라운드 돌파 시 복귀 · Round 1~Final 15 · 세이브 v9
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


def pick_all(g, p, form=(1, 1, 1, 0)):
    """표준 편성: 1→2→3→4구역 순서로 세트 선택 (질럿 선봉대·기계화 소대·시즈 포격대·스톰 성소)."""
    for sec in (1, 2, 3, 4):
        err = g.cmd(p, {"t": "pick", "sec": sec, "set": int(form[sec - 1])})
        assert err is None, err


def finish_round(g, p, secs=90):
    for _ in range(int(secs / 0.05)):
        g.tick(0.05)
        if p.over or (p.ready and not p.wave_active):
            break


# ---------------------------------------------------------------------------
def test_map():
    assert (sim.GX, sim.GY) == (38, 24), (sim.GX, sim.GY)
    assert sim.LANE_W == 5
    assert sim.SPAWN == (0, 0) and sim.EXIT == (20, 11)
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
    assert sec_area == {1: 25, 2: 25, 3: 25, 4: 25}, sec_area
    assert all(sim.SECTOR[y][x] == 1 for y in range(0, 5) for x in range(33, 38))
    assert all(sim.SECTOR[y][x] == 2 for y in range(18, 23) for x in range(0, 5))
    assert all(sim.SECTOR[y][x] == 3 for y in range(9, 14) for x in range(0, 5))
    assert all(sim.SECTOR[y][x] == 4 for y in range(9, 14) for x in range(14, 19))
    floor_n = sum(1 for row in sim.LAYOUT for ch in row if ch != '#')
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert floor_n == 575 and cnt == 100, (floor_n, cnt)
    assert {k: len(v) for k, v in sim.SECTOR_TILES.items()} == {1: 25, 2: 25, 3: 25, 4: 25}
    # 진행거리 순서 1→2→3→4
    rng = {k: (min(sim.TILE_S[t] for t in v), max(sim.TILE_S[t] for t in v)) for k, v in sim.SECTOR_TILES.items()}
    assert rng[1][1] < rng[2][0] and rng[2][1] < rng[3][0] and rng[3][1] < rng[4][0], rng
    # 섹터 한도: max(5, ceil(최대 인구수/4)) — 20→5 … 40→10
    assert [sim.sector_cap_for(v) for v in (17, 20, 24, 28, 32, 36, 40)] == [5, 5, 6, 7, 8, 9, 10]
    print("  map OK — 38×24 5칸 소용돌이 · 코너 4섹터(25칸×4=%d) · 입구(0,0)→코어(20,11)" % cnt)


def test_sets_and_buildings():
    """💠 1~4구역 유닛 세트(비콘) · 🏛️ 업그레이드 건물 4동 정의."""
    assert len(sim.SELECT_SETS) == 4
    for sec, opts in enumerate(sim.SELECT_SETS, 1):
        assert len(opts) == 4, (sec, len(opts))
        ids = set()
        for s in opts:
            assert s["name"] and s["desc"] and s["tag"]
            assert s["id"] not in ids
            ids.add(s["id"])
            total = 0
            for key, c in s["units"]:
                assert key in sim.SIDX, (sec, s["id"], key)
                assert c >= 1
                total += c
            assert total == sim.SET_UNITS_PER_SET == 5, (sec, s["id"], total)
    # 네트워크용 요약(SELECT_SETS_NET): 4×4 세트, 유닛은 [SIDX, 수]
    net = sim.SELECT_SETS_NET
    assert len(net) == 4 and all(len(x) == 4 for x in net)
    for sec in range(4):
        for j, s in enumerate(net[sec]):
            assert s["i"] == j and s["n"] == sim.SELECT_SETS[sec][j]["name"]
            assert sum(c for _si, c in s["u"]) == 5
            for si, c in s["u"]:
                assert 0 <= si < len(sim.SHOP) and c >= 1

    # 업그레이드 건물 4동 × 2종 = 8종 (중복 없이 UPG_KINDS 전체 커버)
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
    # 건물별 매핑: 아머리=공격/화력, 에볼루션 챔버=방어/체력, 사이언스 퍼실리티=공속/특수, 코어·파일런=인구/보급
    assert sim.BUILDINGS[0]["ups"] == ["weapon", "crit"]
    assert sim.BUILDINGS[1]["ups"] == ["armor", "vital"]
    assert sim.BUILDINGS[2]["ups"] == ["adrenal", "special"]
    assert sim.BUILDINGS[3]["ups"] == ["supply", "buff"]
    assert len(sim.BUILDINGS_NET) == 4 and sim.BUILDINGS_NET[2]["s"] == "사이언스 퍼실리티"
    assert [b["n"] for b in sim.BUILDINGS_NET] == ["테란 아머리", "에볼루션 챔버", "사이언스 퍼실리티", "프로토스 코어·파일런"]
    print("  sets/buildings OK — 4구역 × 4세트(각 5기) · 건물 4동 × 2종 = 8업글")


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
    """5.0: 무한 미네랄 뽑기·상점 소환 제거 — 자원은 전투 보상으로만."""
    g = new_game()
    p = start(g)
    pick_all(g, p)
    # 상점 소환·뽑기·판매·중복정리 모두 거부
    for k in ("zergling", "marine", "battlecruiser"):
        err = g.cmd(p, {"t": "summon", "k": k, "x": 35, "y": 2})
        assert err and "5.0" in err, err
    for kind in ("unit", "adv", "hero"):
        err = g.cmd(p, {"t": "gacha", "kind": kind, "sector": 1})
        assert err and "5.0" in err, err
    assert g.cmd(p, {"t": "sell", "id": -1}) is not None
    assert g.cmd(p, {"t": "dedupe"}) is not None
    assert len(p.units) == 20
    # 패시브 수입 없음 — 정비 대기 10초를 보내도 자원 0
    p.minerals = 0
    run(g, 10)
    assert p.minerals == 0, p.minerals
    # 라운드 시작 → 킬·돌파 보상으로만 자원이 늘어난다
    assert g.cmd(p, {"t": "start"}) is None
    finish_round(g, p)
    assert not p.over and p.cleared == 1
    assert p.kills == 60 and p.minerals > 0
    m_after = p.minerals
    assert m_after >= 140 + 90 * 1, m_after      # 돌파 보너스 이상
    # 정비 중에도 자원이 저절로 늘지 않는다
    run(g, 5)
    assert abs(p.minerals - m_after) < 1e-6, (p.minerals, m_after)
    # 일꾼 수입·보상 없음
    assert p.civ == 0
    print("  no-summon OK — 소환/뽑기/판매 거부 · 패시브 수입 0 · 킬·돌파 보상만 (R1 후 %d)" % int(m_after))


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
    assert p.kills > 60
    print("  battle/revive OK — R1·R2 돌파 · 전사 2기 복귀(20기 유지) · 킬 %d · 생명 %.0f" % (p.kills, p.lives))


def test_upgrades_buildings():
    """🏛️ 업그레이드 건물 8종 — 전투 보상 자원 소모 · 효과 · 최대 레벨 · 자원 부족."""
    g = new_game()
    p = start(g)
    pick_all(g, p)
    u0 = next(iter(p.units.values()))
    hp0 = u0.maxhp
    # 자원 0 → 거부
    for kind in sim.UPG_KINDS:
        err = g.cmd(p, {"t": "up", "kind": kind})
        assert err and "부족" in err, (kind, err)
    # 각 업글: 비용만큼 자원 소모, 레벨 +1,효과 반영
    before = dict(cd=p.cd_mult(), wp=p.weapon_mult(), crit=p.crit_chance(), sp=p.special_mult(),
                  regen=p.ally_regen(), life_mul=p.base_damage_mult(), cap=p.supply_cap(), hp=u0.maxhp)
    for kind in sim.UPG_KINDS:
        cost = p.up_cost(kind)
        p.minerals = cost + 7
        lv0 = p.up_lv(kind)
        err = g.cmd(p, {"t": "up", "kind": kind})
        assert err is None, (kind, err)
        assert p.up_lv(kind) == lv0 + 1
        assert abs(p.minerals - 7) < 1e-6, (kind, p.minerals, cost)
        assert g.cmd(p, {"t": "up", "kind": kind}) is not None  # 남은 7로는 부족
    assert p.weapon_mult() > before["wp"] and p.crit_chance() > before["crit"]
    assert p.cd_mult() < before["cd"] and p.special_mult() > before["sp"]
    assert p.ally_regen() > before["regen"] and p.base_damage_mult() < before["life_mul"]
    assert p.supply_cap() == before["cap"] + sim.SUPPLY_STEP
    assert u0.maxhp > before["hp"]                      # 체력·인구 업글로 전군 최대 체력 증가
    assert p.weapon == p.crit == p.armor_lv == p.vital == p.adrenal == p.special == p.supply == p.buff == 1
    # 최대 레벨 제한
    for kind in sim.UPG_KINDS:
        maxlv = p.UPG_MAX[kind]
        setattr(p, p.UPG_FIELD[kind], maxlv)
        p.minerals = 999999
        err = g.cmd(p, {"t": "up", "kind": kind})
        assert err and "최대" in err, (kind, err)
    assert g.cmd(p, {"t": "up", "kind": "unknown"}) is not None
    # 특수 업글: 적 방어력 관통 (같은 피해라도 특수가 높으면 더 들어간다)
    g2 = new_game()
    q = start(g2)
    q.special = 0
    m = sim.Monster(1, sim.MIDX["hero_archon"], 15, arm_bonus=18)
    m.shield = m.maxshield = 0
    hp_a = m.hp
    q.damage(None, m, 100.0)
    d0 = hp_a - m.hp
    q.special = 10
    m2 = sim.Monster(2, sim.MIDX["hero_archon"], 15, arm_bonus=18)
    m2.shield = m2.maxshield = 0
    hp_b = m2.hp
    q.damage(None, m2, 100.0)
    d1 = hp_b - m2.hp
    assert d1 > d0, (d0, d1)
    print("  upgrades/buildings OK — 8종 비용/레벨/효과/최대 · 특수 관통 dmg %.0f→%.0f" % (d0, d1))


def test_save_restore():
    """세이브 v9 — 편성·업글·유닛 저장/복원, 구 v8 세이브는 새 판(최고 기록 유지)."""
    assert sim.SAVE_VERSION == 9
    g = new_game()
    p = start(g)
    pick_all(g, p, (1, 1, 1, 0))
    p.minerals = 2000
    assert g.cmd(p, {"t": "up", "kind": "weapon"}) is None
    assert g.cmd(p, {"t": "up", "kind": "special"}) is None
    p.minerals = 123
    p.kills = 77
    sv = p.save_state()
    assert sv["v"] == 9 and sv["picks"] == [1, 1, 1, 0]
    assert sv["weapon"] == 1 and sv["special"] == 1
    assert len(sv["units"]) == 20
    norm = sim.normalize_save(sv)
    assert norm and norm["picks"] == [1, 1, 1, 0] and norm["v"] == 9
    # 다른 세션에 복원
    g2 = new_game()
    p2 = one_player(g2, "복원")
    g2.new_run(p2, 1, norm)
    assert p2.picks == [1, 1, 1, 0] and p2.picks_done() and len(p2.units) == 20
    assert p2.weapon == 1 and p2.special == 1 and p2.minerals == 123
    # 복원 후 편성 완료 상태 → 바로 라운드 시작 가능
    assert g2.cmd(p2, {"t": "start"}) is None
    # 옛 v8 세이브 → 새 판(진행 초기화, 최고 기록 유지)
    old = {"v": 8, "stage": 5, "best": 4, "lives": 700, "minerals": 900, "weapon": 3, "units": [["marine", 35, 2, 1.0]]}
    norm_old = sim.normalize_save(old)
    assert norm_old["v"] == 9 and norm_old["stage"] == 1 and norm_old["best"] == 4
    assert norm_old["picks"] == [-1, -1, -1, -1] and norm_old["units"] == []
    assert norm_old["weapon"] == 0 and norm_old["minerals"] == 0
    # 잘못된 편성 순서(구멍)는 뒤쪽 선택 폐기
    bad = dict(sv, picks=[1, -1, 2, 3])
    assert sim.normalize_save(bad)["picks"] == [1, -1, -1, -1]
    print("  save v9 OK — 편성/업글/유닛 복원 · 구 v8 은 새 판(최고 %d 유지)" % norm_old["best"])


def test_move_focus_speed_push_spectate():
    """기존 RTS 기능 유지: 이동(섹터) · 일점사 · 배속 · 강제정리 · 관전 · 온라인/TOP10 · 채팅."""
    g = new_game()
    a = start(g)
    pick_all(g, a)
    # 섹터 안 빈 타일로 이동
    free = [(x, y) for (x, y) in sim.SECTOR_TILES[1] if not a.unit_at(x, y)]
    uid = next(iter(a.units))
    u = a.units[uid]
    tx, ty = free[0]
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": tx, "y": ty}) is None
    assert int(u.x) == tx and int(u.y) == ty
    # 일반 통로(섹터 0)로는 이동 불가
    assert g.cmd(a, {"t": "move", "ids": [uid], "x": 10, "y": 2}) is not None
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


def test_fifteen_rounds():
    """15라운드 구성: Round 1~Final 15 · 5·10·15 보스 · Final 15 영웅 아콘."""
    assert sim.WAVE_MAX == 15
    assert 50 <= sum(c for _k, c in sim._wave_def(1)) <= 80
    total = sum(sum(c for _k, c in sim._wave_def(n)) for n in range(1, 16))
    assert total >= 700, total
    for n in (5, 10, 15):
        assert sim.stage_info(n)["boss"] and sim._boss_def(n)
    for n in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14):
        assert not sim.stage_info(n)["boss"]
    assert sim.stage_info(15)["final"] and sim._boss_def(15)[0][0] == "hero_archon"
    assert sim.stage_info(15)["label"] == "Final 15" and sim.stage_info(1)["label"] == "Round 1"
    assert sim.stage_hp(15) > sim.stage_hp(1) * 40
    # 다음 라운드 예고
    g = new_game()
    p = start(g)
    nxt = p.next_wave_info()
    assert nxt["n"] == 1 and nxt["key"] == "zergling" and nxt["cnt"] == 60 and nxt["label"] == "Round 1"
    print("  rounds OK — Round 1~Final 15 · 보스 5/10/15 · 총 %d기 · 다음 예고" % total)


def test_defeat_when_life_zero():
    """라이프 0 → 패배(over) · Final 15 돌파 → 승리(victory)."""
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
    q.stage = 15
    q.wave_active = True
    q.queue = []
    q.monsters = []
    q.ready = False
    g2.tick(0.05)
    assert q.over and q.victory and q.stage == 15
    print("  win/lose OK — 생명 0 패배 · Final 15 돌파 승리")


def test_layout_matches_js():
    """서버 ↔ 클라이언트(art/render/hud/main/index/css/save) 5.0 3구역 동기 검증."""
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    lay_src = m.group(1)
    for pat in ("'S' + '.'.repeat(37)", "'.'.repeat(38)", "'#'.repeat(33) + '.'.repeat(5)",
                "'.'.repeat(22) + '#'.repeat(11) + '.'.repeat(5)",
                "'.'.repeat(20) + 'E' + '.' + '#'.repeat(11) + '.'.repeat(5)",
                "'.'.repeat(5) + '#'.repeat(28) + '.'.repeat(5)", "'#'.repeat(38)"):
        assert pat in lay_src, ("art.js MAP_LAYOUT 행 불일치", pat)
    assert lay_src.count("'.'.repeat(38)") == 9 and lay_src.count("'#'.repeat(38)") == 1
    sec_m = re.search(r"const MAP_SECTOR_ROWS = \[(.*?)\];", art, re.S)
    assert sec_m and sec_m.group(1).count("'0'.repeat(38)") == 9
    assert sec_m.group(1).count("'0'.repeat(33) + '1'.repeat(5)") == 5
    assert "GX = 38, GY = 24" in art and "SPAWN = [0, 0], EXIT = [20, 11]" in art
    # 5.0 3구역 정의 — art.js ZONES / WGX / 비콘·건물 좌표
    assert "battle:  { x: 0,  y: 0, w: 38, h: 24" in art
    assert "upgrade: { x: 42, y: 4, w: 12, h: 12" in art
    assert "select:  { x: 57, y: 0, w: 24, h: 24" in art
    assert "WGX = 82" in art
    assert "const SELECT_PADS = { 1: { x: 1, y: 1 }, 2: { x: 12, y: 1 }, 3: { x: 1, y: 12 }, 4: { x: 12, y: 12 } };" in art
    assert "const UPGRADE_BLDS = [[45, 7], [51, 7], [45, 13], [51, 13]];" in art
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
    for fn in ("function focusZone", "function drawSelectZone", "function drawUpgradeZone", "function drawMinimap",
               "function zoneAtWorld", "function beaconAt", "function buildingAt", "function minimapPanelAt"):
        assert fn in rend, fn
    assert "const UPG_LABEL_KO = {" in rend
    for k in sim.UPG_KINDS:
        assert (k + ":") in rend.split("const UPG_LABEL_KO")[1].split("};")[0], k
    assert "focusZone, screenToWorld" in rend and "beaconAt, buildingAt, minimapPanelAt" in rend
    assert "drawSelectZone, drawUpgradeZone" in rend
    assert "state.zone" in rend and "state.hoverSel" in rend and "state.hoverBld" in rend and "state.bld" in rend
    assert "1|2 · 3|4" in rend
    assert "MAP.WZW" in rend and "drawImage(terrain, 0, 0, MAP.WZW, MAP.WZH)" in rend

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
    assert "const ZONE_LABEL = { battle: '⚔️ 방어 전장', select: '💠 유닛 선택', upgrade: '🏛️ 업그레이드' };" in hud
    for fn in ("function cardModel", "function onZoneChanged", "function rebuildCardIfNeeded", "function buildCommandCard", "function updateCmds", "function drawIcons"):
        assert fn in hud, fn
    assert "c.k === 'pick'" in hud and "c.k === 'bld'" in hud and "c.k === 'up'" in hud and "c.k === 'bldback'" in hud
    assert "fm1" in hud and "formBar" in hud and "hudForm" in hud and "zoneNow" in hud
    assert "renderSpeed" in hud and "spd1" in hud and "watchable" in hud and "data-wid" in hud
    assert "initChat" in hud and "renderChat" in hud and "tx.textContent" in hud        # 실시간 채팅 유지
    assert "renderRank" in hud and "renderOnline" in hud and "spRound" in hud and "Final 15" in hud
    assert "refreshBgmBtn" in hud

    mainjs = open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read()
    for fn in ("function setZone", "function setBld", "function doPick", "function updateZoneHover"):
        assert fn in mainjs, fn
    assert "{ t: 'pick', sec, set }" in mainjs and "case 'pick'" in mainjs and "case 'revive'" in mainjs
    assert "snap.sets" in mainjs and "snap.blds" in mainjs and "G.sets" in mainjs and "G.blds" in mainjs
    assert "pk: np.pk" in mainjs and "pkx: np.pkx" in mainjs and "vit: np.vit" in mainjs and "spx: np.spx" in mainjs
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
                'id="rankPanel"', 'id="rankList"', 'id="spTopList"', 'id="spOnlineList"', 'id="hudSpc"', 'id="hudVit"'):
        assert id_ in html, "index.html %s 없음" % id_
    for z, lab in (("battle", "⚔️ 방어 전장"), ("select", "💠 유닛 선택"), ("upgrade", "🏛️ 업그레이드")):
        assert 'data-zone="%s"' % z in html and lab in html, (z, lab)
    assert '<canvas id="minimap" width="380" height="250"></canvas>' in html
    assert html.index('id="formBar"') < html.index('id="cmdTabs"') < html.index('id="cmdCard"')
    assert "1|2 / 3|4 비콘 패드" in html and "1구역 → 2구역 → 3구역 → 4구역" in html
    assert "5.0" in html and "Round 1 ~ Final 15" in html
    assert "실시간 채팅" in html and "실시간 관전" in html and "TOP 10" in html and "접속자" in html

    css = open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read()
    assert "#formBar" in css and ".fchip" in css and ".fchip.done" in css and ".fchip.on" in css
    assert "#cmdCard.n4" in css and "aspect-ratio:380/250" in css and "pointer-events:auto" in css
    assert "#speedBar" in css and "#miniWrap" in css and "#btnSelectAll" in css and "#specBar" in css

    save = open(os.path.join(ROOT, "static/js/save.js"), encoding="utf-8").read()
    assert "sd_solo_v9" in save and "v: 9" in save and "picks:" in save and "special: me.spx" in save
    net = open(os.path.join(ROOT, "static/js/net.js"), encoding="utf-8").read()
    assert "function sendChat" in net
    audio = open(os.path.join(ROOT, "static/js/audio.js"), encoding="utf-8").read()
    assert "BGM_VOL" in audio and "toggleBgm" in audio
    print("  js sync OK — 3구역(art/render/hud/main/index/css) · 세트 4×4 · 건물 4동·8업글 · 세이브 v9 · 채팅/BGM/관전 유지")


def test_balance_formations():
    """밸런스 봇: 4회 비콘 편성 + 업그레이드만으로 Round 1 ~ Final 15 클리어 가능."""
    import balance
    for form in ("A_질럿기계화스톰", "C_벌쳐다크리버영웅"):
        p = balance.run_seed(0, form)
        assert p.victory and p.cleared == sim.WAVE_MAX == 15, (form, p.cleared, p.lives)
        assert p.picks == list(balance.FORMATIONS[form])
        assert len(p.units) == 20
    print("  Final 15 clear OK — 4회 편성+업글 봇 15라운드 승리 (A·C, seed 0)")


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
