"""
개인 XY 성큰디펜스 (StarCraft 1 Space 플랫폼) — 서버 권위 시뮬레이션.

플레이어는 넓은 우주 플랫폼 위에 성큰 콜로니를 쌓아 **적 이동 경로(미로)를 직접 꼬아** 만든다.
적은 입구에서 출구까지 BFS 최단경로로 이동하고, 길을 완전히 막는 위치에는 건설할 수 없다.
시민(Civilian)을 모아 상점 유닛을 소환하고, 시민 복권으로 대박을 노린다.
스테이지를 돌파할 때마다 SQLite에 기록하고 접속 중인 모두에게 공지한다.
"""
import math
import os
import random
import sqlite3
import threading
import time
import uuid
from collections import deque

# ----------------------------------------------------------------------------
# 맵 — 광폭(3칸) 3단 스위치백 통로 — 24×15
#   입구(왼쪽 위) → 위 통로를 오른쪽 끝까지 → 오른쪽 연결로로 아래 통로
#   → 왼쪽 끝까지 → 왼쪽 연결로로 아래 통로 → 오른쪽 끝 코어(생명 건물)
#   '.'=적 이동 통로(트랙·폭 3칸, 적만 지나간다) / 'p'=아군 배치 플랫폼 / '#'=절벽 벽
#   통로를 3칸으로 넓혀 적이 1열 종대가 아니라 횡대로 떼거지로 몰려오게 한다.
# ----------------------------------------------------------------------------
TILE = 32
GX, GY = 24, 15
SPAWN = (0, 2)
EXIT = (22, 12)
LANE_W = 3          # 적 통로 폭(칸) — 3칸 광폭 통로

# 통로(트랙) 사각형 (x0, y0, x1, y1)
TRACK_RECTS = [
    (1, 1, 22, 3),      # 위 통로 (왼→오)
    (20, 1, 22, 8),     # 오른쪽 연결로 (위→아래)
    (1, 6, 22, 8),      # 가운데 통로 (오→왼)
    (1, 6, 3, 13),      # 왼쪽 연결로 (위→아래)
    (1, 11, 22, 13),    # 아래 통로 (왼→오) → 코어
]
# 아군 배치 플랫폼 사각형 — 통로 사이 2줄 난간 (양쪽 통로에 사거리가 닿는다)
PLAT_RECTS = [
    (0, 4, 19, 5),      # 위·가운데 통로 사이 2줄 난간
    (4, 9, 22, 10),     # 가운데·아래 통로 사이 2줄 난간
]


def _build_layout():
    """광폭 통로 맵 타일 배치. '#'=절벽 벽, '.'=적 통로, 'p'=배치 플랫폼, S/E=입구·코어."""
    g = [['#'] * GX for _ in range(GY)]
    for (x0, y0, x1, y1) in TRACK_RECTS:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                g[y][x] = '.'
    for (x0, y0, x1, y1) in PLAT_RECTS:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if g[y][x] == '#':
                    g[y][x] = 'p'
    g[SPAWN[1]][SPAWN[0]] = 'S'
    g[EXIT[1]][EXIT[0]] = 'E'
    return [''.join(r) for r in g]


LAYOUT = _build_layout()
WALK_MASK = [[1 if ch in '.SE' else 0 for ch in row] for row in LAYOUT]
WALK_STR = "/".join("".join(str(v) for v in WALK_MASK[y]) for y in range(GY))
LAYOUT_STR = "/".join(LAYOUT)
TRACK_STR = "/".join("".join('1' if ch in '.SE' else '0' for ch in row) for row in LAYOUT)


def in_bounds(gx, gy):
    return 0 <= gx < GX and 0 <= gy < GY


def is_walkable(gx, gy):
    """적 통로(트랙)·입구·출구만 이동 가능 — 배치 플랫폼과 절벽 벽은 못 지나간다."""
    return 0 <= gx < GX and 0 <= gy < GY and WALK_MASK[gy][gx] == 1


def bfs_path(blocked):
    """입구 → 출구 최단경로(타일 목록). 막혀 있으면 None."""
    start, goal = SPAWN, EXIT
    if start in blocked or goal in blocked:
        return None
    prev = {start: None}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not is_walkable(nx, ny):
                continue
            if (nx, ny) in blocked or (nx, ny) in prev:
                continue
            prev[(nx, ny)] = (x, y)
            q.append((nx, ny))
    if goal not in prev:
        return None
    path = []
    cur = goal
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return path


def path_points(tiles):
    """타일 목록 → 월드 좌표 폴리라인."""
    return [(x + 0.5, y + 0.5) for x, y in tiles]


def pos_on(path, d):
    """폴리라인(path: [(x,y)...]) 위 진행거리 d(타일) → (x, y, 구간방향)."""
    if not path:
        return SPAWN[0] + 0.5, SPAWN[1] + 0.5, 1.0, 0.0
    if d <= 0:
        (ax, ay) = path[0]
        (bx, by) = path[1] if len(path) > 1 else path[0]
        L = math.hypot(bx - ax, by - ay) or 1
        return ax, ay, (bx - ax) / L, (by - ay) / L
    acc = 0.0
    for i in range(len(path) - 1):
        ax, ay = path[i]
        bx, by = path[i + 1]
        L = math.hypot(bx - ax, by - ay)
        if d <= acc + L:
            t = (d - acc) / L if L else 0
            return ax + (bx - ax) * t, ay + (by - ay) * t, (bx - ax) / (L or 1), (by - ay) / (L or 1)
        acc += L
    ax, ay = path[-1]
    bx, by = path[-2] if len(path) > 1 else path[-1]
    L = math.hypot(bx - ax, by - ay) or 1
    return ax, ay, (ax - bx) / L, (ay - by) / L


def path_len(path):
    return max(1, len(path) - 1)


def nearest_dist(path, x, y):
    """월드 좌표 → path 위 진행거리(가장 가까운 지점)."""
    best_d, best_s = 1e9, 0.0
    acc = 0.0
    for i in range(len(path) - 1):
        ax, ay = path[i]
        bx, by = path[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
        px, py = ax + dx * t, ay + dy * t
        dd = (x - px) ** 2 + (y - py) ** 2
        if dd < best_d:
            best_d = dd
            best_s = acc + t * math.sqrt(L2)
        acc += math.sqrt(L2)
    return best_s


# ---------------------------------------------------------------------------
# 적 통로 중앙선(centerline) — 벽 밀착 방지
#   - 통로가 3칸(폭 3타일) 넓으므로 BFS 타일 최단경로나 4방향 flow field 를 그대로 쓰면
#     적이 통로 안쪽 벽(플랫폼 바로 아래)에 딱 붙어 1줄로 행군하게 된다.
#   - 각 통로 사각형의 정중앙(예: 위 통로 y=2.5, 가운데 통로 y=7.5)을 잇는 웨이포인트
#     중심선을 만들고, 꺾이는 모서리는 1타일 반경의 2차 베지어로 둥글게 이어 준다.
#   - 적은 이 중심선 위 진행거리(s)를 따라 행군하고, 중심선에 수직인 좌우 오프셋
#     (-0.85 ~ +0.85 타일)으로 고르게 퍼진다. 코너에서도 오프셋이 벽을 파고들지 않는다.
# ---------------------------------------------------------------------------
CL_RADIUS = 1.0
CL_OFFSET_MAX = 0.85
CL_WAYPOINTS = [
    (0.5, 2.5),      # 입구 → 위 통로 정중앙(행 1~3의 중심 y=2.5)
    (21.5, 2.5),     # 오른쪽 연결로 정중앙(열 20~22의 중심 x=21.5)
    (21.5, 7.5),     # 가운데 통로 정중앙(행 6~8의 중심 y=7.5)
    (2.5, 7.5),      # 왼쪽 연결로 정중앙(열 1~3의 중심 x=2.5)
    (2.5, 12.5),     # 아래 통로 정중앙(행 11~13의 중심 y=12.5)
    (22.5, 12.5),    # 생명 건물(출구) 정면
]


def _build_centerline(waypoints=None, radius=CL_RADIUS):
    """웨이포인트 중심선 → (균일 간격 좌표 목록, 접선 목록, 간격, 전체 길이)."""
    W = list(waypoints or CL_WAYPOINTS)
    segs = []
    cur = W[0]
    for i in range(1, len(W) - 1):
        ax, ay = W[i - 1]
        bx, by = W[i]
        cx, cy = W[i + 1]
        dix, diy = bx - ax, by - ay
        li = math.hypot(dix, diy) or 1.0
        dox, doy = cx - bx, cy - by
        lo = math.hypot(dox, doy) or 1.0
        r = min(radius, li * 0.45, lo * 0.45)
        pin = (bx - dix / li * r, by - diy / li * r)
        pout = (bx + dox / lo * r, by + doy / lo * r)
        segs.append(("L", cur, pin))
        segs.append(("Q", pin, (bx, by), pout))
        cur = pout
    segs.append(("L", cur, W[-1]))
    raw = []
    for sg in segs:
        if sg[0] == "L":
            _, a, b = sg
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(math.ceil(L / 0.05)))
            for k in range(n + 1):
                t = k / n
                raw.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        else:
            _, p0, p1, p2 = sg
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            n = max(2, int(math.ceil(L / 0.05)))
            for k in range(n + 1):
                t = k / n
                it = 1.0 - t
                raw.append((it * it * p0[0] + 2 * it * t * p1[0] + t * t * p2[0],
                            it * it * p0[1] + 2 * it * t * p1[1] + t * t * p2[1]))
    cum = [0.0]
    for i in range(1, len(raw)):
        cum.append(cum[-1] + math.hypot(raw[i][0] - raw[i - 1][0], raw[i][1] - raw[i - 1][1]))
    total = cum[-1]
    n = max(2, int(round(total / 0.25)))
    step = total / n
    pts = []
    j = 0
    for i in range(n + 1):
        s = i * step
        while j < len(cum) - 2 and cum[j + 1] < s:
            j += 1
        seg = (cum[j + 1] - cum[j]) or 1e-9
        t = (s - cum[j]) / seg
        pts.append((raw[j][0] + (raw[j + 1][0] - raw[j][0]) * t,
                    raw[j][1] + (raw[j + 1][1] - raw[j][1]) * t))
    tans = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        tans.append((dx / L, dy / L))
    return pts, tans, step, total


CL_PTS, CL_TAN, CL_STEP, CL_LEN = _build_centerline()
CL_N = len(CL_PTS)


def centerline_sample(s, lane=0.0):
    """중심선 진행거리 s(타일)와 좌우 오프셋 lane(타일) → (x, y, 접선 x, 접선 y).

    lane > 0 은 진행 방향의 왼쪽(수직 노멀 = (-ty, tx)) 쪽 오프셋.
    입구 타일(0,2)은 폭 1칸이라 입구 부근에서는 오프셋을 서서히 펼친다.
    """
    if s <= 0:
        i, f = 0, 0.0
    elif s >= CL_LEN:
        i, f = CL_N - 2, 1.0
    else:
        u = s / CL_STEP
        i = int(u)
        if i > CL_N - 2:
            i, f = CL_N - 2, 1.0
        else:
            f = u - i
    ax, ay = CL_PTS[i]
    bx, by = CL_PTS[i + 1]
    x = ax + (bx - ax) * f
    y = ay + (by - ay) * f
    tax, tay = CL_TAN[i]
    tbx, tby = CL_TAN[i + 1]
    tx, ty = tax + (tbx - tax) * f, tay + (tby - tay) * f
    L = math.hypot(tx, ty) or 1.0
    tx /= L
    ty /= L
    if lane:
        taper = max(0.0, min(1.0, (s - 0.10) / 0.95))
        x += -ty * lane * taper
        y += tx * lane * taper
    return x, y, tx, ty


