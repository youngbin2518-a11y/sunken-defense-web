"""개인 물량막기 난이도 확인용 봇 — 뽑기·업글로 유닛을 채워 30라운드 최종 보스까지.

실행: python3 tests/balance.py [seed...]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim


def run_seed(seed):
    random.seed(seed)
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    for stage in range(1, sim.WAVE_MAX + 1):
        for _ in range(60):
            acted = False
            if len(p.units) < 70 and p.minerals >= 90 and (len(p.units) < 14 or random.random() < 0.55):
                kind = "hero" if (p.minerals >= 250 and random.random() < 0.25) else (
                    "adv" if p.minerals >= 160 and random.random() < 0.5 else "unit")
                if g.cmd(p, {"t": "gacha", "kind": kind}) is None:
                    acted = True
            if not acted:
                if p.minerals >= 100 + 65 * p.weapon and p.weapon < sim.MAX_WEAPON_LV:
                    p.global_up("weapon"); acted = True
                elif p.minerals >= 110 + 70 * p.armor_lv and p.armor_lv < sim.MAX_ARMOR_LV:
                    p.global_up("armor"); acted = True
                elif p.minerals >= 120 + 80 * p.adrenal and p.adrenal < sim.MAX_ADRENAL_LV:
                    p.global_up("adrenal"); acted = True
                elif len(p.units) < 70 and p.minerals >= 90:
                    g.cmd(p, {"t": "gacha", "kind": "unit"}); acted = True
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
