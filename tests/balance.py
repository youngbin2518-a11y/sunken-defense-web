"""개인 물량막기 난이도 확인용 봇 — 뽑기·업글로 유닛을 채워 30라운드 최종 보스까지.

사람처럼 플레이한다:
  · 통로 위 앞줄에 근접·탱커(질럿·드라군·토라스크)를 세워 길을 막고
  · 뒤 플랫폼에 시즈탱크·리버·하이템플러·아콘 같은 광역 딜러를 깔고
  · 남는 미네랄은 뽑기와 업그레이드(공격력·방어력·공속·치명타·뽑기확률)로

실행: python3 tests/balance.py [seed...]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

TANKS = ["zealot", "zealot", "dragoon", "goliath", "zealot", "torrasque"]
DPSERS = ["marine", "firebat", "tank", "reaver", "hightemplar", "archon", "guardian", "kerrigan", "battlecruiser"]
# 공중 웨이브용 — 공중을 때릴 수 있는 유닛 위주로 산다
AIR_DPS = ["marine", "goliath", "hydralisk", "dragoon", "archon", "mutalisk", "ghost", "battlecruiser"]


def _lane_tiles():
    """입구에서 가까운 순서의 통로 타일 (배치 가능한 곳)."""
    out = []
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if sim.LAYOUT[gy][gx] == '.' and sim.PLACEABLE[gy][gx] == 1:
                d = sim.TILE_S.get((gx, gy))
                if d is None:
                    continue
                out.append((d, gx, gy))
    out.sort()
    return [(gx, gy) for _d, gx, gy in out]


def _plat_tiles():
    out = []
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if sim.PLATFORM_ONLY[gy][gx] == 1 and sim.PLACEABLE[gy][gx] == 1:
                d = sim.TILE_S.get((gx, gy))
                out.append((d if d is not None else 999, gx, gy))
    out.sort()
    return [(gx, gy) for _d, gx, gy in out]


LANE = _lane_tiles()
PLAT = _plat_tiles()


def _free(tiles, p):
    used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}
    return [t for t in tiles if t not in used]


_SPREAD = [5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65]
_buy_n = [0]


def _buy(p, key, tiles=None):
    """경로 전 구간에 골고루(입구→코어) 유닛을 산다 — 한쪽에 몰리지 않게."""
    spec = sim.SHOP[sim.SIDX[key]]
    if p.minerals < spec["cost"]:
        return False
    if tiles is None:
        tiles = _free(LANE, p) if key in TANKS else _free(PLAT, p)
    else:
        tiles = _free(tiles, p)
    if not tiles:
        tiles = _free(LANE + PLAT, p)
    if not tiles:
        return False
    want = _SPREAD[_buy_n[0] % len(_SPREAD)]
    _buy_n[0] += 1
    best = min(tiles, key=lambda t: abs(sim.TILE_S.get(t, 999) - want))
    return p.summon(key, best[0], best[1]) is None


def _try_upgrade(p):
    """살 수 있는 업그레이드 한 단계 (공격력 → 방어력 → 공속 → 치명타 → 뽑기 순)."""
    for kind in ("weapon", "armor", "adrenal", "crit", "luck"):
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


def _spend(p, stage):
    """정비 시간: army 를 늘리고 남는 미네랄은 업그레이드/뽑기."""
    target = min(sim.MAX_UNITS, 10 + stage * 5)
    tries = 0
    while tries < 240:
        tries += 1
        n = len(p.units)
        acted = False
        n_tank = sum(1 for u in p.units.values() if u.key in TANKS)
        n_dps = sum(1 for u in p.units.values() if u.key in DPSERS)
        if n < target:
            if _next_is_air(p) and n < target * 0.55:
                for k in AIR_DPS:
                    if _buy(p, k, _free(PLAT, p)):
                        acted = True
                        break
            if acted:
                pass
            elif n_tank < max(4, target * 0.34):
                for k in TANKS:
                    if _buy(p, k):
                        acted = True
                        break
            elif n_dps < max(4, target * 0.42):
                for k in DPSERS:
                    if _buy(p, k):
                        acted = True
                        break
        if not acted and n < target and p.minerals >= sim.GACHA_COST["unit"]:
            kind = "hero" if p.minerals >= 9000 and random.random() < 0.5 else \
                   "adv" if p.minerals >= 4000 and random.random() < 0.5 else "unit"
            if p.gacha(kind) is None:
                acted = True
        if not acted:
            acted = _try_upgrade(p)
        if not acted:
            break


def run_seed(seed, verbose=False):
    random.seed(seed)
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    for stage in range(1, sim.WAVE_MAX + 1):
        _spend(p, stage)
        g.cmd(p, {"t": "start"})
        for _ in range(12000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        if verbose:
            print("  S%2d army %2d peak %3d kills %4d lives %4.0f min %5d" % (
                stage, len(p.units), 0, p.kills, p.lives, p.minerals))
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
        print("seed %d — STAGE %d/%d · 생명 %.0f/%.0f · 유닛 %d · 공격 %d/방어 %d/공속 %d/치명 %d/뽑기 %d · %s" % (
            sd, p.cleared, sim.WAVE_MAX, p.lives, sim.BASE_HP, len(p.units),
            p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck, "승리" if p.victory else "패배"))
    print("승리 %d / %d" % (wins, len(seeds)))
    sys.exit(0 if wins else 1)