# ---------------------------------------------------------------------------
# 고정 적 이동 경로(트랙) vs 아군 배치 전용 플랫폼
#   - 적은 '트랙'(PATH_TILES) 위로만 지나가고, 아군은 트랙이 아닌 밝은 플랫폼 타일에만
#     배치할 수 있다. (타워가 없으므로 경로는 고정 — 길 vs 배치 공간이 항상 분리)
# ---------------------------------------------------------------------------
PATH_TILES = bfs_path(set()) or []
PATH_SET = set(PATH_TILES)


def _build_tile_s():
    """타일 → 통로 중앙선 진행거리(가까운 지점). 입구에서 먼 순서 정렬 등에 쓴다."""
    out = {}
    for _y in range(GY):
        for _x in range(GX):
            if LAYOUT[_y][_x] in '.SE':
                out[(_x, _y)] = nearest_dist(CL_PTS, _x + 0.5, _y + 0.5)
    return out


TILE_S = _build_tile_s()
CENTER_DIST = TILE_S
# 클라이언트에 내려주는 경로 점선 — 적이 실제로 행군하는 통로 중앙선을 그대로 보여준다
PATH_POINTS = [(round(CL_PTS[i][0], 2), round(CL_PTS[i][1], 2)) for i in range(0, CL_N, 2)]
if PATH_POINTS[-1] != (round(CL_PTS[-1][0], 2), round(CL_PTS[-1][1], 2)):
    PATH_POINTS.append((round(CL_PTS[-1][0], 2), round(CL_PTS[-1][1], 2)))
# ---------------------------------------------------------------------------
# 배치 가능 타일 — "진짜 개인 물량막기"
#   · 밝은 배치 플랫폼('p') + 적 통로('.'): 통로 위에도 아군을 직접 세워 길을 막는다
#   · 단, 입구(스폰)와 코어(생명 건물) 타일에는 놓을 수 없다 (적이 나오고 들어가는 자리)
#   → 앞줄에 근점·탱커를 세워 길을 막고, 뒤 플랫폼에 시즈탱크·리버·하이템플러를 놓는 전략
# ---------------------------------------------------------------------------
PLACEABLE = {}
PLATFORM_ONLY = {}
for _y in range(GY):
    _row, _prow = [], []
    for _x in range(GX):
        _ch = LAYOUT[_y][_x]
        _dsp = math.hypot(_x + 0.5 - (SPAWN[0] + 0.5), _y + 0.5 - (SPAWN[1] + 0.5))
        _dex = math.hypot(_x + 0.5 - (EXIT[0] + 0.5), _y + 0.5 - (EXIT[1] + 0.5))
        # 입구 바로 앞(스폰 캠핑)·코어 바로 위는 배치 금지 → 적이 통로를 채우고 몰려온다
        _ok = (_ch in ('p', '.')) and _dsp >= 2.6 and _dex >= 1.6
        _row.append(1 if _ok else 0)
        _prow.append(1 if _ch == 'p' else 0)
    PLACEABLE[_y] = _row
    PLATFORM_ONLY[_y] = _prow

BUILDABLE = PLACEABLE
BUILDABLE_STR = "/".join("".join(str(v) for v in BUILDABLE[y]) for y in range(GY))


# 상점·뽑기 유닛은 '배치 가능 플랫폼 타일'(적 트랙이 아닌 곳)에만 놓는다
UNITABLE = PLACEABLE


def is_buildable(gx, gy):
    return 0 <= gx < GX and 0 <= gy < GY and PLACEABLE[gy][gx] == 1


def is_unitable(gx, gy):
    return is_buildable(gx, gy)


def is_path_tile(gx, gy):
    return (gx, gy) in PATH_SET


# ---------------------------------------------------------------------------
# 출구까지의 타일 거리장 — 아군이 생명 건물에 가장 가까운 적을 먼저 노리는 데 쓴다.
# (적의 실제 이동은 위 중심선(centerline)을 따른다.)
# ---------------------------------------------------------------------------
def _build_dist():
    dist = {EXIT: 0}
    q = deque([EXIT])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if is_walkable(nx, ny) and (nx, ny) not in dist:
                dist[(nx, ny)] = dist[(x, y)] + 1
                q.append((nx, ny))
    return dist


DIST = _build_dist()
MAX_DIST = max(DIST.values()) if DIST else 0


# ---------------------------------------------------------------------------
# 유닛 / 상점 / 몬스터 정의
# ----------------------------------------------------------------------------
MONSTERS = {
    # 초반
    "zergling":   dict(name="저글링", race="zerg", hp=30, speed=1.55, armor=0, air=False, leak=1, min=3, dps=8),
    "marine":     dict(name="마린", race="terran", hp=40, speed=1.45, armor=1, air=False, leak=1, min=3, dps=9),
    "zealot":     dict(name="질럿", race="protoss", hp=115, speed=1.15, armor=2, shield=30, air=False, leak=1, min=5, dps=12),
    "firebat":    dict(name="파이어뱃", race="terran", hp=70, speed=1.30, armor=1, air=False, leak=1, min=4, dps=14),
    "reaver":     dict(name="리버", race="protoss", hp=150, speed=0.95, armor=3, shield=40, air=False, leak=2, min=11, dps=20),
    # 초중반
    "hydralisk":  dict(name="히드라리스크", race="zerg", hp=62, speed=1.25, armor=0, air=False, leak=1, min=5, dps=11),
    "dragoon":    dict(name="드라군", race="protoss", hp=100, speed=1.10, armor=1, shield=50, air=False, leak=1, min=7, dps=15),
    "vulture":    dict(name="벌쳐", race="terran", hp=55, speed=2.20, armor=1, air=False, leak=1, min=4, dps=9),
    "scourge":    dict(name="스커지", race="zerg", hp=45, speed=2.30, armor=0, air=True, leak=1, min=7, dps=7),
    "mutalisk":   dict(name="뮤탈리스크", race="zerg", hp=85, speed=1.75, armor=0, air=True, leak=1, min=9, dps=12),
    # 중반
    "ghost":      dict(name="고스트", race="terran", hp=130, speed=1.35, armor=4, air=False, leak=1, min=12, dps=16),
    "darktemplar": dict(name="다크 템플러", race="protoss", hp=100, speed=1.45, armor=3, shield=30, air=False, leak=1, min=11, dps=18),
    "goliath":    dict(name="골리앗", race="terran", hp=240, speed=1.00, armor=4, air=False, leak=2, min=17, dps=20),
    "siegetank":  dict(name="시즈 탱크", race="terran", hp=300, speed=0.85, armor=5, air=False, leak=2, min=18, dps=26),
    "hightemplar": dict(name="하이 템플러", race="protoss", hp=90, speed=1.20, armor=2, shield=40, air=False, leak=2, min=11, dps=16),
    # 후반
    "ultralisk":  dict(name="울트라리스크", race="zerg", hp=400, speed=0.85, armor=4, air=False, leak=3, min=18, dps=34),
    "torrasque":  dict(name="토라스크", race="zerg", hp=1200, speed=0.78, armor=6, air=False, leak=4, min=34, boss=True, dps=80),
    "archon":     dict(name="아콘", race="protoss", hp=200, speed=1.00, armor=2, shield=90, air=False, leak=2, min=16, dps=26),
    "guardian":   dict(name="가디언", race="zerg", hp=260, speed=0.70, armor=4, air=True, leak=3, min=23, dps=22),
    "battlecruiser": dict(name="배틀크루저", race="terran", hp=1300, speed=0.78, armor=3, shield=200, air=True, leak=5, min=76, boss=True, dps=80),
    "hero_archon": dict(name="영웅 아콘", race="protoss", hp=9999, speed=0.62, armor=8, shield=1500, air=False, leak=10, min=320, boss=True, hero=True, dps=200),
}
MTYPES = list(MONSTERS.keys())
MIDX = {k: i for i, k in enumerate(MTYPES)}


# 유닛 상점 (미네랄로 구매 → 자유롭게 배치). style: single / splash / line / storm / scarab
# hp/armor = 아군 유닛 체력·방어력 — 통로 위에서 적의 진격을 직접 막는 '몸빵'의 근거.
# tier 1~3 = 일반, 4 = 영웅(뽑기 대박)
SHOP = [
    dict(key="zergling",    name="저글링",       cost=35,   dmg=10,   cd=0.65, range=2.6, air=False, splash=0.0, style="single", tier=1, hp=70,  armor=0, desc="값싼 근접 요원 · 빠른 연타"),
    dict(key="marine",      name="마린",         cost=45,   dmg=11,  cd=0.55, range=4.4, air=True,  splash=0.0, style="single", tier=1, hp=80,  armor=1, desc="지상/공중 사격 · 가성비 기본병"),
    dict(key="zealot",      name="질럿",         cost=70,   dmg=22,  cd=0.85, range=2.8, air=False, splash=0.0, style="single", tier=1, hp=180, armor=2, desc="근접 쌍수 블레이드 · 튼튼한 앞줄"),
    dict(key="firebat",     name="파이어뱃",     cost=105,  dmg=20,  cd=0.85, range=3.0, air=False, splash=1.1, style="splash", tier=1, hp=120, armor=1, desc="근접 화염 스플래시"),
    dict(key="vulture",     name="벌쳐",         cost=110,  dmg=18,  cd=0.50, range=4.0, air=False, splash=0.0, style="single", tier=2, hp=90,  armor=1, desc="초고속 연사 레이서"),
    dict(key="hydralisk",   name="히드라리스크", cost=140,  dmg=20,  cd=0.90, range=4.6, air=True,  splash=0.0, style="single", tier=2, hp=110, armor=1, desc="지상/공중 모두 사격"),
    dict(key="dragoon",     name="드라군",       cost=170,  dmg=34,  cd=1.10, range=5.0, air=True,  splash=0.0, style="single", tier=2, hp=200, armor=2, desc="사거리 긴 플라즈마 포"),
    dict(key="goliath",     name="골리앗",       cost=180,  dmg=24,  cd=0.60, range=4.6, air=True,  splash=0.0, style="single", tier=2, hp=260, armor=3, desc="공중 대응 기계 병기"),
    dict(key="ghost",       name="고스트",       cost=205,  dmg=48,  cd=1.25, range=6.2, air=True,  splash=0.0, style="single", tier=2, hp=90,  armor=1, desc="초장거리 저격"),
    dict(key="mutalisk",    name="뮤탈리스크",   cost=220,  dmg=18,  cd=0.70, range=4.0, air=True,  splash=0.8, style="splash", tier=2, hp=140, armor=1, desc="공중 연쇄 스플래시"),
    dict(key="darktemplar", name="다크 템플러",  cost=230,  dmg=60,  cd=0.80, range=3.0, air=False, splash=1.0, style="splash", tier=2, hp=130, armor=2, desc="근접 베기 · 소형 스플래시"),
    dict(key="hightemplar", name="하이 템플러",  cost=270,  dmg=42,  cd=1.80, range=6.0, air=True,  splash=2.3, style="storm", tier=2, hp=100, armor=1, desc="사이오닉 스톰 — 넓은 범위 마법"),
    dict(key="tank",        name="시즈 탱크",    cost=290,  dmg=68,  cd=2.00, range=7.0, air=False, splash=1.5, style="splash", tier=3, hp=320, armor=4, desc="초장거리 광역 포격 · 물량 학살"),
    dict(key="lurker",      name="러커",         cost=255,  dmg=40,  cd=1.30, range=4.6, air=False, splash=0.0, style="line", tier=3, hp=160, armor=2, desc="직선 관통 가시"),
    dict(key="reaver",      name="리버",         cost=340,  dmg=90,  cd=2.10, range=6.5, air=False, splash=2.0, style="scarab", tier=3, hp=260, armor=3, desc="스캐럽 강력 스플래시"),
    dict(key="archon",      name="아콘",         cost=350,  dmg=52,  cd=0.90, range=4.0, air=True,  splash=1.1, style="splash", tier=3, hp=260, armor=2, desc="플라즈마 광역"),
    dict(key="guardian",    name="가디언",       cost=400,  dmg=75,  cd=2.00, range=8.0, air=True,  splash=1.6, style="splash", tier=3, hp=240, armor=3, desc="초장거리 폭격"),
    dict(key="torrasque",   name="토라스크",     cost=420,  dmg=85,  cd=1.20, range=3.6, air=False, splash=1.4, style="splash", tier=3, hp=600, armor=5, desc="거대 울트라 — 근접 학살"),
    dict(key="rayner",      name="짐 레이너",    cost=560,  dmg=70,  cd=0.45, range=6.0, air=True,  splash=0.0, style="single", tier=4, hp=500, armor=4, desc="테란 영웅 — 초고속 저격"),
    dict(key="kerrigan",    name="케리건",       cost=660,  dmg=110, cd=0.70, range=5.0, air=True, splash=1.0, style="splash", tier=4, hp=550, armor=4, desc="저그 여왕 — 광역 사이오닉"),
    dict(key="battlecruiser", name="배틀크루저", cost=790,  dmg=120, cd=1.40, range=8.0, air=True, splash=1.8, style="splash", tier=4, hp=800, armor=5, desc="테란 제독함 — 대함 폭격"),
]
SIDX = {s["key"]: i for i, s in enumerate(SHOP)}
SHOP_TIERS = {t: [i for i, s in enumerate(SHOP) if s["tier"] == t] for t in (1, 2, 3, 4)}

