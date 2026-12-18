"""개인 물량막기 5.0 밸런스 검증 봇 — 「4회 비콘 편성 + 업그레이드」만으로 Round 1 ~ Final 15 완주 확인.

5.0 규칙:
  · 무한 소환(뽑기·상점) 없음 — 1구역→2구역→3구역→4구역 순서로 각 구역의 유닛 세트 1개를 골라
    총 4회 편성(20기)을 완성한다.
  · 자원은 전투 보상(킬·라운드 돌파)으로만 얻고, 업그레이드 건물 구역 4동(8종 업글)에서만 쓴다.
  · 전사한 병력은 라운드 돌파 시 복귀한다.

실행: python3 tests/balance.py [seed...]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

# 검증용 편성(구역별 세트 인덱스) — 서로 다른 색깔의 4가지 조합
FORMATIONS = {
    "A_질럿기계화스톰": (1, 1, 1, 0),   # 질럿 선봉대 · 기계화 소대 · 시즈 포격대 · 스톰 성소
    "C_벌쳐다크리버영웅": (3, 2, 2, 2),   # 벌쳐 기동대 · 다크 기습조 · 리버 포격대 · 지휘관 결전조
    "D_히드라뮤탈러커함대": (2, 3, 0, 3),   # 히드라 사격대 · 뮤탈 폭격대 · 러커 매복조 · 함대 수호대
    "G_방화기계화시즈스톰": (0, 1, 1, 0),   # 화염 방화 소대 · 기계화 소대 · 시즈 포격대 · 스톰 성소
    "H_방화기계화리버스톰": (0, 1, 2, 0),   # 화염 방화 소대 · 기계화 소대 · 리버 포격대 · 스톰 성소
}
DEFAULT_FORMATION = "A_질럿기계화스톰"

# 업그레이드 우선순위 — 화력(공격·특수·화력·공속)을 먼저, 그 다음 생존(방어·체력·보급), 마지막 인구
UPG_ORDER = ("weapon", "special", "crit", "adrenal", "vital", "armor", "buff", "supply")


def _spend(p):
    """정비 시간: 전투 보상 자원으로 업그레이드 건물의 업글을 산다."""
    tries = 0
    while tries < 200:
        tries += 1
        bought = False
        for k in UPG_ORDER:
            if p.up_lv(k) >= p.UPG_MAX[k]:
                continue
            c = p.up_cost(k)
            if p.minerals >= c:
                if p.global_up(k) is None:
                    bought = True
                    break   # 한 단계 사고 우선순위 처음부터 다시
        if not bought:
            break


def pick_formation(p, g, form):
    for sec in (1, 2, 3, 4):
        err = g.cmd(p, {"t": "pick", "sec": sec, "set": int(form[sec - 1])})
        if err:
            raise RuntimeError("pick 실패: %s" % err)


def run_seed(seed, form=DEFAULT_FORMATION, verbose=False):
    random.seed(seed)
    f = FORMOD = FORMATIONS[form] if isinstance(form, str) else tuple(form)
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    pick_formation(p, g, f)
    for stage in range(1, sim.WAVE_MAX + 1):
        _spend(p)
        before = len(p.units)
        err = g.cmd(p, {"t": "start"})
        if err:
            raise RuntimeError("start 실패: %s" % err)
        for _ in range(20000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        if verbose:
            print("  R%2d army %2d→%2d kills %4d lives %4.0f min %5d | w%d sp%d c%d a%d v%d ar%d b%d sup%d | fallen %d" % (
                stage, before, len(p.units), p.kills, p.lives, p.minerals,
                p.weapon, p.special, p.crit, p.adrenal, p.vital, p.armor_lv, p.buff, p.supply,
                len(p.fallen)))
        if p.over:
            break
    return p


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    verbose = "-v" in args
    args = [a for a in args if a != "-v"]
    forms = [a for a in args if not a.isdigit()] or list(FORMATIONS.keys())
    seeds = [int(a) for a in args if a.isdigit()] or [0, 1, 2, 3, 4]
    total_w = total_n = 0
    for fm in forms:
        wins = 0
        for sd in seeds:
            p = run_seed(sd, fm, verbose=verbose)
            if p.victory:
                wins += 1
            print("%s seed %d — Round %2d/%d · 생명 %4.0f/%.0f · 유닛 %2d/%d · 공격 %2d/특수 %d/화력 %d/공속 %d/체력 %d/방어 %d/보급 %d/인구 %d · %s" % (
                fm, sd, p.cleared, sim.WAVE_MAX, p.lives, sim.BASE_HP, len(p.units), p.supply_cap(),
                p.weapon, p.special, p.crit, p.adrenal, p.vital, p.armor_lv, p.buff, p.supply,
                "승리" if p.victory else "패배"))
        print("== %s: 승리 %d / %d" % (fm, wins, len(seeds)))
        total_w += wins
        total_n += len(seeds)
    print("전체 승리 %d / %d" % (total_w, total_n))
    sys.exit(0 if total_w == total_n else 1)
