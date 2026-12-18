"""XY 성큰디펜스 밸런스 봇 — 소용돌이(달팽이) 맵에서 30 스테이지를 버틸 수 있는지 확인한다.

  python3 tests/balance.py
tests/test_sim.py 의 test_thirty_stages_clearable 도 이 봇을 쓴다.

봇은 실제 플레이어처럼 통로·플랫폼 바닥(건설 가능 타일)에 성큰을 쌓아
경로를 꼬고(미로), 가스가 모이면 진화·업그레이드하고, 미네랄/가스로 상점 유닛을 사서
배치하며, 은신 웨이브에 대비해 포토 캐논·탐지탑을 세운다.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim


def tower_tiles(p):
    return {(int(round(t.x - 0.5)), int(round(t.y - 0.5))) for t in p.towers.values()}


def unit_tiles(p):
    return {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}


def near_path_tiles(p, rng=3.2):
    """현재 경로에 사거리 안으로 많이 들어오는 빈 건설 타일 (경로 위 타일 가점)."""
    R = int(math.ceil(rng))
    cover = [[0] * sim.GX for _ in range(sim.GY)]
    for px, py in p.path:
        cx, cy = int(px), int(py)
        for gy in range(max(0, cy - R), min(sim.GY, cy + R + 1)):
            for gx in range(max(0, cx - R), min(sim.GX, cx + R + 1)):
                if (px - gx - 0.5) ** 2 + (py - gy - 0.5) ** 2 < rng * rng:
                    cover[gy][gx] += 1
    on_path = {(int(px), int(py)) for px, py in p.path}
    blocked = tower_tiles(p) | unit_tiles(p)
    cand = []
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if not sim.is_buildable(gx, gy) or (gx, gy) in blocked:
                continue
            c = cover[gy][gx]
            if c >= 2:
                score = c + (4 if (gx, gy) in on_path else 0)
                cand.append((-score, gx, gy))
    cand.sort()
    return [(gx, gy) for _s, gx, gy in cand]


BUY_ORDER = ["battlecruiser", "kerrigan", "rayner", "torrasque", "guardian", "archon", "reaver",
             "hightemplar", "tank", "dragoon", "goliath", "hydralisk", "mutalisk", "ghost",
             "darktemplar", "vulture", "firebat", "zealot", "marine", "zergling"]

CLOAK_STAGES = {n for n in range(1, sim.WAVE_MAX + 1)
                if any(sim.MONSTERS[k].get("cloak") for k, _c in sim._wave_def(n))}


def best_detector_tile(s):
    """아직 탐지되지 않는 경로를 가장 많이 덮는 탐지탑 자리."""
    blocked = tower_tiles(s) | unit_tiles(s)
    dets = s.dets()
    r = sim.TOWERS[sim.TIDX["detector"]]["detect"]
    pts = []
    for px, py in s.path:
        covered = False
        for dx, dy, rr in dets:
            if (px - dx) ** 2 + (py - dy) ** 2 <= rr * rr:
                covered = True
                break
        if not covered:
            pts.append((px, py))
    if not pts:
        return None, 0
    best, bestc = None, 0
    for gy in range(sim.GY):
        for gx in range(sim.GX):
            if not sim.is_buildable(gx, gy) or (gx, gy) in blocked:
                continue
            c = 0
            for px, py in pts:
                if (px - gx - 0.5) ** 2 + (py - gy - 0.5) ** 2 <= r * r:
                    c += 1
            if c > bestc:
                best, bestc = (gx, gy), c
    return best, bestc


def play(stage_max=sim.WAVE_MAX, seed=20261218, verbose=True, db=":memory:", max_time=7200, dt=0.1):
    random.seed(seed)
    g = sim.Game(board_path=db)
    s, _ = g.join("봇", "zerg", 0, "bot-" + str(seed))
    g.new_run(s, 1)
    last_stage = 0
    log = []
    plan = []
    plan_t = -9.0
    act_t = -9.0
    ready_t = -1
    step = int(round(0.1 / dt)) if dt < 0.1 else 1
    while g.time < max_time and s.started and not s.over:
        g.tick(dt)
        if not s.alive or s.over:
            break
        if s.stage != last_stage:
            last_stage = s.stage
            row = dict(stage=last_stage, lives=s.lives, kills=s.kills, min=int(s.minerals),
                       gas=int(s.gas), civ=s.civ, towers=len(s.towers), units=len(s.units),
                       wp=s.weapon, ad=s.adrenal, path=len(s.path), t=int(g.time))
            log.append(row)
            if verbose:
                print(f"  S{last_stage:>2} t={int(g.time):>4} 라이프 {s.lives:>2} 킬 {s.kills:>5} "
                      f"미네랄 {row['min']:>4} 가스 {row['gas']:>4} 시민 {s.civ:>2} 타워 {row['towers']:>2} "
                      f"유닛 {row['units']:>2} (무기{s.weapon}/공속{s.adrenal}) 경로 {len(s.path)}", flush=True)
        # 정비 대기(수동 시작) — 준비 동작을 몇 초 한 뒤 시작 버튼을 누른다
        if s.ready and not s.wave_active:
            if ready_t < 0:
                ready_t = g.time
            elif g.time - ready_t >= 6.0:
                g.cmd(s, {"t": "start"})
        else:
            ready_t = -1
        # 행동은 0.25초 간격으로 한 가지씩만 결정한다 (봇 계산 비용 절감)
        if g.time - act_t < 0.25:
            continue
        act_t = g.time
        if not plan or g.time - plan_t > 2.0:
            plan = near_path_tiles(s)
            plan_t = g.time
        towers = list(s.towers.values())
        kinds = [sim.TOWERS[t.type]["key"] for t in towers]
        n_cannon = kinds.count("cannon")
        n_tank = kinds.count("tank")
        n_det = kinds.count("detector")
        total = len(towers)
        tower_target = 8 + min(30, s.stage)
        did = False
        # 0) 은신 웨이브 중에는 스캔할 미네랄을 남겨 둔다
        cloak_wave = s.stage in CLOAK_STAGES or (s.stage + 1) in CLOAK_STAGES
        reserve = sim.SCAN_COST if (cloak_wave and s.scan_t <= 0) else 0

        def place_tower(kind, tiles):
            nonlocal did, plan_t
            cm, cg = s.cost_for(kind)
            if s.minerals < cm or s.gas < cg or not plan:
                return False
            for (gx, gy) in list(tiles):
                if s.tower_at(gx, gy) is not None or s.unit_at(gx, gy) is not None:
                    continue
                err = s.build(kind, gx, gy)
                if err is None:
                    plan_t = -9.0
                    return True
                if "막힙니다" in err and (gx, gy) in plan:
                    plan.remove((gx, gy))
            return False

        # 0) 은신 유닛이 보이면 전술 스캔 (여분 미네랄은 스캔용으로 비워 둔다)
        if s.scan_t <= 0 and s.minerals >= sim.SCAN_COST:
            for m in s.monsters:
                if sim.MONSTERS[sim.MTYPES[m.ti]].get("cloak") and not s.is_detected(m):
                    g.cmd(s, {"t": "scan"})
                    did = True
                    break
        if reserve and s.minerals < reserve and did:
            continue
        # 1) 탐지탑: 은신 웨이브 전에 경로를 덮을 만큼
        if not did and s.stage >= 7 and n_det < 14 and s.minerals >= s.cost_for("detector")[0] + reserve:
            dtile, dcov = best_detector_tile(s)
            if dtile is not None and (dcov >= 6 or s.stage >= 9):
                did = s.build("detector", dtile[0], dtile[1]) is None
        # 2) 타워 건설: 단계별 목표 수까지 성큰(미로) 중심 + 캐논/탱크 비율
        if not did and total < tower_target and s.minerals >= min(s.cost_for(k)[0] for k in ("sunken", "cannon", "tank")) + reserve:
            choices = []
            if total >= 4 and n_cannon < max(1, total // 3):
                choices.append("cannon")
            if n_tank < max(0, (total - 10) // 5):
                choices.append("tank")
            choices.append("sunken")
            for kind in choices:
                if s.minerals < s.cost_for(kind)[0] + reserve:
                    continue
                if place_tower(kind, plan[:40]):
                    did = True
                    break
        # 3) 성큰 진화 (강화 → 킹)
        if not did and s.gas >= 20:
            for tw in sorted(s.towers.values(), key=lambda q: q.id):
                if tw.type < 2:
                    if s.upgrade(tw.id) is None:
                        did = True
                        break
                    break
        # 4) 글로벌 업그레이드
        if not did and len(s.towers) >= 8 and s.minerals >= 100 + 65 * s.weapon + reserve:
            if s.weapon < 10 and s.weapon <= s.adrenal and s.minerals >= 100 + 65 * s.weapon + reserve:
                did = s.global_up("weapon") is None
            elif s.adrenal < 8 and s.minerals >= 120 + 80 * s.adrenal + reserve:
                did = s.global_up("adrenal") is None
            elif s.weapon < 10 and s.minerals >= 100 + 65 * s.weapon + reserve:
                did = s.global_up("weapon") is None
        # 5) 상점 유닛 구매 (초반엔 값싼 유닛, 이후엔 강한 유닛을 모아서 산다)
        if not did and len(s.units) < 80:
            min_buy = 35 if len(s.units) < 12 else 95
            if s.minerals >= min_buy + reserve:
                for key in BUY_ORDER:
                    spec = sim.SHOP[sim.SIDX[key]]
                    m, gas = spec["cost"]
                    if s.minerals < m + reserve or s.gas < gas:
                        continue
                    if spec["tier"] == 4 and s.minerals < m + 150:
                        continue
                    placed = False
                    for (gx, gy) in plan[:12]:
                        if s.tower_at(gx, gy) is not None or s.unit_at(gx, gy) is not None:
                            continue
                        if s.summon(key, gx, gy) is None:
                            placed = True
                            break
                    if placed:
                        did = True
                        plan_t = -9.0
                        break
        # 6) 남은 시민으로 시민 뽑기 (2시민 → 랜덤 유닛) — 유닛 자리가 있을 때만
        if not did and s.civ >= 2 and len(s.units) < 60:
            if g.cmd(s, {"t": "gacha", "kind": "civ"}) is None:
                did = True
    return dict(stage=s.best_stage, lives=s.lives, kills=s.kills, alive=s.alive,
                towers=len(s.towers), units=len(s.units), weapon=s.weapon, adrenal=s.adrenal,
                victory=s.victory, log=log, path=len(s.path), time=int(g.time))


if __name__ == "__main__":
    for seed in (20261218, 7):
        print("시드:", seed, flush=True)
        r = play(seed=seed)
        r.pop("log")
        print("  결과:", r)