BASE_HP = 1000.0         # 중앙 생명 건물(본진) 체력 — 0이 되면 패배
START_MIN = 500
START_CIV = 2            # 일꾼(라운드·킬 보상 + 패시브 수입 보조)
GAS_TO_MIN = 3          # 구(가스) 재화 → 미네랄 단일 재화 환산율 (옛 세이브 호환)
PASSIVE_INCOME = 5.5    # 미네랄 단일 패시브 수입/초
CIV_INCOME = 0.25        # 일꾼 1명당 추가 미네랄/초 (웨이브 중, 최대 30명분)
PREP_FIRST = 25.0
PREP_NEXT = 16.0
WAVE_MAX = 30
TICK = 0.05
SAVE_VERSION = 5         # v5: 통로 직접 배치·길막 전투·물량 스케일 개편 — 옛 세이브는 새 판(최고 기록 유지)
SPEED_SCALE = 1.6        # 통로 길이에 맞춘 적 이동속도 배율
SPAWN_INT_EARLY = 0.32   # 스테이지 1 스폰 간격(초)
SPAWN_INT_LATE = 0.055   # 후반 대물량 스폰 간격(초) — 250기가 화면에 가득 차도록
CIV_PER_KILLS = 14
ARMOR_STEP = 0.06        # 방어력 업글 1레벨당 생명 건물 피해 -6%
MAX_ARMOR_LV = 8
MAX_WEAPON_LV = 10
MAX_ADRENAL_LV = 8
MAX_CRIT_LV = 8          # 치명타 확률 업글 최대
MAX_LUCK_LV = 6          # 뽑기 확률 강화 업글 최대
GACHA_COST = {"unit": 90, "adv": 160, "hero": 250}
SURGE_DMG = 0.012        # 웨이브 n마다 적의 생명 건물 공격력 +1.2%
ALLY_DMG_GROWTH = 0.075   # 웨이브 n마다 적이 아군 유닛에게 주는 피해 +7%
BLOCK_R = 0.78           # 적을 멈춰 세우는 아군 유닛 근접 거리(타일)
MAX_ATTACKERS = 3        # 한 아군 유닛을 동시에 때릴 수 있는 적 수(좁은 통로의 앞줄)
ALLY_HEAL_ON_CLEAR = 0.28  # 웨이브 클리어 시 생존 유닛 최대 체력 28% 회복
MAX_UNITS = 140          # 배치 상한(플랫폼 78 + 통로 65)

RACES = ["zerg", "terran", "protoss"]
COLORS = 8

# ---------------------------------------------------------------------------
# 30스테이지 — 진짜 '물량' 스케일
#   · 1스테이지부터 40~60기, 중반 100~160기, 후반 200~250기가 한 화면에 쏟아진다
#   · 5스테이지마다 보스(elite = 거대 체력 + 큰 스프라이트) + 잡몹 물량
# ---------------------------------------------------------------------------
STAGES = {
    1:  dict(name="첫 침공", comp=[("zergling", 45)]),
    2:  dict(name="마린 분대", comp=[("zergling", 38), ("marine", 20)]),
    3:  dict(name="질럿 하강", comp=[("marine", 32), ("zealot", 14)]),
    4:  dict(name="화염 병력", comp=[("zealot", 26), ("firebat", 20), ("zergling", 30)]),
    5:  dict(name="리버 포격", comp=[("zergling", 44), ("marine", 22)], boss=("reaver", 1, 7.0, 1.7, 6)),
    6:  dict(name="히드라 무리", comp=[("hydralisk", 70), ("marine", 26)]),
    7:  dict(name="드라군 대형", comp=[("dragoon", 46), ("zealot", 40)]),
    8:  dict(name="벌쳐 기습", comp=[("vulture", 60), ("hydralisk", 42)]),
    9:  dict(name="공중 출현", comp=[("mutalisk", 46), ("scourge", 42)]),
    10: dict(name="울트라 돌격", comp=[("zergling", 72), ("marine", 26)], boss=("ultralisk", 1, 7.0, 1.9, 8)),
    11: dict(name="기계화 부대", comp=[("goliath", 44), ("vulture", 62)]),
    12: dict(name="뮤탈 떼", comp=[("mutalisk", 62), ("scourge", 52)]),
    13: dict(name="시즈 라인", comp=[("siegetank", 26), ("marine", 80)]),
    14: dict(name="화염 물결", comp=[("hydralisk", 92), ("firebat", 52)]),
    15: dict(name="아콘 강림", comp=[("zealot", 72), ("darktemplar", 26)], boss=("archon", 1, 7.0, 2.0, 14)),
    16: dict(name="혼성 군단", comp=[("dragoon", 62), ("reaver", 30), ("ghost", 26)]),
    17: dict(name="벌쳐 폭주", comp=[("vulture", 100), ("mutalisk", 52)]),
    18: dict(name="울트라 무리", comp=[("ultralisk", 32), ("zergling", 120)]),
    19: dict(name="혼성 대군", comp=[("dragoon", 72), ("reaver", 36), ("ghost", 30)]),
    20: dict(name="배틀크루저", comp=[("goliath", 44), ("ghost", 30), ("marine", 60)], boss=("battlecruiser", 1, 3.2, 1.9, 12)),
    21: dict(name="아콘 성전", comp=[("archon", 60), ("hightemplar", 50), ("zealot", 90)]),
    22: dict(name="울트라 무리", comp=[("ultralisk", 52), ("hydralisk", 120), ("zergling", 60)]),
    23: dict(name="가디언 폭격", comp=[("guardian", 60), ("mutalisk", 100), ("scourge", 70)]),
    24: dict(name="프로토스 총공세", comp=[("archon", 62), ("dragoon", 80), ("darktemplar", 42)]),
    25: dict(name="토라스크", comp=[("ultralisk", 40), ("zergling", 150)], boss=("torrasque", 1, 3.2, 1.8, 10)),
    26: dict(name="가디언 떼", comp=[("guardian", 70), ("scourge", 92), ("mutalisk", 82)]),
    27: dict(name="울트라·아콘", comp=[("ultralisk", 56), ("archon", 52), ("hydralisk", 100)]),
    28: dict(name="최후의 혼성", comp=[("reaver", 50), ("siegetank", 46), ("zealot", 100)]),
    29: dict(name="총력전", comp=[("archon", 80), ("ultralisk", 60), ("guardian", 60), ("torrasque", 2)]),
    30: dict(name="영웅 아콘", comp=[("ultralisk", 60), ("archon", 60), ("ghost", 50), ("battlecruiser", 5)],
             boss=("hero_archon", 1, 1.0, 2.2, 18), boss_final=True),
}


def stage_info(n):
    st = STAGES.get(n)
    if st:
        return dict(name=st["name"], mini=bool(st.get("mini")), boss=bool(st.get("boss") or st.get("boss_final")),
                    final=bool(st.get("boss_final")))
    return dict(name=f"무한 웨이브 {n}", mini=(n % 10 == 0), boss=(n % 10 == 0), final=False)


def _boss_def(n):
    """보스 정의 → [(key, 수량, 체력 배율, 스프라이트 배율, 방어력 보너스)]

    방어력 보너스가 큰 보스는 일반 사격(공격력 - 방어력)이 거의 통하지 않아,
    방어력을 무시하는 하이 템플러 사이오닉 스톰이 사실상 정답이 된다.
    """
    st = STAGES.get(n)
    if not st or not st.get("boss"):
        return []
    key, cnt, hp_mul, scale = st["boss"][:4]
    arm = int(st["boss"][4]) if len(st["boss"]) > 4 else 0
    return [(key, int(cnt), float(hp_mul), float(scale), arm)]


def _wave_def(n):
    """웨이브 구성 — 잡몹 물량 + 보스(있으면 뒤에 붙인다). [(key, 수량), ...]"""
    st = STAGES.get(n)
    if st:
        comp = [(k, max(1, int(c))) for k, c in st["comp"]]
    else:
        over = n - WAVE_MAX
        comp = [("ultralisk", 40 + over * 4), ("archon", 50 + over * 4),
                ("hydralisk", 90 + over * 6), ("mutalisk", 50 + over * 4)]
    for k, cnt, _hm, _sc, _ab in _boss_def(n):
        comp.append((k, cnt))
    return comp


def horde_mul(n):
    """(구) 스테이지 물량 배율 — 이제 수량은 STAGES 에 직접 적는다(호환용 1.0)."""
    return 1.0


def wave_scale(n):
    """스테이지별 적 개체 체력 배율 — 물량이 크게 늘었으므로 개체 성장은 완만하게."""
    late = 0.014 * max(0, n - 14) ** 2
    return 1.0 + 0.32 * (n - 1) + late


def stage_hp(n):
    """스테이지 총 체력(보스 체력 배율 포함)."""
    sc = wave_scale(n)
    total = 0.0
    for k, c in _wave_def(n):
        hp = MONSTERS[k]["hp"] + MONSTERS[k].get("shield", 0)
        total += hp * c * (min(sc, 5.0) if MONSTERS[k].get("boss") else sc)
    for k, c, hm, _sc, _ab in _boss_def(n):
        hp = MONSTERS[k]["hp"] + MONSTERS[k].get("shield", 0)
        total += hp * c * min(sc, 5.0) * (hm - 1.0)
    return total


# ----------------------------------------------------------------------------
# 세이브 검증
# ----------------------------------------------------------------------------
def _num(v, lo, hi, d=0):
    try:
        v = int(round(float(v)))
    except Exception:
        return d
    return max(lo, min(hi, v))


