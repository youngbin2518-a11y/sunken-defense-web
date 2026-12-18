"""개인 물량막기 난이도 확인용 봇 — 15라운드(Round 1 ~ Final 15) 완주 확인.

사람처럼 플레이한다:
  · 인구수 확장 업그레이드로 상한을 17 → 40 까지 넓혀 가며 부대를 키운다
  · 코어 앞 길목(행군 중앙선 후반부)에 부대를 집결시켜 방어선을 만든다
    — 앞줄 근접·탱커(질럿·드라군·토라스크)가 길을 막고, 뒤에 원거리·광역 딜러가 받아친다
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
# 공중 웨이브용 — 공중을 때릴 수 있는 유닛 위주로 산다
AIR_DPS = ["marine", "goliath", "hydralisk", "dragoon", "archon", "mutalisk", "ghost", "battlecruiser"]

CL = sim.CL_LEN
# 코어 앞 길목 방어선(진행거리 CL-16 ~ 코어) — 앞줄(작은 s) → 뒷줄(큰 s)
DEFENSE = []
for _gy in range(sim.GY):
    for _gx in range(sim.GX):
        if sim.LAYOUT[_gy][_gx] == '.' and sim.PLACEABLE[_gy][_gx] == 1:
            _s = sim.TILE_S.get((_gx, _gy), 999)
            if _s >= CL - 16:
                DEFENSE.append((_s, _gx, _gy))
DEFENSE.sort()

TANK_WANT = [CL - 10, CL - 9, CL - 10, CL - 8, CL - 11, CL - 9]
DPS_WANT = [CL - 8, CL - 7, CL - 6, CL - 5, CL - 4, CL - 8, CL - 7, CL - 6, CL - 5, CL - 3]
_buy_n = [0]


def _free(tiles, p):
    used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}
    return [t for t in tiles if (t[1], t[2]) not in used]


def _buy(p, key, wants=None):
    """방어선 창(코어 앞)에서 원하는 진행거리에 가장 가까운 빈 타일에 산다."""
    spec = sim.SHOP[sim.SIDX[key]]
    if p.minerals < spec["cost"]:
        return False
    if len(p.units) >= p.supply_cap():
        return False
    if wants is None:
        wants = TANK_WANT if key in TANKS else DPS_WANT
    want = wants[_buy_n[0] % len(wants)]
    _buy_n[0] += 1
    tiles = _free(DEFENSE, p)
    if not tiles:
        return False
    best = min(tiles, key=lambda t: abs(t[0] - want))
    return p.summon(key, best[1], best[2]) is None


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
        if not acted and g is not None and n >= cap and stage >= 8 and p.minerals >= 300:
            weak = [u for u in sorted(p.units.values(), key=lambda q: q.id) if u.key in WEAK]
            if weak:
                if g.cmd(p, {"t": "sell", "id": -weak[0].id}) is None:
                    acted = True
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
