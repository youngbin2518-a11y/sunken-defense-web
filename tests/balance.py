"""개인 물량막기 난이도 확인용 봇 — 뽑기·업글로 유닛을 채워 30라운드 최종 보스까지.

실행: python3 tests/balance.py [seed...]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim


def _try_upgrade(p):
    """살 수 있는 업그레이드 한 단계 (공격력 → 방어력 → 공속 순)."""
    for kind, lv, mx in (("weapon", p.weapon, sim.MAX_WEAPON_LV),
                         ("armor", p.armor_lv, sim.MAX_ARMOR_LV),
                         ("adrenal", p.adrenal, sim.MAX_ADRENAL_LV)):
        if lv < mx and p.minerals >= p.up_cost(kind):
            if p.global_up(kind) is None:
                return True
    return False


def run_seed(seed):
    random.seed(seed)
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    for stage in range(1, sim.WAVE_MAX + 1):
        # 사람처럼: 스테이지에 맞춰 army 규모를 늘리고, 남는 미네랄은 업그레이드로
        target_units = min(70, 6 + stage * 2)
        for _ in range(400):
            acted = False
            n = len(p.units)
            if n < target_units and p.minerals >= 90:
                if p.minerals >= 250 and n >= 12 and random.random() < 0.35:
                    kind = "hero"
                elif p.minerals >= 160 and n >= 8 and random.random() < 0.5:
                    kind = "adv"
                else:
                    kind = "unit"
                if g.cmd(p, {"t": "gacha", "kind": kind}) is None:
                    acted = True
            if not acted:
                acted = _try_upgrade(p)
            if not acted:
                break
        g.cmd(p, {"t": "start"})
        for _ in range(8000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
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
        print("seed %d — STAGE %d/%d · 생명 %.0f/%.0f · 유닛 %d · 공격 %d/방어 %d/공속 %d · %s" % (
            sd, p.cleared, sim.WAVE_MAX, p.lives, sim.BASE_HP, len(p.units),
            p.weapon, p.armor_lv, p.adrenal, "승리" if p.victory else "패배"))
    print("승리 %d / %d" % (wins, len(seeds)))
    sys.exit(0 if wins else 1)
