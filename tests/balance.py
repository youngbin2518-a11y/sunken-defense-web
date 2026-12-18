"""개인 물량막기 난이도 확인용 봇 — 15라운드(Round 1 ~ Final 15) 완주 확인.

사람처럼 플레이한다:
  · 인구수 확장 업그레이드로 상한을 17 → 40 까지 넓혀 가며 부대를 키운다
  · 섹터 한도(섹터당 max(4, ceil(최대 인구수/4))기)를 지키며 4→3→2→1섹터 순으로 방어선을 만든다
    — 각 섹터 뒤쪽(코어 쪽)에 앞줄 근접·탱커, 뒤에 원거리·광역 딜러가 받아친다
  · 남는 미네랄은 업그레이드(공격력·방어력·공속·치명타·뽑기확률·인구수)와 뽑기로

실행: python3 tests/balance.py [seed...]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

TANKS = ["zealot", "zealot", "dragoon", "goliath", "zealot", "torrasque"]
DPSERS = ["marine", "firebat", "tank", "reaver", "hightemplar", "archon", "guardian", "kerrigan", "battlecruiser"]
# 후반·고비용 고성능 딜러 (인구수 40 상한이라 후반에는 질 좋은 유닛으로 교체)
LATE_DPS = ["archon", "tank", "reaver", "hightemplar", "guardian", "kerrigan", "battlecruiser"]
LATE_TANKS = ["torrasque", "goliath", "dragoon", "zealot"]
WEAK = ("marine", "firebat", "zergling")
AGING = ("marine", "firebat", "zergling", "hydralisk", "vulture", "ghost", "zealot", "dragoon", "goliath")
# 공중 웨이브용 — 공중을 때릴 수 있는 유닛 위주로 산다
AIR_DPS = ["marine", "goliath", "hydralisk", "dragoon", "archon", "mutalisk", "ghost", "battlecruiser"]

CL = sim.CL_LEN
# 섹터별 배치 가능 타일 — 진행거리(작은 s = 앞줄) 순.
SECTOR_TILE_S = {}
SECTOR_S_RANGE = {}
for _sec in (1, 2, 3, 4):
    _lst = [(sim.TILE_S[(gx, gy)], gx, gy) for (gx, gy) in sim.SECTOR_TILES[_sec]]
    _lst.sort()
    SECTOR_TILE_S[_sec] = _lst
    SECTOR_S_RANGE[_sec] = (_lst[0][0], _lst[-1][0])

TANK_WANT = [CL - 10, CL - 9, CL - 10, CL - 8, CL - 11, CL - 9]
DPS_WANT = [CL - 8, CL - 7, CL - 6, CL - 5, CL - 4, CL - 8, CL - 7, CL - 6, CL - 5, CL - 3]
SECS = (4, 3, 2, 1)               # 코어 앞(4섹터)부터 바깥으로
# 5칸 통로 길목을 막는 "2~3기 벽" 라인 — 각 섹터 진입 쪽에서 한 줄 안쪽.
#   앞의 2기(양끝)만으로 5칸 통로(레인 ±1.85) 전체를 커버하고, 3번째(가운데)·나머지로 벽이 두꺼워진다.
#   1섹터: x=34 열 · 2섹터: x=3 열 · 3섹터: y=12 행 · 4섹터: x=16 열
SECTOR_WALL = {
    1: [(34, 1), (34, 3), (34, 2), (34, 0), (34, 4)],
    2: [(3, 19), (3, 21), (3, 20), (3, 18), (3, 22)],
    3: [(1, 12), (3, 12), (2, 12), (0, 12), (4, 12)],
    4: [(16, 10), (16, 12), (16, 11), (16, 9), (16, 13)],
}
_buy_n = [0]


def _free(tiles, p):
    used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}
    return [t for t in tiles if (t[1], t[2]) not in used]


def _role_counts(p):
    """섹터별 (탱커 수, 딜러 수)."""
    tc = {1: 0, 2: 0, 3: 0, 4: 0}
    dc = {1: 0, 2: 0, 3: 0, 4: 0}
    for u in p.units.values():
        s = sim.sector_of(int(u.x), int(u.y))
        if s in tc:
            if u.key in TANKS:
                tc[s] += 1
            else:
                dc[s] += 1
    return tc, dc


def _occ(p):
    return {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}


def _wall_gap_sectors(p):
    """5칸 통로 벽의 양끝 2기(SECTOR_WALL[:2])가 비어 있는 섹터 — 1기라도 비면 그 섹터는 뚫린다."""
    used = _occ(p)
    return [s for s in SECS if any(t not in used for t in SECTOR_WALL[s][:2])]


def _sell_one(p, g, keys, sec=None):
    """약한 유닛 하나를 판다 (sec 이 주어지면 그 섹터에서만)."""
    cands = [u for u in sorted(p.units.values(), key=lambda q: (q.key not in WEAK, q.id))
             if u.key in keys and (sec is None or sim.sector_of(int(u.x), int(u.y)) == sec)]
    if not cands:
        return False
    return g.cmd(p, {"t": "sell", "id": -cands[0].id}) is None


def _sell_cheapest(p, g, sec):
    """그 섹터에서 벽 타일을 제외한 가장 싼 유닛 하나를 판다 (벽 자리를 만들 때)."""
    wall = set(SECTOR_WALL[sec])
    cands = [u for u in p.units.values()
             if sim.sector_of(int(u.x), int(u.y)) == sec
             and (int(round(u.x - 0.5)), int(round(u.y - 0.5))) not in wall]
    if not cands:
        return False
    u = min(cands, key=lambda q: (sim.SHOP[sim.SIDX[q.key]]["cost"], q.id))
    return g.cmd(p, {"t": "sell", "id": -u.id}) is None


def _buy(p, key, wants=None, sec_only=None):
    """섹터 한도(섹터당 max(4, ceil(최대 인구수/4))기)를 지키며 부대를 배치한다.

    섹터마다 '앞줄 탱커(~35%) + 뒷줄 딜러' 비율을 맞춰 — 탱커는 탱커가 부족한 섹터의
    앞쪽(진입부)에, 딜러는 딜러가 부족한 섹터의 뒤쪽(코너·다음 섹터 쪽)에 산다.
    sec_only: 그 섹터에만 (가득 차면 실패) — 최종 보스 대비 하이 템플러를 코어 앞(4섹터)에 모을 때.
    """
    spec = sim.SHOP[sim.SIDX[key]]
    if p.minerals < spec["cost"]:
        return False
    if len(p.units) >= p.supply_cap():
        return False
    cap = p.sector_cap()
    cnt = p.sector_counts()
    tank_cap = max(1, int(round(cap * 0.35)))
    tc, dc = _role_counts(p)
    is_tank = key in TANKS
    if sec_only:
        order = [sec_only]
    elif is_tank:
        # 벽이 빈 섹터를 최우선으로, 그 다음은 탱커 부족 섹터 (동률이면 코어 쪽 4→1)
        gaps = set(_wall_gap_sectors(p))
        order = sorted(SECS, key=lambda s: (0 if s in gaps else 1, (tank_cap - tc[s]), -s))
    else:
        # 딜러는 코어 쪽(4섹터)부터 채운다 — 가장 안쪽 방어선에 좋은 유닛이 모이도록
        order = sorted(SECS, key=lambda s: (-(cap - tc[s] - dc[s]) * 0 + s * -1))
    for sec in order:
        if cnt[sec] >= cap:
            continue
        tiles = _free(SECTOR_TILE_S[sec], p)
        if not tiles:
            continue
        if is_tank:
            # 탱커는 먼저 통로를 가로지르는 벽 타일(2~3기)을 채운다 — 5칸 통로는 1기로는 다 막지 못한다
            used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}
            for (wx, wy) in SECTOR_WALL[sec]:
                if (wx, wy) in used:
                    continue
                if p.summon(key, wx, wy) is None:
                    _buy_n[0] += 1
                    return True
                break
        lo, hi = SECTOR_S_RANGE[sec]
        span = max(1e-6, hi - lo)
        # 탱커는 벽 라인(2~3기)부터 채우고, 딜러는 벽 라인을 비워 두고 뒤에서 딜한다
        #  · 딜러는 탱커의 벽 타일(SECTOR_WALL)을 비워 둔다 — 뒤에서 딜하는 자리로 보낸다
        want = lo + span * (0.20 if is_tank else 0.72) + (0.004 * (_buy_n[0] % 9) * span)
        if not is_tank:
            wall = set(SECTOR_WALL[sec])
            nonwall = [t for t in tiles if (t[1], t[2]) not in wall]
            if nonwall:
                tiles = nonwall
        best = min(tiles, key=lambda t: abs(t[0] - want))
        if p.summon(key, best[1], best[2]) is None:
            _buy_n[0] += 1
            return True
    return False


def _try_upgrade(p):
    """살 수 있는 업그레이드 한 단계 (공격력 → 방어력 → 공속 → 치명타 → 뽑기 → 인구 순)."""
    for kind in ("weapon", "armor", "adrenal", "crit", "supply", "luck"):
        if p.up_lv(kind) < p.UPG_MAX[kind] and p.minerals >= p.up_cost(kind):
            if p.global_up(kind) is None:
                return True
    return False


def _next_is_air(p):
    """다음 웨이브가 공중 위주인지 (길막이 통하지 않으니 대공 유닛을 산다)."""
    nxt = max(1, p.stage + 1)
    kinds = [k for k, _c in sim._wave_def(nxt)]
    if not kinds:
        return False
    return sum(1 for k in kinds if sim.MONSTERS[k]["air"]) > len(kinds) * 0.5


def _spend(p, stage, g=None):
    """정비 시간: 부대 확충 → 상한에 차면 인구수 확장 → 남는 미네랄은 업그레이드/뽑기."""
    nxt = min(sim.WAVE_MAX, max(1, stage + 1)) if p.stage >= 1 else 1
    bdef = sim._boss_def(nxt)
    boss_arm = max([b[4] for b in bdef] or [0] + [sim.MONSTERS[k].get("boss_arm", 0) for k, _c in sim._wave_def(nxt)])
    hi_armor_boss = any(sim.MONSTERS[k].get("boss") and sim.MONSTERS[k].get("hero") for k, _c in sim._wave_def(nxt))
    tries = 0
    while tries < 600:
        tries += 1
        n = len(p.units)
        cap = p.supply_cap()
        acted = False
        # 1) 부대가 상한에 꽉 찼으면 인구수 확장 (확장 비용 + 유닛 1기 살 돈이 있을 때)
        if n >= cap and p.supply < p.UPG_MAX["supply"]:
            c = p.up_cost("supply")
            if p.minerals >= c + 120:
                if p.global_up("supply") is None:
                    acted = True
        if acted:
            continue
        n_tank = sum(1 for u in p.units.values() if u.key in TANKS)
        n_dps = sum(1 for u in p.units.values() if u.key in DPSERS)
        n_templar = sum(1 for u in p.units.values() if u.key == "hightemplar")
        if n < cap or hi_armor_boss:
            # 최종 보스(영웅 아콘) — 방어 무시 스톰 하이 템플러를 **코어 앞 4섹터**에 6기 이상 모은다
            if hi_armor_boss:
                n_tpl4 = sum(1 for u in p.units.values()
                             if u.key == "hightemplar" and sim.sector_of(int(u.x), int(u.y)) == 4)
                if n_tpl4 < 6:
                    scap = p.sector_cap()
                    cnt4 = p.sector_counts()[4]
                    if cnt4 >= scap:
                        if p.minerals >= 270 + 100 and _sell_one(p, g, AGING, sec=4):
                            acted = True
                    elif p.minerals >= 270 and _buy(p, "hightemplar", sec_only=4):
                        acted = True
                if acted:
                    continue
        if n < cap:
            # 최종 보스(영웅 아콘) — 방어 무시 스톰 하이 템플러를 우선 확보
            if hi_armor_boss and n_templar < 6:
                if _buy(p, "hightemplar", DPS_WANT):
                    acted = True
            if not acted and _next_is_air(p) and n < cap * 0.65:
                for k in AIR_DPS:
                    if _buy(p, k, DPS_WANT):
                        acted = True
                        break
            if not acted and n_tank < max(3, cap * 0.35):
                tpool = LATE_TANKS if stage >= 10 else TANKS
                for k in tpool:
                    if p.minerals >= sim.SHOP[sim.SIDX[k]]["cost"] and _buy(p, k):
                        acted = True
                        break
                if not acted:
                    for k in TANKS:
                        if _buy(p, k):
                            acted = True
                            break
            if not acted and n_dps < max(4, cap * 0.78):
                pool = LATE_DPS if stage >= 8 else DPSERS
                for k in pool:
                    if p.minerals >= sim.SHOP[sim.SIDX[k]]["cost"] and _buy(p, k):
                        acted = True
                        break
                if not acted:
                    for k in DPSERS:
                        if _buy(p, k):
                            acted = True
                            break
            if not acted and n < cap:
                for k in ("marine", "firebat", "hydralisk"):
                    if _buy(p, k, DPS_WANT):
                        acted = True
                        break
        # 2) 후반: 상한이 가득 찼고 돈이 남으면 약한 유닛을 팔아 상위 유닛으로 교체
        #    (8라운드~: 마린·파이어뱃·히드라·벌쳐·고스트 / 10라운드~: 질럿·드라군·골리앗까지)
        if not acted and g is not None and n >= cap and stage >= 8 and p.minerals >= 320:
            pool = set(WEAK)
            for secTry in SECS:
                if _sell_one(p, g, pool, sec=secTry):
                    acted = True
                    break
            if not acted:
                acted = _sell_one(p, g, pool)
        if not acted and (n >= min(cap, 10) or p.minerals >= 450):
            acted = _try_upgrade(p)
        if not acted:
            break


def run_seed(seed, verbose=False):
    random.seed(seed)
    _buy_n[0] = 0
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    for stage in range(1, sim.WAVE_MAX + 1):
        _spend(p, stage, g)
        before = len(p.units)
        g.cmd(p, {"t": "start"})
        for _ in range(12000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        if verbose:
            print("  R%2d army %2d/%2d→%2d kills %4d lives %4.0f min %5d upg w%d a%d s%d c%d l%d sup%d" % (
                stage, before, p.supply_cap(), len(p.units), p.kills, p.lives, p.minerals,
                p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck, p.supply))
        if p.over:
            break
    return p


if __name__ == "__main__":
    seeds = [int(a) for a in sys.argv[1:]] or [0, 1, 2, 3, 4]
    wins = 0
    for sd in seeds:
        p = run_seed(sd)
        if p.victory:
            wins += 1
        print("seed %d — Round %d/%d · 생명 %.0f/%.0f · 유닛 %d/%d · 공격 %d/방어 %d/공속 %d/치명 %d/뽑기 %d/인구 %d · %s" % (
            sd, p.cleared, sim.WAVE_MAX, p.lives, sim.BASE_HP, len(p.units), p.supply_cap(),
            p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck, p.supply, "승리" if p.victory else "패배"))
    print("승리 %d / %d" % (wins, len(seeds)))
    sys.exit(0 if wins else 1)