def normalize_save(save):
    if not isinstance(save, dict):
        return None
    try:
        stage = int(round(float(save.get("stage"))))
    except Exception:
        return None
    stage = max(1, min(999, stage))
    try:
        ver = int(save.get("v"))
    except Exception:
        ver = 0
    # 판 구조/밸런스가 바뀐 옛 세이브는 진행을 이어가지 않고 '새 판'으로 안전하게 시작한다.
    # (TOP10 최고 기록은 저장된 best 로 유지)
    if ver != SAVE_VERSION:
        return {
            "v": SAVE_VERSION, "stage": 1,
            "best": _num(save.get("best"), 0, 999, max(0, stage - 1)),
            "lives": int(BASE_HP), "minerals": START_MIN,
            "weapon": 0, "armor": 0, "adrenal": 0, "crit": 0, "luck": 0, "speed": 1,
            "civ": START_CIV, "kills": 0, "units": [],
        }
    units, useen = [], set()
    for row in (save.get("units") or [])[:MAX_UNITS]:
        if not isinstance(row, (list, tuple)) or len(row) < 3:
            continue
        key = str(row[0])
        if key not in SIDX:
            continue
        gx, gy = _num(row[1], 0, GX - 1, -1), _num(row[2], 0, GY - 1, -1)
        if not is_unitable(gx, gy) or (gx, gy) in useen:
            continue
        useen.add((gx, gy))
        try:
            hp = max(0.05, min(1.0, float(row[3]))) if len(row) > 3 else 1.0
        except Exception:
            hp = 1.0
        units.append([key, gx, gy, round(hp, 2)])
    return {
        "v": SAVE_VERSION,
        "stage": stage,
        "best": _num(save.get("best"), 0, 999, max(0, stage - 1)),
        "lives": _num(save.get("lives"), 1, int(BASE_HP), int(BASE_HP)),
        "minerals": _num(save.get("minerals"), 0, 99999, START_MIN) + int(_num(save.get("gas"), 0, 99999, 0) * GAS_TO_MIN),
        "weapon": _num(save.get("weapon"), 0, MAX_WEAPON_LV, 0),
        "armor": _num(save.get("armor"), 0, MAX_ARMOR_LV, 0),
        "adrenal": _num(save.get("adrenal"), 0, MAX_ADRENAL_LV, 0),
        "crit": _num(save.get("crit"), 0, MAX_CRIT_LV, 0),
        "luck": _num(save.get("luck"), 0, MAX_LUCK_LV, 0),
        "speed": _num(save.get("speed"), 1, 3, 1),
        "civ": _num(save.get("civ"), 0, 999, START_CIV),
        "kills": _num(save.get("kills"), 0, 10 ** 7, 0),
        "units": units,
    }


# ----------------------------------------------------------------------------
# SQLite 랭킹
# ----------------------------------------------------------------------------
class Board:
    def __init__(self, path="sunken.db"):
        self.path = path
        self.lock = threading.Lock()
        self.conn = None
        self._connect()

    def _connect(self):
        try:
            self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=5)
            self.conn.execute("PRAGMA journal_mode=WAL")
        except Exception:
            self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS players ("
            " token TEXT PRIMARY KEY, nick TEXT NOT NULL, best INTEGER DEFAULT 0,"
            " stage INTEGER DEFAULT 0, kills INTEGER DEFAULT 0, updated REAL)")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS clears ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT, nick TEXT, stage INTEGER, ts REAL)")
        self.conn.commit()

    def upsert(self, token, nick, best, stage, kills):
        with self.lock:
            try:
                row = self.conn.execute("SELECT best, kills FROM players WHERE token=?", (token,)).fetchone()
                if row:
                    nb = max(int(row[0] or 0), int(best))
                    nk = max(int(row[1] or 0), int(kills))
                    self.conn.execute(
                        "UPDATE players SET nick=?, best=?, stage=?, kills=?, updated=? WHERE token=?",
                        (nick, nb, int(stage), nk, time.time(), token))
                else:
                    self.conn.execute(
                        "INSERT INTO players (token, nick, best, stage, kills, updated) VALUES (?,?,?,?,?,?)",
                        (token, nick, int(best), int(stage), int(kills), time.time()))
                self.conn.commit()
            except Exception:
                pass

    def record_clear(self, token, nick, stage):
        with self.lock:
            try:
                self.conn.execute("INSERT INTO clears (token, nick, stage, ts) VALUES (?,?,?,?)",
                                  (token, nick, int(stage), time.time()))
                self.conn.commit()
            except Exception:
                pass

    def top(self, n=10):
        with self.lock:
            try:
                cur = self.conn.execute(
                    "SELECT nick, best, stage, kills FROM players WHERE best > 0 "
                    "ORDER BY best DESC, stage DESC, kills DESC LIMIT ?", (n,))
                return [dict(n=r[0], b=int(r[1] or 0), s=int(r[2] or 0), k=int(r[3] or 0)) for r in cur.fetchall()]
            except Exception:
                return []

    def best_of(self, token):
        with self.lock:
            try:
                r = self.conn.execute("SELECT best FROM players WHERE token=?", (token,)).fetchone()
                return int(r[0] or 0) if r else 0
            except Exception:
                return 0


# ----------------------------------------------------------------------------
# 타워 / 상점 유닛 / 몬스터
# ----------------------------------------------------------------------------
class Ally:
    """뽑기/상점으로 배치한 아군 유닛.

    플랫폼 타일은 물론 **적 통로 위에도** 설 수 있으며, 통로 위에 선 유닛은 체력·방어력으로
    적의 진격을 직접 가로막는다(길막·몸빵). HP가 0이 되면 사망 모션과 함께 제거된다.
    """
    __slots__ = ("id", "key", "x", "y", "cd", "aim", "kills", "hp", "maxhp", "armor", "hit")

    def __init__(self, uid, key, x, y, hp_ratio=1.0):
        spec = SHOP[SIDX[key]]
        self.id = uid
        self.key = key
        self.x = x
        self.y = y
        self.cd = 0.0
        self.aim = 0.0
        self.kills = 0
        self.maxhp = float(spec.get("hp", 80))
        self.hp = self.maxhp * max(0.05, min(1.0, hp_ratio))
        self.armor = float(spec.get("armor", 0))
        self.hit = 0.0            # 최근 피격 표시(클라이언트 붉은 깜빡임)


# 3칸 통로를 고르게 채우는 좌우 오프셋 슬롯(타일) — 스폰 순서대로 교차 배정
LANE_SLOTS = (-0.78, 0.78, -0.39, 0.39, 0.0)


class Monster:
    __slots__ = ("id", "ti", "hp", "maxhp", "shield", "maxshield", "speed",
                 "x", "y", "dirx", "diry", "s", "lane", "lane_t", "dmg", "att",
                 "adps", "sc", "elite", "tgt", "arm_bonus")

    def __init__(self, mid, ti, wave, pos=None, elite_mul=1.0, scale=1.0, arm_bonus=0):
        self.id = mid
        self.ti = ti
        spec = MONSTERS[MTYPES[ti]]
        sc = wave_scale(wave)
        if spec.get("boss"):
            # 보스는 기본 체력이 이미 크므로 체력 배율을 완만하게 키운다
            sc = min(sc, 5.0)
        self.elite = 1 if (elite_mul != 1.0 or scale != 1.0) else 0
        self.arm_bonus = int(arm_bonus)      # 고방어 보스 — 일반 공격은 거의 통하지 않는다
        self.sc = float(scale)          # 스프라이트 배율(보스는 크게 그린다)
        self.maxhp = spec["hp"] * sc * float(elite_mul)
        self.hp = self.maxhp
        self.maxshield = spec.get("shield", 0) * sc * float(elite_mul)
        self.shield = self.maxshield
        self.speed = spec["speed"] * SPEED_SCALE * random.uniform(0.92, 1.08) * (0.9 if self.elite else 1.0)
        # 생명 건물 공격력(초당): leak 등급 + 웨이브 스테이지 계수
        self.dmg = (1.0 + 2.5 * spec["leak"]) * (1.0 + SURGE_DMG * max(0, wave - 1)) * (2.0 if self.elite else 1.0)
        # 아군 유닛에게 주는 피해(초당) — 통로를 막은 유닛을 갉아먹는 힘
        self.adps = float(spec.get("dps", 10)) * (1.0 + ALLY_DMG_GROWTH * max(0, wave - 1)) * float(elite_mul) ** 0.5
        # 입구 통로 폭 전체에 흩어져 스폰 — 통로 중앙선 위 진행거리(s) + 좌우 오프셋(lane).
        # 5개 레인 슬롯을 교차 배정해 3칸 통로를 한쪽 벽에 붙지 않고 고르게 채운다.
        self.s = random.uniform(0.15, 2.10)
        lane0 = LANE_SLOTS[mid % len(LANE_SLOTS)] + random.uniform(-0.07, 0.07)
        self.lane = max(-CL_OFFSET_MAX, min(CL_OFFSET_MAX, lane0))
        self.lane_t = self.lane
        self.x, self.y, self.dirx, self.diry = centerline_sample(self.s, self.lane)
        if pos is not None:                       # (테스트 호환) 명시 좌표가 오면 그대로 둔다
            self.x, self.y = pos
        self.att = 0                              # 0=행군 / 1=생명 건물 공격 / 2=아군 유닛 공격
        self.tgt = 0                              # 공격 중인 아군 유닛 id


