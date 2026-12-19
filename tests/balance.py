"""개인 물량막기 5.0 밸런스 검증 봇 — 원작 《개인 물량 막기 1 A2.3 hell》 23라운드(총 11,680기+) 정합 개편판.

두 가지 전략을 검증한다:
  · smart — ① 1→2→3→4 비콘 편성(20기) ② 각 코너 섹터 앞줄에 탱커를 세우는 길막 배치
            ③ 전투 보상 업그레이드(공격력→특수→화력→공속→체력→방어→보급)
            ④ 라운드 돌파 후 정비 시간에 인구수 확장 + 추가 뽑기(최대 45기)
            → Round 1 ~ Final 23 클리어 가능 (선택권 적립 추가 뽑기 포함)
  · lazy  — 20기 자동 배치 그대로 방치(업글·추가 뽑기·재배치 없음)
            → Round 8~12(중반 이전)에 생명 건물이 무너진다

실행: python3 tests/balance.py [seed...] [--lazy] [-v]
  기본: 5개 편성 × seed 0,1,2 = 15판 smart + 5편성 seed 0 lazy
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim

# 검증용 편성(구역별 세트 인덱스) — 서로 다른 색깔의 5가지 조합
FORMATIONS = {
    "A_질럿기계화스톰": (1, 1, 1, 0),   # 질럿 선봉대 · 기계화 소대 · 시즈 포격대 · 스톰 성소
    "C_벌쳐다크리버영웅": (3, 2, 2, 2),   # 벌쳐 기동대 · 다크 기습조 · 리버 포격대 · 지휘관 결전조
    "D_히드라뮤탈러커함대": (2, 3, 0, 3),   # 히드라 사격대 · 뮤탈 폭격대 · 러커 매복조 · 함대 수호대
    "G_방화기계화시즈스톰": (0, 1, 1, 0),   # 화염 방화 소대 · 기계화 소대 · 시즈 포격대 · 스톰 성소
    "H_방화기계화리버스톰": (0, 1, 2, 0),   # 화염 방화 소대 · 기계화 소대 · 리버 포격대 · 스톰 성소
}
DEFAULT_FORMATION = "A_질럿기계화스톰"

# 업그레이드 우선순위 — 4종족/분류 × 공격력·방어력.
# 편성에 실제로 들어 있는 분류(유닛 수가 많은 순)의 공격력 → 방어력 순으로 올린다.
# (인구는 라운드 돌파마다 +2 자동 확장되므로 추가 뽑기는 정비 시간마다 바로 챙긴다)
def upg_order(p):
    cnt = {c: 0 for c in sim.ALLY_CLASSES}
    for u in p.units.values():
        cnt[p.cls_of(u.key)] = cnt.get(p.cls_of(u.key), 0) + 1
    classes = sorted([c for c in sim.ALLY_CLASSES if cnt.get(c, 0) > 0], key=lambda c: -cnt[c])
    order = []
    for c in classes:
        order += [c + "_atk", c + "_def"]
    return tuple(dict.fromkeys(order))


def pick_upgrade(p):
    """지금 살 수 있는 것 중 레벨 비율이 가장 낮은 업그레이드(공격력·방어력 균형 성장)."""
    best = None
    for k in upg_order(p):
        if p.up_lv(k) >= p.UPG_MAX[k]:
            continue
        if p.minerals < p.up_cost(k):
            continue
        score = (p.up_lv(k) / float(p.UPG_MAX[k]), 0 if k.endswith("_atk") else 1)
        if best is None or score < best[0]:
            best = (score, k)
    return best[1] if best else None


# ---------------------------------------------------------------------------
# 길막 배치 — 섹터마다 진행 방향 맨 앞의 '길을 막는' 2×2 슬롯 3개에 가장 단단한 유닛을 세운다
#   (섹터 10×10 = 5×5 슬롯 · 유닛 1기 = 2×2 타일 · BLOCK_R 2.8타일)
# ---------------------------------------------------------------------------
def _blocking_tiles(sec):
    out = []
    for (ax, ay) in sim.SECTOR_SLOTS[sec]:
        cx, cy = sim.slot_center(ax, ay)
        d = min(math.hypot(cx - sim.CL_PTS[i][0], cy - sim.CL_PTS[i][1]) for i in range(sim.CL_N))
        if d <= sim.BLOCK_R:
            out.append((sim.TILE_S.get((int(cx), int(cy)), 0.0), ax, ay))
    return out


def _front_wall(sec):
    bl = sorted(_blocking_tiles(sec))
    if not bl:
        return []
    mn = bl[0][0]
    return [(ax, ay) for s, ax, ay in bl if s <= mn + 0.9][:3]


FRONT_WALL = {sec: _front_wall(sec) for sec in (1, 2, 3, 4)}


def _front_score(u):
    """앞줄 탱커 점수 — 체력·방어력이 높고 사거리가 짧은 유닛을 앞에 세운다."""
    spec = sim.SHOP[sim.SIDX[u.key]]
    hp = spec["hp"] * sim.ALLY_HP_MUL
    return hp * (1 + 0.18 * spec.get("armor", 0)) - spec.get("range", 3) * 14


def arrange_wall(p, g):
    """섹터 앞줄 3슬롯에 탱커를 세우고, 밀려난 유닛은 섹터 안 빈 슬롯으로 보낸다 (정비 시간 재배치)."""
    for sec in (1, 2, 3, 4):
        units = [u for u in p.units.values() if sim.sector_of(*sim.unit_anchor(u)) == sec]
        if not units:
            continue
        units.sort(key=_front_score, reverse=True)
        for i, (tx, ty) in enumerate(FRONT_WALL[sec]):
            if i >= len(units):
                break
            u = units[i]
            if sim.unit_anchor(u) == (tx, ty):
                continue
            other = p.unit_at(tx, ty)
            if other is not None and other.id != u.id:
                free = [t for t in sim.SECTOR_SLOTS[sec] if not p.unit_at(*t)]
                if not free:
                    continue
                g.cmd(p, {"t": "move", "ids": [other.id], "x": free[0][0], "y": free[0][1]})
            g.cmd(p, {"t": "move", "ids": [u.id], "x": tx, "y": ty})


# ---------------------------------------------------------------------------
# 정비 시간 소비 — 인구수 확장 · 추가 뽑기 · 업그레이드
# ---------------------------------------------------------------------------
def unit_cap_for(p):
    """인구 상한 — 기본 20, 라운드 돌파마다 +2 자동 확장 (최대 45기). sim.Session.supply_cap 과 동일."""
    return p.supply_cap()


def spend_smart(p, g):
    """정비 시간: 길막 배치 → 추가 뽑기(인구 자동 확장) → 4분류 공격력·방어력 업그레이드 구매."""
    arrange_wall(p, g)
    for _ in range(60):
        used, cap = p.supply_used(), p.supply_cap()
        # 추가 뽑기 (정비 시간 · 대상 섹터는 남은 인구 순환)
        if used < cap and (p.tickets > 0 or p.minerals >= sim.GACHA_COST):
            err = g.cmd(p, {"t": "gacha", "sector": (used % 4) + 1})
            if err is None:
                continue
        k = pick_upgrade(p)
        if k is None or p.global_up(k) is not None:
            break
    arrange_wall(p, g)


def pick_formation(p, g, form):
    for sec in (1, 2, 3, 4):
        err = g.cmd(p, {"t": "pick", "sec": sec, "set": int(form[sec - 1])})
        if err:
            raise RuntimeError("pick 실패: %s" % err)


def run_seed(seed, form=DEFAULT_FORMATION, verbose=False, strategy="smart"):
    """한 판 시뮬레이션. strategy='smart' | 'lazy'."""
    random.seed(seed)
    f = FORMATIONS[form] if isinstance(form, str) else tuple(form)
    g = sim.Game(board_path=":memory:")
    p, _ = g.join("봇", "terran", 0, "tk-%d" % seed)
    g.new_run(p, 1)
    pick_formation(p, g, f)
    smart = strategy == "smart"
    for stage in range(1, sim.WAVE_MAX + 1):
        if smart:
            spend_smart(p, g)
        before = len(p.units)
        err = g.cmd(p, {"t": "start"})
        if err:
            raise RuntimeError("start 실패: %s" % err)
        for _ in range(40000):
            g.tick(0.05)
            if p.over or (p.ready and not p.wave_active):
                break
        if verbose:
            print("  R%2d army %2d→%2d kills %4d lives %4.0f min %5d | z%d/%d p%d/%d b%d/%d m%d/%d | fallen %d" % (
                stage, before, len(p.units), p.kills, p.lives, p.minerals,
                p.up_lv("zerg_atk"), p.up_lv("zerg_def"), p.up_lv("protoss_atk"), p.up_lv("protoss_def"),
                p.up_lv("terran_bio_atk"), p.up_lv("terran_bio_def"), p.up_lv("terran_mech_atk"), p.up_lv("terran_mech_def"),
                len(p.fallen)))
        if p.over:
            break
    return p


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    verbose = "-v" in args
    args = [a for a in args if a != "-v"]
    want_lazy = "--lazy" in args
    args = [a for a in args if a != "--lazy"]
    forms = [a for a in args if not a.isdigit()] or list(FORMATIONS.keys())
    seeds = [int(a) for a in args if a.isdigit()] or [0, 1, 2]
    ok = True

    # 1) lazy — 20기 방치(업글·추가 뽑기·재배치 없음): 중반 이전 패배
    lazy_seeds = [seeds[0]]
    for fm in forms:
        for sd in lazy_seeds:
            p = run_seed(sd, fm, verbose=verbose, strategy="lazy")
            died_round = p.cleared + 1
            print("LAZY %s seed %d — Round %d/%d 패배 · 생명 %.0f · 유닛 %d · 킬 %d" % (
                fm, sd, died_round, sim.WAVE_MAX, p.lives, len(p.units), p.kills))
            half = (sim.WAVE_MAX + 1) // 2          # 23라운드 중반 = Round 12
            if p.victory or p.cleared >= half:
                ok = False
                print("   !! 방치했는데 Round %d 까지 버텼습니다 — 난이도 상향 필요" % p.cleared)
            elif fm == DEFAULT_FORMATION and p.cleared > 8:
                ok = False
                print("   !! 대표 편성이 Round 9 이전에 패배해야 합니다 (현재 Round %d 패배)" % died_round)

    # 2) smart — 길막 배치 + 업글 + 정비 시간 추가 뽑기: Final 15 클리어
    total_w = total_n = 0
    for fm in forms:
        wins = 0
        for sd in seeds:
            p = run_seed(sd, fm, verbose=verbose, strategy="smart")
            if p.victory:
                wins += 1
            print("SMART %s seed %d — Round %2d/%d · 생명 %4.0f/%.0f · 유닛 %2d/%d · 저그 %d/%d 토스 %d/%d 보병 %d/%d 기계 %d/%d · %s" % (
                fm, sd, p.cleared, sim.WAVE_MAX, p.lives, sim.BASE_HP, len(p.units), p.supply_cap(),
                p.up_lv("zerg_atk"), p.up_lv("zerg_def"), p.up_lv("protoss_atk"), p.up_lv("protoss_def"),
                p.up_lv("terran_bio_atk"), p.up_lv("terran_bio_def"), p.up_lv("terran_mech_atk"), p.up_lv("terran_mech_def"),
                "승리" if p.victory else "패배"))
        print("== %s: 승리 %d / %d" % (fm, wins, len(seeds)))
        total_w += wins
        total_n += len(seeds)
    print("전체 승리 %d / %d (lazy 검증 %s)" % (total_w, total_n, "통과" if ok else "실패"))
    sys.exit(0 if (ok and total_w == total_n) else 1)