# ----------------------------------------------------------------------------
# 세션 — 개인 물량막기
#   · 맵 중앙 '생명 건물'(hp/lives)이 적에게 공격당한다. 0이 되면 패배.
#   · 유닛은 뽑기/상점으로 사서 적 트랙이 아닌 밝은 플랫폼 타일에 배치.
#   · 정비 후 [▶ STAGE N 시작]으로 웨이브 출발. 30라운드 최종 보스까지.
# ----------------------------------------------------------------------------
class Session:
    def __init__(self, sid, nick, race, color, token, board=None):
        self.id = sid
        self.token = token
        self.nick = (nick or "플레이어")[:12]
        self.race = race if race in RACES else "terran"
        self.color = int(color) % COLORS
        self.board = board
        self.conn = None
        self.last_seen = time.time()
        self.best_stage = 0
        self.games = 0
        self.reset()

    # -- 상태 -----------------------------------------------------------
    def reset(self):
        self.lives = BASE_HP              # 중앙 생명 건물 HP (0이 되면 패배)
        self.max_lives = BASE_HP
        self.minerals = float(START_MIN)
        self.civ = START_CIV              # 일꾼
        self.kills = 0
        self.kills_to_civ = 0
        self.stage = 0
        self.alive = False
        self.started = False
        self.units = {}
        self.weapon = 0
        self.armor_lv = 0
        self.adrenal = 0
        self.crit = 0                     # 치명타 확률 업글
        self.luck = 0                     # 뽑기 확률 강화 업글
        self.speed = 1                    # 1x / 2x / 3x 배속
        self.push_cd = 0.0                # [강제 이동/정리] 쿨다운
        self.queue = []
        self.monsters = []
        self.bosses = []
        self.spawn_t = 0.0
        self.spawn_interval = 0.7
        self.tower_ver = 0                # 유닛/상태 변경 버전 (클라이언트 갱신용)
        self.prep = PREP_FIRST
        self.wave_active = False
        self.over = False
        self.victory = False
        self.dead_at = None
        self.last_unit_id = 0
        self.char_seq = 0
        self.events = []
        self.ev_seq = 0
        self.cleared = 0
        self.path = list(PATH_POINTS)     # 고정 소용돌이 트랙 (타워 없음 → 안 변한다)
        self.path_ver = 1
        self.auto_start = False           # 기본: 수동 시작(정비 대기)
        self.ready = False                # 정비 완료 — 플레이어의 시작 명령을 기다리는 상태
        self.hit_acc = 0.0                # 생명 건물 누적 피격(이벤트 집계용)
        self.hit_emit_t = 0.0
        self.blocked_n = 0                # 지금 길을 막고 교전 중인 적 수(UI 표시용)

    def start(self, stage=1):
        self.reset()
        self.started = True
        self.alive = True
        self.stage = max(0, int(stage) - 1)
        self.prep = PREP_FIRST if stage <= 1 else PREP_NEXT
        self.wave_active = False
        self.ready = True
        self.games += 1
        self.emit({"k": "start", "stage": stage, "max": WAVE_MAX})

    def begin_stage(self):
        """플레이어가 [스테이지 시작]을 눌렀을 때 다음 웨이브를 시작한다."""
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "이미 웨이브가 진행 중입니다"
        self.ready = False
        self.prep = PREP_NEXT
        self.next_stage()
        return None

    def next_wave_info(self):
        """정비 시간에 입구에 미리 보여줄 다음 스테이지 정보(대표 적·수량·배지)."""
        n = max(1, min(WAVE_MAX, (self.stage + 1) if self.started else 1))
        comp = _wave_def(n)
        bosses = _boss_def(n)
        total = sum(c for _k, c in comp)
        # 대표 적: 보스 > 가장 많이 나오는 적 > 첫 번째
        if bosses:
            rep_key, rep_cnt = bosses[0][0], bosses[0][1]
            boss_flag = 1
        else:
            rep_key, rep_cnt = max(comp, key=lambda q: q[1])
            boss_flag = 0
        spec = MONSTERS[rep_key]
        info = stage_info(n)
        return {
            "n": n, "key": rep_key, "ti": MIDX[rep_key], "name": spec["name"],
            "cnt": int(rep_cnt), "total": int(total),
            "boss": boss_flag, "air": 1 if spec.get("air") else 0,
            "mini": 1 if info["mini"] else 0, "final": 1 if info.get("final") else 0,
            "sname": info["name"],
            "comp": [f"{MONSTERS[k]['name']} x{c}" for k, c in comp],
        }

    def emit(self, ev):
        self.ev_seq += 1
        ev["s"] = self.ev_seq
        self.events.append(ev)
        if len(self.events) > 300:
            del self.events[:150]

    # -- 자원 -----------------------------------------------------------
    def can_pay(self, m):
        return self.minerals >= m

    def pay(self, m):
        self.minerals -= m

    def add_res(self, m):
        self.minerals += m

    def next_unit_id(self):
        self.last_unit_id += 1
        return self.last_unit_id

    # -- 유닛 배치 ------------------------------------------------------
    def unit_at(self, gx, gy):
        for u in self.units.values():
            if abs(u.x - (gx + 0.5)) < 0.1 and abs(u.y - (gy + 0.5)) < 0.1:
                return u
        return None

    def _place_err(self, gx, gy):
        if (gx, gy) in ((SPAWN[0], SPAWN[1]), (EXIT[0], EXIT[1])):
            return "입구·코어 바로 위에는 배치할 수 없습니다"
        if not is_unitable(gx, gy):
            return "여기에는 배치할 수 없습니다 — 통로나 밝은 플랫폼 타일을 고르세요"
        if self.unit_at(gx, gy):
            return "이미 유닛이 있습니다"
        return None

    def summon(self, key, gx, gy):
        """미네랄로 상점 유닛 구매·배치 (통로 위 배치 = 길막)."""
        if key not in SIDX:
            return "그 유닛은 살 수 없습니다"
        spec = SHOP[SIDX[key]]
        err = self._place_err(gx, gy)
        if err:
            return err
        if len(self.units) >= MAX_UNITS:
            return "유닛이 너무 많습니다 (최대 %d)" % MAX_UNITS
        cost = spec["cost"]
        if not self.can_pay(cost):
            return "미네랄이 부족합니다"
        self.pay(cost)
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5)
        self.units[u.id] = u
        self.tower_ver += 1
        return None

    def move_unit(self, uid, gx, gy):
        """선택한 아군 유닛을 빈 타일(통로 포함)로 재배치 — 앞줄로 올려 길을 막을 수 있다."""
        u = self.units.get(uid)
        if not u:
            return "유닛을 선택하세요"
        old = (int(round(u.x - 0.5)), int(round(u.y - 0.5)))
        if (gx, gy) == old:
            return None
        err = self._place_err(gx, gy)
        if err:
            return err
        u.x, u.y = gx + 0.5, gy + 0.5
        self.tower_ver += 1
        return None

    def free_unit_tiles(self, near=None, limit=24, platform_only=False):
        """비어 있는 배치 가능 타일 (near가 있으면 그 점에서 가까운 순)."""
        taken_u = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in self.units.values()}
        mask = PLATFORM_ONLY if platform_only else PLACEABLE
        out = []
        for gy in range(GY):
            for gx in range(GX):
                if mask[gy][gx] != 1 or (gx, gy) in taken_u:
                    continue
                d = 0.0 if near is None else (gx + 0.5 - near[0]) ** 2 + (gy + 0.5 - near[1]) ** 2
                out.append((d, gx, gy))
        out.sort()
        return [(gx, gy) for _d, gx, gy in out[:limit]]

    def spawn_unit_random(self, key):
        """뽑기로 얻은 유닛을 트랙 근처 빈 플랫폼 타일에 자동 배치.

        앞줄(통로)은 플레이어가 직접 세우는 자리로 남겨 두고, 뽑기 유닛은 플랫폼에 놓는다.
        플랫폼이 다 차면 통로 빈 칸에라도 놓는다.
        """
        if not self.path:
            return None
        taken = [(u.x, u.y) for u in self.units.values()]
        best = None
        for _ in range(10):
            px, py = random.choice(self.path)
            tiles = self.free_unit_tiles((px, py), 4, platform_only=True)
            if not tiles:
                continue
            gx, gy = tiles[0]
            cx, cy = gx + 0.5, gy + 0.5
            dmin = min([(cx - tx) ** 2 + (cy - ty) ** 2 for tx, ty in taken] or [999.0])
            if best is None or dmin > best[0] + 1e-9:
                best = (dmin, gx, gy)
        if best is None:
            tiles = self.free_unit_tiles(None, 8) or self.free_unit_tiles(None, 8, platform_only=True)
            if not tiles:
                return None
            gx, gy = random.choice(tiles)
        else:
            gx, gy = best[1], best[2]
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5)
        self.units[u.id] = u
        self.tower_ver += 1
        return u

    # 뽑기 등급 임계값 — luck(뽑기 확률 강화) 업글이 r 을 끌어올려 상위 등급 확률을 높인다
    GACHA_TH = {
        "unit": ((1, 0.58), (2, 0.88), (3, 0.985), (4, 1.01)),
        "adv": ((1, 0.12), (2, 0.62), (3, 0.97), (4, 1.01)),
        "hero": ((2, 0.30), (3, 0.58), (4, 1.01)),
    }

    def ally_regen(self):
        """아군 자동 수리(메딕) 초당 최대 체력 회복 비율 — 방어력 업글과 시너지."""
        return 0.004 + 0.0018 * self.armor_lv

    def crit_chance(self):
        return min(0.45, 0.05 + 0.035 * self.crit)

    def gacha_tier(self, kind, r):
        """r(0~1) → 등급. luck 업글 1레벨당 r 을 +3% 밀어 상위 등급이 잘 나온다."""
        r = min(1.0, r + 0.03 * self.luck)
        for tier, th in self.GACHA_TH.get(kind, self.GACHA_TH["unit"]):
            if r < th:
                return tier
        return 4

    def gacha(self, kind="unit"):
        """유닛 랜덤 뽑기(메인) — 일반(90) / 고급(160) / 영웅(250). 1회 = 무조건 1마리."""
        if kind not in GACHA_COST:
            kind = "unit"
        cm = GACHA_COST[kind]
        label = {"unit": "일반", "adv": "고급", "hero": "영웅"}.get(kind, "일반")
        if not self.can_pay(cm):
            return "미네랄이 부족합니다 (%s 뽑기 %d)" % (label, cm)
        if len(self.units) >= MAX_UNITS:
            return "유닛이 너무 많습니다 (최대 %d) — 중복 정리로 자리를 비우세요" % MAX_UNITS
        self.pay(cm)
        # 1번 뽑기 = 항상 유닛 1마리. 등급(티어) 확률만 뽑기 종류별로 다르다.
        tier = self.gacha_tier(kind, random.random())
        si = random.choice(SHOP_TIERS[tier])
        u = self.spawn_unit_random(SHOP[si]["key"])
        if u is None:
            self.minerals += cm
            return "배치할 빈 타일이 없습니다"
        name = SHOP[si]["name"]
        res = dict(kind="hero" if tier == 4 else ("rare" if tier == 3 else "unit"),
                   text=f"미네랄 {cm} → {name}!", units=[name], n=1, tier=tier)
        self.emit({"k": "gacha", "res": res})
        self.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": si})
        return None

    def remove_unit(self, uid):
        if uid in self.units:
            del self.units[uid]
            self.tower_ver += 1
            return None
        return "유닛을 선택하세요"

    def dedupe(self, key=None, keep=2):
        """같은 유닛 중복 정리 — key(없으면 전체)별로 keep 기만 남기고 나머지를 60% 환급 판매."""
        keep = max(0, min(20, int(keep)))
        groups = {}
        for u in sorted(self.units.values(), key=lambda q: q.id):
            groups.setdefault(u.key, []).append(u)
        sold, refund = 0, 0
        for k, lst in groups.items():
            if key and k != key:
                continue
            for u in lst[keep:]:
                refund += int(SHOP[SIDX[k]]["cost"] * 0.6)
                self.emit({"k": "sell", "x": round(u.x, 2), "y": round(u.y, 2), "ty": -1,
                           "m": int(SHOP[SIDX[k]]["cost"] * 0.6)})
                self.units.pop(u.id, None)
                sold += 1
        if sold:
            self.add_res(refund)
            self.tower_ver += 1
            self.emit({"k": "dedupe", "n": sold, "m": refund})
        return dict(sold=sold, refund=refund)

    # -- [강제 이동/정리] — 뭉친 적을 통로 위로 강제로 펼친다 -----------------
    def force_push(self):
        """적이 한 지점에 뭉쳐 끼는 것을 풀어 통로 위로 다시 펼치는 관리 버튼."""
        if self.push_cd > 0:
            return "정리 쿨다운 %.1fs" % self.push_cd
        if not self.monsters and not self.queue:
            return "정리할 적이 없습니다"
        self.push_cd = 4.0
        ms = sorted(self.monsters, key=lambda m: -m.s)
        if ms:
            front = max(0.2, ms[0].s)
            # 뒤에서부터 최소 간격 0.55타일을 지키도록 밀어내고, 좌우 레인도 고르게 재배치
            for i, m in enumerate(ms):
                want = front - i * 0.55
                if m.s > want:
                    m.s = max(0.15, want)
                m.lane_t = LANE_SLOTS[(m.id + i) % len(LANE_SLOTS)]
                m.att = 0
                m.tgt = 0
                px, py, tx, ty = centerline_sample(m.s, m.lane)
                m.x, m.y, m.dirx, m.diry = px, py, tx, ty
        self.emit({"k": "push", "n": len(ms)})
        return None

    # -- 업그레이드 (공격력 / 방어력 / 공속 / 치명타 / 뽑기 확률) --------------
    UPG_MAX = {"weapon": MAX_WEAPON_LV, "armor": MAX_ARMOR_LV, "adrenal": MAX_ADRENAL_LV,
               "crit": MAX_CRIT_LV, "luck": MAX_LUCK_LV}

    def up_lv(self, kind):
        return {"weapon": self.weapon, "armor": self.armor_lv, "adrenal": self.adrenal,
                "crit": self.crit, "luck": self.luck}.get(kind, 0)

    def up_cost(self, kind):
        lv = self.up_lv(kind)
        base = {"weapon": (100, 65), "armor": (110, 70), "adrenal": (120, 80),
                "crit": (140, 95), "luck": (180, 120)}.get(kind)
        if not base:
            return 0
        return base[0] + base[1] * lv

    def global_up(self, kind):
        mx = self.UPG_MAX.get(kind)
        if mx is None:
            return "알 수 없는 업그레이드"
        label = {"weapon": "공격력", "armor": "방어력", "adrenal": "공격 속도",
                 "crit": "치명타 확률", "luck": "뽑기 확률"}[kind]
        lv = self.up_lv(kind)
        if lv >= mx:
            return "%s 업그레이드가 최대입니다" % label
        m = self.up_cost(kind)
        if self.minerals < m:
            return "미네랄이 부족합니다"
        self.minerals -= m
        if kind == "weapon":
            self.weapon += 1
        elif kind == "armor":
            self.armor_lv += 1
        elif kind == "adrenal":
            self.adrenal += 1
        elif kind == "crit":
            self.crit += 1
        else:
            self.luck += 1
        self.tower_ver += 1
        self.emit({"k": "upg", "x": EXIT[0] + 0.5, "y": EXIT[1] + 0.5, "kind": kind})
        return None

    def weapon_mult(self):
        return 1.0 + 0.12 * self.weapon

    def cd_mult(self):
        return max(0.45, 1.0 - 0.07 * self.adrenal)

    def base_damage_mult(self):
        """방어력 업글: 생명 건물이 받는 피해 감소."""
        return max(0.4, 1.0 - ARMOR_STEP * self.armor_lv)

    # -- 세이브 ---------------------------------------------------------
    def save_state(self):
        st = self.stage if self.wave_active or self.stage > 0 else 1
        return {
            "v": SAVE_VERSION,
            "stage": max(1, min(WAVE_MAX, int(st))),
            "best": int(max(self.best_stage, self.cleared)),
            "lives": int(max(1, round(self.lives))),
            "minerals": int(self.minerals),
            "weapon": int(self.weapon),
            "armor": int(self.armor_lv),
            "adrenal": int(self.adrenal),
            "crit": int(self.crit),
            "luck": int(self.luck),
            "speed": int(self.speed),
            "civ": int(self.civ),
            "kills": int(self.kills),
            "nick": self.nick,
            "color": self.color,
            "units": [[u.key, int(u.x - 0.5), int(u.y - 0.5), round(u.hp / max(1.0, u.maxhp), 2)]
                      for u in sorted(self.units.values(), key=lambda q: q.id)],
        }

    def load_save(self, norm):
        if not norm:
            return False
        self.lives = float(norm["lives"])
        self.max_lives = BASE_HP
        self.minerals = float(norm["minerals"])
        self.weapon = norm["weapon"]
        self.armor_lv = norm.get("armor", 0)
        self.adrenal = norm["adrenal"]
        self.crit = norm.get("crit", 0)
        self.luck = norm.get("luck", 0)
        self.speed = max(1, min(3, int(norm.get("speed", 1))))
        self.civ = norm.get("civ", START_CIV)
        self.kills = norm["kills"]
        self.best_stage = max(self.best_stage, norm["best"])
        self.cleared = max(self.cleared, norm["best"])
        self.units = {}
        self.last_unit_id = 0
        for row in norm.get("units", []):
            key, gx, gy = row[0], row[1], row[2]
            hp_ratio = row[3] if len(row) > 3 else 1.0
            if self.unit_at(gx, gy):
                continue
            u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5, hp_ratio)
            self.units[u.id] = u
        self.tower_ver += 1
        self.path = list(PATH_POINTS)
        return True

    # -- 네트워크 -------------------------------------------------------
    def net(self):
        return {
            "i": self.id, "n": self.nick, "r": self.race, "c": self.color,
            "l": round(self.lives, 1), "lm": self.max_lives, "k": self.kills,
            "m": int(self.minerals),
            "civ": int(self.civ), "wv": self.stage, "bw": max(self.best_stage, self.cleared),
            "al": 1 if self.alive else 0, "st": 1 if self.started else 0,
            "wp": self.weapon, "ar": self.armor_lv, "ad": self.adrenal,
            "cr": self.crit, "lk": self.luck, "sp": self.speed,
            "tv": self.tower_ver,
            "rem": len(self.queue) + len(self.monsters),
            "blk": self.blocked_n,
            "ov": 1 if self.over else 0, "vic": 1 if self.victory else 0,
            "au": 1 if self.auto_start else 0, "rdy": 1 if self.ready and not self.wave_active else 0,
            "pc": round(self.push_cd, 1),
            "un": [[u.id, SIDX[u.key], round(u.x, 2), round(u.y, 2), u.kills,
                    round(max(0.0, u.hp) / max(1.0, u.maxhp), 2)] for u in self.units.values()],
            "mo": [[m.id, m.ti, round(m.x, 1), round(m.y, 1),
                    round(max(0.0, m.hp + m.shield) / (m.maxhp + m.maxshield), 2), m.att]
                   + ([round(m.sc, 2)] if m.elite else [])
                   for m in self.monsters],
        }

    # -- 진행 -----------------------------------------------------------
    def spawn_interval_for(self, n):
        return max(SPAWN_INT_LATE, SPAWN_INT_EARLY - 0.0088 * max(0, n - 1))

    def next_stage(self):
        self.stage += 1
        self.wave_active = True
        comp = _wave_def(self.stage)
        bosses = _boss_def(self.stage)
        q, bq = [], []
        for key, cnt in comp:
            target = bq if MONSTERS[key].get("boss") else q
            for _ in range(cnt):
                target.append(key)
        random.shuffle(q)
        q.extend(bq)
        self.queue = q
        self.bosses = list(bosses)
        self.spawn_t = 0.0
        self.spawn_interval = self.spawn_interval_for(self.stage)
        self.push_cd = 0.0
        info = stage_info(self.stage)
        boss_names = [MONSTERS[b[0]]["name"] for b in bosses] + \
                     [k for k, _c in comp if MONSTERS[k].get("boss")]
        self.hit_acc = 0.0
        self.hit_emit_t = 0.0
        self.emit({"k": "wave", "n": self.stage, "max": WAVE_MAX, "boss": bool(info["boss"]),
                   "mini": info["mini"], "final": info["final"], "name": info["name"],
                   "bosses": boss_names, "count": len(self.queue),
                   "comp": [f"{MONSTERS[k]['name']} x{c}" for k, c in comp]})

    # -- 전투 보조: 공간 해시(그리드) -------------------------------------
    def _ally_grid(self, cell=1.0):
        """아군 유닛 공간 해시 — 적이 '사거리 안의 아군'을 O(1)에 찾는다."""
        g = {}
        for u in self.units.values():
            k = (int(u.x // cell), int(u.y // cell))
            lst = g.get(k)
            if lst is None:
                g[k] = [u]
            else:
                lst.append(u)
        return g, cell

    def _monster_grid(self, cell=2.0):
        """적 공간 해시 — 아군 유닛이 사거리 안의 적만 골라 본다(수백 기에서도 선형)."""
        g = {}
        for m in self.monsters:
            if m.hp <= 0:
                continue
            k = (int(m.x // cell), int(m.y // cell))
            lst = g.get(k)
            if lst is None:
                g[k] = [m]
            else:
                lst.append(m)
        return g, cell

    @staticmethod
    def _near(grid, cell, x, y, rng):
        """그리드에서 (x,y) 반경 rng 안의 후보들(정확 거리는 호출부에서 확인)."""
        g = grid
        x0, x1 = int((x - rng) // cell), int((x + rng) // cell)
        y0, y1 = int((y - rng) // cell), int((y + rng) // cell)
        for cx in range(x0, x1 + 1):
            for cy in range(y0, y1 + 1):
                lst = g.get((cx, cy))
                if lst:
                    yield from lst

    def _blocker_for(self, m, agrid, rng):
        """진행 방향 앞쪽 근접 거리에 있는 아군 유닛(길막) — 없으면 None."""
        best, bd = None, rng * rng
        for u in self._near(agrid, 1.0, m.x, m.y, rng):
            dx, dy = u.x - m.x, u.y - m.y
            if dx * m.dirx + dy * m.diry < -0.45:      # 이미 지나친 뒤쪽 유닛은 무시
                continue
            d2 = dx * dx + dy * dy
            if d2 <= bd:
                bd, best = d2, u
        return best

    def tick(self, dt, game=None):
        """배속(1x/2x/3x) 지원 — 배속만큼 같은 dt 를 여러 번 나눠 돌린다."""
        for _ in range(max(1, min(3, int(self.speed or 1)))):
            self._tick_once(dt, game)

    def _tick_once(self, dt, game=None):
        if not self.started or self.over or not self.alive:
            return
        if self.push_cd > 0:
            self.push_cd = max(0.0, self.push_cd - dt)
        # 정비 대기 중에는 패시브 수입을 줄인다 (무한 대기로 자원 파밍 방지)
        if self.wave_active:
            self.add_res((PASSIVE_INCOME + CIV_INCOME * min(self.civ, 30)) * dt)
        else:
            self.add_res((PASSIVE_INCOME + CIV_INCOME * min(self.civ, 30)) * 0.15 * dt)
        if not self.wave_active and self.auto_start:
            self.prep -= dt
            if self.prep <= 0:
                self.next_stage()
        elif not self.wave_active:
            # 수동 시작 모드: 정비 대기. begin_stage() 명령을 기다린다
            self.prep = max(self.prep, 0.0)
        # ---- 적 스폰 (한 틱에 여러 기도 가능 — 대물량) ----
        if self.queue:
            self.spawn_t -= dt
            guard = 0
            while self.queue and self.spawn_t <= 0 and guard < 8:
                guard += 1
                key = self.queue.pop(0)
                self.spawn_t += self.spawn_interval
                elite = None
                for bkey, _bc, hm, sc, ab in getattr(self, "bosses", []) or []:
                    if bkey == key:
                        elite = (hm, sc, ab)
                        break
                m = Monster(self.char_seq, MIDX[key], max(1, self.stage),
                            elite_mul=(elite[0] if elite else 1.0),
                            scale=(elite[1] if elite else 1.0),
                            arm_bonus=(elite[2] if elite else 0))
                self.char_seq += 1
                self.monsters.append(m)
            if self.spawn_t < self.spawn_interval:
                self.spawn_t = max(self.spawn_t, 0.0)
        base_mul = self.base_damage_mult()
        agrid, acell = self._ally_grid(1.0)
        # ---- 적 이동: 통로 중앙선(centerline)을 따라 폭 전체를 채우며 행군 ----
        #  · 진행거리 s 를 중심선 위로 전진(좌우 오프셋 lane 은 중심선의 수직 방향)
        #  · 통로 위에 선 아군 유닛(길막)을 만나면 멈춰 서서 그 유닛을 공격한다
        #  · 앞 적과의 간격(0.46타일)을 지켜 줄줄이 늘어선 채 통로를 가득 채운다
        stop_s = CL_LEN - 0.55
        lane_buckets = {}
        for m in self.monsters:
            lane_buckets.setdefault(int(m.s / 0.9), []).append(m)
        blocked = 0
        dead_allies = []
        atk_n = {}
        for m in sorted(self.monsters, key=lambda q: -q.s):
            spec = MONSTERS[MTYPES[m.ti]]
            if m.s >= stop_s:
                # 생명 건물 앞에 도달 — 제자리에서 지속 공격
                m.att = 1
                m.s = stop_s
                px, py, tx, ty = centerline_sample(m.s, m.lane * 0.82)
                m.x, m.y = px, py
                m.dirx, m.diry = tx, ty
                inc = m.dmg * base_mul * dt
                self.lives = max(0.0, self.lives - inc)
                self.hit_acc += inc
                continue
            # --- 길막: 앞쪽 근접 거리에 아군 유닛이 있으면 멈춰 서서 공격 ---
            blocker = None
            if not spec["air"]:
                blocker = self._blocker_for(m, agrid, BLOCK_R)
            if blocker is not None:
                blocked += 1
                m.tgt = blocker.id
                m.att = 2
                # 좁은 통로라 앞줄의 몇 기만 동시에 때릴 수 있다 (뒤는 순서를 기다린다)
                cnt = atk_n.get(blocker.id, 0)
                if cnt < MAX_ATTACKERS:
                    atk_n[blocker.id] = cnt + 1
                    # 방어력 업그레이드(아군 전체) + 유닛 자체 방어력이 적 피해를 확실히 깎는다
                    eff = max(m.adps * 0.20, m.adps - (blocker.armor * 2.0 + self.armor_lv * 2.4))
                    blocker.hp -= eff * dt
                    blocker.hit = 0.16
                    if blocker.hp <= 0:
                        dead_allies.append((blocker, m))
                m.lane += (m.lane_t - m.lane) * min(1.0, dt * 3.0)
                m.lane = max(-CL_OFFSET_MAX, min(CL_OFFSET_MAX, m.lane))
                px, py, tx, ty = centerline_sample(m.s, m.lane)
                m.x, m.y = px, py
                continue
            m.att = 0
            m.tgt = 0
            m.s = min(stop_s, m.s + m.speed * dt)
            push = 0.0
            b = int(m.s / 0.9)
            for bb in (b - 1, b, b + 1):
                for nb in lane_buckets.get(bb, ()):
                    if nb is m:
                        continue
                    ds = nb.s - m.s
                    if ds > 0 and ds < 0.46 and abs(nb.lane - m.lane) < 0.52:
                        # 앞 적과 겹치지 않게 — 통로를 따라 줄줄이 선다
                        m.s = max(0.12, nb.s - 0.46)
                        b = int(m.s / 0.9)
                        continue
                    if abs(ds) > 0.9:
                        continue
                    dl = m.lane - nb.lane
                    if abs(dl) >= 0.62:
                        continue
                    if abs(dl) < 0.06:
                        push += (1.0 if nb.id > m.id else -1.0) * 1.1
                    else:
                        push += (1.0 if dl > 0 else -1.0) * (0.62 - abs(dl)) * 2.4
            m.lane += (m.lane_t - m.lane) * min(1.0, dt * 5.0) + push * dt
            m.lane = max(-CL_OFFSET_MAX, min(CL_OFFSET_MAX, m.lane))
            px, py, tx, ty = centerline_sample(m.s, m.lane)
            if not is_walkable(int(math.floor(px)), int(math.floor(py))):
                # 안전장치: 코너에서 오프셋이 벽을 스치면 중앙선 쪽으로 당긴다
                m.lane *= 0.6
                px, py, tx, ty = centerline_sample(m.s, m.lane)
            m.x, m.y = px, py
            m.dirx, m.diry = tx, ty
        self.blocked_n = blocked
        # 길막 유닛이 부서지면 사망 모션과 함께 제거 (그 자리를 적이 다시 지나간다)
        for u, m in dead_allies:
            if self.units.pop(u.id, None) is not None:
                self.tower_ver += 1
                self.emit({"k": "afall", "x": round(u.x, 2), "y": round(u.y, 2),
                           "uk": SIDX[u.key], "by": m.ti})
        if dead_allies:
            agrid, acell = self._ally_grid(1.0)
        if self.hit_acc > 0:
            self.hit_emit_t -= dt
            if self.hit_emit_t <= 0:
                self.hit_emit_t = 0.34
                self.emit({"k": "leak", "x": EXIT[0] + 0.5, "y": EXIT[1] + 0.5,
                           "d": max(1, int(round(self.hit_acc))), "l": int(max(0, round(self.lives)))})
                self.hit_acc = 0.0
        if self.lives <= 0 and self.alive:
            self.die()
            return
        # ---- 아군 유닛 공격 (그리드로 사거리 안의 적만 조회) ----
        mgrid, mcell = self._monster_grid(2.0)
        crit = self.crit_chance()
        heal = self.ally_regen() * dt
        for u in self.units.values():
            if u.hit > 0:
                u.hit = max(0.0, u.hit - dt)
            if u.hp < u.maxhp:
                u.hp = min(u.maxhp, u.hp + u.maxhp * heal)
            u.cd -= dt
            if u.cd > 0:
                continue
            spec = SHOP[SIDX[u.key]]
            if spec["dmg"] <= 0:
                continue
            tgt = self.pick_target(u.x, u.y, spec["range"], spec["air"], mgrid, mcell)
            if not tgt:
                continue
            u.cd = spec["cd"] * self.cd_mult()
            u.aim = math.atan2(tgt.y - u.y, tgt.x - u.x)
            is_crit = random.random() < crit
            dmg = spec["dmg"] * self.weapon_mult() * (2.2 if is_crit else 1.0)
            self.emit({"k": "sh", "t": -u.id, "ty": -1, "x": round(u.x, 2), "y": round(u.y, 2),
                       "tx": round(tgt.x, 2), "ty2": round(tgt.y, 2), "a": round(u.aim, 3), "w": "unit",
                       "uk": SIDX[u.key], "st": spec.get("style", "single")})
            if spec.get("style") == "line":
                self.line_attack(u, tgt, dmg, spec["range"], spec["air"], mgrid, mcell, is_crit)
            elif spec["splash"] > 0:
                # 하이 템플러의 사이오닉 스톰은 방어력을 무시하는 고정 피해 — 고방어 보스 카운터
                self.splash_attack(u, tgt, dmg, spec["splash"], spec["air"], u, spec.get("style"),
                                   mgrid, mcell, is_crit, spec.get("style") == "storm")
            else:
                self.damage(u, tgt, dmg, is_crit)
        if self.monsters:
            self.monsters = [m for m in self.monsters if m.hp > 0]
        if self.wave_active and not self.queue and not self.monsters and self.alive:
            self.wave_active = False
            self.prep = PREP_NEXT
            self.ready = True
            bonus_m = 70 + 30 * self.stage
            self.civ += 2
            healed = 0
            for u in self.units.values():
                if u.hp < u.maxhp:
                    u.hp = min(u.maxhp, u.hp + u.maxhp * ALLY_HEAL_ON_CLEAR)
                    healed += 1
            self.cleared = max(self.cleared, self.stage)
            self.best_stage = max(self.best_stage, self.stage)
            self.tower_ver += 1
            self.emit({"k": "clear", "n": self.stage, "max": WAVE_MAX, "m": bonus_m, "civ": 2,
                       "heal": healed})
            self.add_res(bonus_m)
            if game:
                game.on_clear(self, self.stage)
            if self.stage >= WAVE_MAX:
                self.finish(victory=True)

    def die(self):
        self.alive = False
        self.over = True
        self.dead_at = time.time()
        self.monsters = []
        self.queue = []
        self.emit({"k": "dead", "n": self.nick, "stage": self.stage,
                   "best": max(self.best_stage, self.cleared)})

    def finish(self, victory=False):
        self.alive = False
        self.over = True
        self.victory = victory
        self.monsters = []
        self.queue = []
        self.emit({"k": "over", "victory": bool(victory), "stage": self.stage,
                   "best": max(self.best_stage, self.cleared), "kills": self.kills})

    # -- 전투 -----------------------------------------------------------
    def pick_target(self, x, y, rng, air, mgrid=None, mcell=2.0):
        best, bestd = None, 1e9
        if mgrid is None:
            mgrid, mcell = self._monster_grid(2.0)
        for m in self._near(mgrid, mcell, x, y, rng):
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            if (m.x - x) ** 2 + (m.y - y) ** 2 <= rng * rng:
                # 생명 건물에 가장 가까운(거리장 값이 작은) 적을 먼저 저격
                d = DIST.get((int(math.floor(m.x)), int(math.floor(m.y))), 999)
                if d < bestd:
                    bestd = d
                    best = m
        return best

    def damage(self, src, m, dmg, crit=False, ignore_armor=False):
        armor = MONSTERS[MTYPES[m.ti]]["armor"] + getattr(m, "arm_bonus", 0)
        # 방어 무시(사이오닉 스톰 등)는 고정 피해 — 고방어 보스의 카운터
        real = dmg if ignore_armor else max(1.0, dmg - armor)
        absorb = 0.0
        if m.shield > 0:
            absorb = min(m.shield, real)
            m.shield -= absorb
            hp_dmg = real - absorb
        else:
            hp_dmg = real
        m.hp -= hp_dmg
        ev = {"k": "hit", "x": round(m.x, 2), "y": round(m.y, 2), "d": int(real),
              "sh": 1 if (m.shield > 0 and absorb >= real) else 0}
        if crit:
            ev["c"] = 1
        if ignore_armor:
            ev["ia"] = 1
        self.emit(ev)
        if m.hp <= 0:
            self.kill(src, m)
            return True
        return False

    def hit(self, src, m, dmg):
        return self.damage(src, m, dmg)

    def splash_attack(self, src, tgt, dmg, radius, air, owner, style=None, mgrid=None, mcell=2.0, crit=False,
                      ignore_armor=False):
        if mgrid is None:
            mgrid, mcell = self._monster_grid(2.0)
        for m in self._near(mgrid, mcell, tgt.x, tgt.y, radius):
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            if (m.x - tgt.x) ** 2 + (m.y - tgt.y) ** 2 <= radius * radius:
                self.damage(src, m, dmg, crit, ignore_armor)
        self.emit({"k": "boom", "x": round(tgt.x, 2), "y": round(tgt.y, 2), "r": radius,
                   "st": style or "splash"})

    def line_attack(self, src, tgt, dmg, rng, air, mgrid=None, mcell=2.0, crit=False, ignore_armor=False):
        """러커류 직선 관통 공격 — 통로를 따라 늘어선 적을 한 줄로 꿰뚫는다."""
        dx, dy = tgt.x - src.x, tgt.y - src.y
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        if mgrid is None:
            mgrid, mcell = self._monster_grid(2.0)
        for m in self.monsters:
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            rx, ry = m.x - src.x, m.y - src.y
            proj = rx * ux + ry * uy
            if proj < -0.4 or proj > rng + 1.4:
                continue
            if abs(rx * uy - ry * ux) <= 0.9:
                self.damage(src, m, dmg, crit, ignore_armor)

    def kill(self, src, m):
        spec = MONSTERS[MTYPES[m.ti]]
        if m in self.monsters:
            self.monsters.remove(m)
        self.kills += 1
        self.kills_to_civ += 1
        if src is not None:
            src.kills += 1
        self.add_res(spec["min"] * (3 if m.elite else 1))
        if self.kills_to_civ >= CIV_PER_KILLS:
            self.kills_to_civ -= CIV_PER_KILLS
            self.civ += 1
            self.emit({"k": "civ", "civ": self.civ, "why": "kill"})
        self.emit({"k": "die", "x": round(m.x, 2), "y": round(m.y, 2),
                   "ti": m.ti, "m": spec["min"] * (3 if m.elite else 1)})


# ----------------------------------------------------------------------------
# 게임
# ----------------------------------------------------------------------------
class Game:
    def __init__(self, board_path="sunken.db"):
        self.lock = threading.RLock()
        self.sessions = {}
        self.tokens = {}
        self.conns = {}
        self.board = Board(board_path)
        self.ann = []
        self.ann_seq = 0
        self.running = True
        self.time = 0.0
        self.chat = []

    def emit_ann(self, nick, stage, kind="clear"):
        self.ann_seq += 1
        if kind == "final":
            msg = f"🏆 {nick}님이 {stage}스테이지 최종 클리어!"
        else:
            msg = f"{nick}님이 {stage}스테이지 돌파하였습니다"
        self.ann.append({"i": self.ann_seq, "n": nick, "s": stage, "t": time.time(), "msg": msg, "kind": kind})
        if len(self.ann) > 40:
            del self.ann[:20]

    def on_clear(self, sess, stage):
        try:
            self.board.upsert(sess.token, sess.nick, stage, stage + 1, sess.kills)
            self.board.record_clear(sess.token, sess.nick, stage)
        except Exception:
            pass
        self.emit_ann(sess.nick, stage, "final" if stage >= WAVE_MAX else "clear")
        sess.emit({"k": "annr", "stage": stage})

    def join(self, nick, race, color, token, conn=None, resume=None, best=0):
        with self.lock:
            sid = self.tokens.get(token)
            s = self.sessions.get(sid) if sid else None
            if s:
                s.last_seen = time.time()
                s.conn = conn
                if nick:
                    s.nick = nick[:12]
                if race in RACES:
                    s.race = race
                s.color = int(color) % COLORS
                if best:
                    s.best_stage = max(s.best_stage, _num(best, 0, 999, 0))
                return s, "resume"
            s = Session(uuid.uuid4().hex[:8], nick, race, color, token, self.board)
            s.conn = conn
            s.best_stage = max(_num(best, 0, 999, 0), self.board.best_of(token))
            self.sessions[s.id] = s
            self.tokens[token] = s.id
            if resume:
                norm = normalize_save(resume)
                if norm:
                    s.start(norm["stage"])
                    s.load_save(norm)
                    s.stage = max(0, norm["stage"] - 1)
                    s.prep = PREP_NEXT
                    s.ready = True
                    s.auto_start = False
                    s.emit({"k": "restore", "stage": norm["stage"], "units": len(s.units)})
            return s, "new"

    def session_of(self, token):
        sid = self.tokens.get(token)
        return self.sessions.get(sid) if sid else None

    def new_run(self, s, stage=1, save=None):
        norm = normalize_save(save) if save else None
        with self.lock:
            s.start(norm["stage"] if norm else stage)
            if norm:
                s.load_save(norm)
                s.stage = max(0, norm["stage"] - 1)
                s.prep = PREP_NEXT
                s.over = False
                s.ready = True
                s.auto_start = False
                s.emit({"k": "restore", "stage": norm["stage"], "units": len(s.units)})
            s.emit({"k": "sys", "m": f"STAGE {max(1, s.stage + 1)} 시작"})
            self.board.upsert(s.token, s.nick, max(s.best_stage, s.cleared), s.stage + 1, s.kills)

    def cmd(self, s, msg):
        t = msg.get("t")
        with self.lock:
            s.last_seen = time.time()
            if t == "ping":
                return None
            if t == "chat":
                text = (msg.get("m") or "").strip()[:120]
                if text:
                    self.chat.append({"n": s.nick, "c": s.color, "m": text, "t": round(time.time() % 100000, 1)})
                    if len(self.chat) > 60:
                        del self.chat[:-60]
                return None
            # ---- 테스트 전용 (환경변수 SUNKEN_DEBUG=1 일 때만 동작; 배포 서버에서는 꺼져 있음) ----
            if t == "grant" and os.environ.get("SUNKEN_DEBUG") == "1":
                s.minerals += float(msg.get("m", 0)) + float(msg.get("g", 0)) * GAS_TO_MIN
                s.civ += int(msg.get("civ", 0))
                return None
            if t == "debug_stage" and os.environ.get("SUNKEN_DEBUG") == "1":
                n = _num(msg.get("n"), 1, WAVE_MAX, 1)
                s.stage = n - 1
                s.wave_active = False
                s.over = False
                s.alive = True
                s.ready = True
                s.queue = []
                s.monsters = []
                s.bosses = []
                s.lives = BASE_HP
                s.hit_acc = 0.0
                s.prep = PREP_NEXT
                return None
            if t == "new":
                self.new_run(s, _num(msg.get("stage"), 1, WAVE_MAX, 1))
                return None
            if t == "restore":
                norm = normalize_save(msg.get("save"))
                if not norm:
                    return "저장 데이터를 읽을 수 없습니다"
                self.new_run(s, norm["stage"], norm)
                return None
            if t == "giveup":
                if s.started and s.alive and not s.over:
                    s.die()
                return None
            if not s.started:
                self.new_run(s, 1)
            if s.over:
                return "게임이 끝났습니다 — 다시 시작하세요"
            if not s.alive:
                return "탈락했습니다 — 다시 시작하세요"
            if t == "summon":
                key = str(msg.get("k"))
                err = s.summon(key, int(msg.get("x", -1)), int(msg.get("y", -1)))
                if err:
                    return err
                u = s.unit_at(int(msg.get("x", -1)), int(msg.get("y", -1)))
                if u is not None:
                    s.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": SIDX[u.key]})
                return None
            if t == "move":
                raw = int(msg.get("id", -1))
                uid = -raw if raw < 0 else raw
                err = s.move_unit(uid, int(msg.get("x", -1)), int(msg.get("y", -1)))
                if err:
                    return err
                u = s.units.get(uid)
                if u is not None:
                    s.emit({"k": "move", "x": round(u.x, 2), "y": round(u.y, 2), "id": u.id, "uk": SIDX[u.key]})
                return None
            if t == "sell":
                raw = int(msg.get("id", -1))
                uid = -raw if raw < 0 else raw
                u = s.units.get(uid)
                if u is None:
                    return "판매할 유닛을 선택하세요"
                spec = SHOP[SIDX[u.key]]
                rm = int(spec["cost"] * 0.6)
                s.add_res(rm)
                s.emit({"k": "sell", "x": round(u.x, 2), "y": round(u.y, 2), "ty": -1, "m": rm})
                return s.remove_unit(uid)
            if t == "start":
                return s.begin_stage()
            if t == "auto":
                s.auto_start = bool(msg.get("on"))
                if s.auto_start and not s.wave_active and s.ready:
                    s.prep = PREP_NEXT
                s.emit({"k": "sys", "m": "자동 진행 " + ("ON" if s.auto_start else "OFF")})
                return None
            if t == "up":
                return s.global_up(msg.get("kind"))
            if t == "gacha":
                return s.gacha(msg.get("kind") or "unit")
            if t == "speed":
                # 1x / 2x / 3x 배속 — 서버 시뮬레이션 틱을 그만큼 돌린다
                v = _num(msg.get("v"), 1, 3, 1)
                s.speed = v
                s.emit({"k": "speed", "v": v})
                return None
            if t == "push":
                return s.force_push()
            if t == "dedupe":
                key = msg.get("key") or None
                if key is not None and key not in SIDX:
                    key = None
                r = s.dedupe(key, _num(msg.get("keep"), 0, 20, 2))
                if not r["sold"]:
                    return "정리할 중복 유닛이 없습니다"
                return None
        return "알 수 없는 명령"

    def leaderboard(self, n=10, me=None):
        rows = self.board.top(n * 3)
        merged = []
        with self.lock:
            for s in self.sessions.values():
                best = max(s.best_stage, s.cleared)
                if best > 0:
                    merged.append(dict(n=s.nick, b=best, s=max(1, s.stage), k=s.kills,
                                       live=True, me=(s.token == me)))
        for r in rows:
            match = None
            for c in merged:
                if c["n"] == r["n"]:
                    match = c
                    break
            if match:
                match["b"] = max(match["b"], r["b"])
            else:
                merged.append(dict(n=r["n"], b=r["b"], s=max(1, r["s"]), k=r["k"], live=False, me=False))
        merged.sort(key=lambda q: (-q["b"], -q["s"], -q["k"]))
        out = merged[:n]
        for i, q in enumerate(out):
            q["r"] = i + 1
        return out

    def online_list(self, me=None, maxn=24, timeout=45.0):
        """지금 접속해 있는 플레이어와 각자의 현재 스테이지 (상단 현황 바용)."""
        now = time.time()
        rows = []
        for sess in self.sessions.values():
            if now - sess.last_seen > timeout:
                continue
            if sess.started and sess.wave_active:
                st = max(1, min(WAVE_MAX, sess.stage))
            elif sess.started:
                st = max(1, min(WAVE_MAX, sess.stage + 1))
            else:
                st = 0
            rows.append(dict(n=sess.nick, s=st, b=max(sess.best_stage, sess.cleared),
                             on=1 if sess.started else 0, al=1 if sess.alive else 0,
                             ov=1 if sess.over else 0, me=1 if (me and sess.token == me) else 0,
                             t=round(now - sess.last_seen, 1)))
        rows.sort(key=lambda q: (-q["on"], -q["s"], q["n"]))
        return rows[:maxn]

    def tick(self, dt):
        with self.lock:
            self.time += dt
            for s in list(self.sessions.values()):
                try:
                    s.tick(dt, self)
                except Exception as e:
                    print("session tick error", e)

    def snapshot(self, s):
        with self.lock:
            if s.started and s.wave_active:
                disp = max(1, min(WAVE_MAX, s.stage))
            else:
                disp = max(1, min(WAVE_MAX, s.stage + 1)) if s.started else 1
            info = stage_info(disp)
            return {
                "t": "s",
                "ph": "over" if s.over else ("play" if s.started else "lobby"),
                "me": s.id,
                "p": s.net(),
                "stage": disp,
                "prep": round(max(0.0, s.prep), 1) if (not s.wave_active and s.auto_start) else 0,
                "wa": 1 if s.wave_active else 0,
                "rdy": 1 if (s.started and s.alive and not s.over and not s.wave_active) else 0,
                "auto": 1 if s.auto_start else 0,
                "sm": WAVE_MAX,
                "sn": info["name"],
                "mini": 1 if info["mini"] else 0,
                "boss": 1 if info["boss"] else 0,
                "path": [[round(x, 2), round(y, 2)] for x, y in s.path],
                "pathv": s.path_ver,
                "trk": TRACK_STR,
                "nx": (s.next_wave_info() if (s.started and not s.over and not s.wave_active) else None),
                "ev": s.events[-90:],
                "evs": s.ev_seq,
                "ann": self.ann[-8:],
                "lb": self.leaderboard(10, s.token),
                "online": self.online_list(s.token),
                "map": BUILDABLE_STR,
                "walk": WALK_STR,
                "lay": LAYOUT_STR,
                "tm": round(self.time, 1),
            }

    def compact_tick(self, dt):
        self.tick(dt)


GAME = Game()


def run_loop():
    last = time.time()
    while GAME.running:
        now = time.time()
        dt = min(0.1, now - last)
        last = now
        try:
            GAME.compact_tick(dt)
        except Exception as e:  # pragma: no cover
            print("sim error", e)
        time.sleep(TICK)


def start_thread():
    th = threading.Thread(target=run_loop, daemon=True)
    th.start()
    return th
