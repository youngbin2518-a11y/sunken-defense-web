"""
개인 물량막기 5.0 (MASS DEFENSE) — 서버 권위 시뮬레이션.

5.0 「3구역 개편」 — 화면/미니맵을 3개 구역으로 분리한다:
  · ⚔️ 방어 전투 구역(battle): 80×56 확장 전장 — 5칸 폭 사각 소용돌이 통로 + 4개 코너 5×5 섹터(1~4구역) + 생명 건물(코어)
  · 💠 유닛 선택 구역(select): 1~4구역마다 파란 비콘 4개(= 유닛 세트 4종)가 있고, 1→2→3→4 순서로
    각 구역의 세트 1개를 골라(총 4회 편성) 고른 즉시 해당 섹터에 병력이 자동 배치된다
  · 🏛️ 업그레이드 건물 구역(upgrade): 테란 아머리 · 에볼루션 챔버 · 사이언스 퍼실리티 ·
    프로토스 코어·파일런 — 전투 보상(킬·라운드 돌파)으로 얻은 자원만으로 공/방/특수 스탯을 올린다
무한 미네랄 뽑기/상점 소환은 제거되었다(편성은 4회 비콘 선택뿐).

회색 애쉬월드 오픈 전장 — 80×56으로 대폭 확장한 맵에 회색 절벽 벽으로 구획된 5칸 폭
**사각 소용돌이(spiral) 통로**가 있고, 적은 그 통로 중앙선을 따라 입구에서 코어까지 행군한다.
아군 유닛을 배치·이동할 수 있는 곳은 소용돌이의 **4개 코너 정사각형 섹터(5×5 = 25칸)** 뿐이다.

  · SECTOR 1 (오른쪽 위 코너): x=75..79, y=0..4  — 입구에서 상단 통로를 달려온 적이 꺾이는 첫 코너
  · SECTOR 2 (왼쪽 아래 코너): x=0..4, y=51..55 — 하단 통로에서 위로 꺾이는 두 번째 코너
  · SECTOR 3 (왼쪽 안쪽 코너): x=0..4, y=25..29 — 왼쪽 통로에서 안쪽 중앙으로 꺾이는 세 번째 코너
  · SECTOR 4 (코어 앞 정사각형): x=26..30, y=25..29 — 생명 건물(코어, 32,27) 직전 최종 방어 코너

평행 통로 사이 절벽 벽('#') 두께를 20~21칸으로 벌렸다(상단 통로 ↔ 안쪽 통로 20칸, 안쪽 통로 ↔ 하단 통로 21칸,
안쪽 통로 끝 ↔ 오른쪽 통로 41칸) — 가장 긴 사거리 시즈탱크(18칸)도 절벽 너머 다른 통로나 스폰 입구 쪽 적을 쏘지 못한다.

나머지 회색 직선 통로는 적 행군 전용(섹터 0)이라 유닛을 세울 수 없다.
각 섹터는 배치 가능 유닛 수가 제한된다(sector_cap = max(5, ceil(최대 인구수 / 4)) — 기본 17이면 섹터당 5기,
최대 인구 40이면 10기까지 5×5(25칸)에 여유롭게 배치). 한 섹터 몰빵을 막고 섹터별 뽑기/구매·이동으로 4개 코너를 나눠 막게 한다.
적은 입구에서 코어까지 중앙선을 따라 행군하고, 코너에 선 아군 유닛을 만나면 멈춰 서서 교전한다.
라운드를 돌파할 때마다 SQLite에 기록하고 접속 중인 모두에게 공지한다.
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
# 맵 — 회색 애쉬월드 오픈 전장 · 사각 소용돌이 4섹터 (80×56 대확장)
#   · '#'=회색 절벽 벽 / '.'=전장 바닥(적 행군로 + 아군 배치 가능 — 단일 바닥 타일셋)
#   · S=왼쪽 위 끝 입구(스폰) / E=안쪽 생명 건물(코어)
#   · 통로 5칸 폭 사각 소용돌이 (적 행군로):
#       상단 가로  : (0,0) 입구 → 오른쪽 위 코너 (행 0~4, 열 0~79)
#       오른쪽 세로: 오른쪽 위 코너 → 오른쪽 아래 코너 (열 75~79, 행 0~55)
#       하단 가로  : 오른쪽 아래 코너 → 왼쪽 아래 코너 (행 51~55, 열 0~79)
#       왼쪽 세로 → 안쪽: 왼쪽 아래 코너 → 위로 (열 0~4, 행 25~55) → 안쪽으로 꺾여
#                         안쪽 중앙 통로 (행 25~29, 열 0~33) → (32,27) 생명 건물(코어)
#   · 유닛 배치·이동 가능 구역은 이 소용돌이의 4개 코너 정사각형(5×5)뿐이다 — SECTOR_ROWS 참고.
#   · 평행 통로 사이 절벽 두께: 상단↔안쪽 20칸(행 5~24) · 안쪽↔하단 21칸(행 30~50) ·
#     안쪽 통로 끝↔오른쪽 통로 41칸(열 34~74) — 최장 사거리 18칸(시즈탱크)도 넘어서 쏠 수 없다.
#   · 바닥 전체가 하나의 회색 전장이다.
# ----------------------------------------------------------------------------
TILE = 32
GX, GY = 80, 56
SPAWN = (0, 0)
EXIT = (32, 27)
LANE_W = 5          # 통로 폭(칸) — 5칸 폭 사각 소용돌이
INNER_Y = 25        # 안쪽 가로 통로 시작 행(행 25~29, 중심 y=27)
INNER_END_X = 33    # 안쪽 가로 통로 끝 열(코어 바로 오른쪽 열)
CLIFF_T_TOP = 20    # 상단 통로 ↔ 안쪽 통로 절벽 두께(행 5~24)
CLIFF_T_BOT = 21    # 안쪽 통로 ↔ 하단 통로 절벽 두께(행 30~50)
CLIFF_T_RIGHT = 41  # 안쪽 통로 끝 ↔ 오른쪽 통로 절벽 두께(열 34~74)

# 80×56 고정 레이아웃 — '#' 회색 절벽 벽 / '.' 전장 바닥 / S 입구 / E 코어
OPEN_LAYOUT = [
    'S' + '.' * 79,               # 행 0  ┐ 1섹터 상단 가로 (왼쪽 위 끝 입구 → 동쪽)
    '.' * 80,                     # 행 1  │
    '.' * 80,                     # 행 2  │
    '.' * 80,                     # 행 3  │
    '.' * 80,                     # 행 4  ┘
    # 행 5~24 — 상단 절벽 벽(열 0~74, 20칸 두께) + 2섹터 오른쪽 세로(열 75~79)
    '#' * 75 + '.' * 5,          # 행 5
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    '#' * 75 + '.' * 5,
    # 행 25~29 — 안쪽 통로(열 0~33, 3섹터·4섹터·코어) + 절벽 블록(열 34~74, 41칸) + 2섹터(열 75~79)
    '.' * 34 + '#' * 41 + '.' * 5,   # 행 25
    '.' * 34 + '#' * 41 + '.' * 5,   # 행 26
    '.' * 32 + 'E' + '.' + '#' * 41 + '.' * 5,   # 행 27  생명 건물(코어) = (32,27)
    '.' * 34 + '#' * 41 + '.' * 5,   # 행 28
    '.' * 34 + '#' * 41 + '.' * 5,   # 행 29
    # 행 30~50 — 왼쪽 세로(열 0~4) + 안쪽 절벽 블록(열 5~74, 21칸 두께) + 2섹터(열 75~79)
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    '.' * 5 + '#' * 70 + '.' * 5,
    # 행 51~55 — 3섹터 하단 가로 (오른쪽 아래 → 서쪽)
    '.' * 80,
    '.' * 80,
    '.' * 80,
    '.' * 80,
    '.' * 80,
]


def _build_layout():
    """단일 오픈 전장 타일 배치. '#'=절벽 벽, '.'=전장 바닥, S/E=입구·코어."""
    return list(OPEN_LAYOUT)


LAYOUT = _build_layout()
WALK_MASK = [[1 if ch in '.SE' else 0 for ch in row] for row in LAYOUT]
WALK_STR = "/".join("".join(str(v) for v in WALK_MASK[y]) for y in range(GY))
LAYOUT_STR = "/".join(LAYOUT)
TRACK_STR = "/".join("".join('1' if ch in '.SE' else '0' for ch in row) for row in LAYOUT)


def in_bounds(gx, gy):
    return 0 <= gx < GX and 0 <= gy < GY


def is_walkable(gx, gy):
    """회색 절벽 벽('#')을 뺀 전장 바닥 전체가 이동·배치 가능하다."""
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
# 적 행군 중앙선(centerline) — 벽 밀착 방지
#   - 통로가 3~4칸으로 넓으므로 BFS 타일 최단경로나 4방향 flow field 를 그대로 쓰면
#     적이 통로 안쪽 벽에 딱 붙어 1줄로 행군하게 된다.
#   - 각 통로의 정중앙(예: 위 통로 y=2.5, 가운데 통로 y=7.5)을 잇는 웨이포인트
#     중심선을 만들고, 꺾이는 모서리는 1타일 반경의 2차 베지어로 둥글게 이어 준다.
#   - 적은 이 중심선 위 진행거리(s)를 따라 행군하고, 중심선에 수직인 좌우 오프셋
#     (-1.85 ~ +1.85 타일)으로 고르게 퍼진다. 코너에서도 오프셋이 벽을 파고들지 않는다.
# ---------------------------------------------------------------------------
CL_RADIUS = 2.0
CL_OFFSET_MAX = 1.85
# 입구(왼쪽 위 코너)에서 5칸 통로 폭 전체로 퍼지기 시작하는 진행거리 — 첫 코너를 돌아 동쪽으로
# 뻗은 뒤에 좌우 오프셋이 벽을 파고들지 않도록 스폰 직후에는 중앙선으로 모여 행군한다.
SPAWN_TAPER_START = 2.4
SPAWN_TAPER_LEN = 2.2
CL_WAYPOINTS = [
    (0.5, 0.5),      # 왼쪽 위 끝 입구(스폰)
    (0.5, 2.5),      # 상단 가로 통로 정중앙(행 0~4의 중심 y=2.5)
    (77.5, 2.5),     # 1섹터 오른쪽 위 코너 — 오른쪽 세로 통로 정중앙(열 75~79의 중심 x=77.5)
    (77.5, 53.5),    # 오른쪽 아래 코너 — 하단 가로 통로 정중앙(행 51~55의 중심 y=53.5)
    (2.5, 53.5),     # 2섹터 왼쪽 아래 코너 — 왼쪽 세로 통로 정중앙(열 0~4의 중심 x=2.5)
    (2.5, 27.5),     # 3섹터 왼쪽 안쪽 코너 — 안쪽 통로 정중앙(행 25~29의 중심 y=27.5)
    (32.5, 27.5),    # 안쪽 생명 건물(코어, 32,27) 정면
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
        taper = max(0.0, min(1.0, (s - SPAWN_TAPER_START) / SPAWN_TAPER_LEN))
        x += -ty * lane * taper
        y += tx * lane * taper
    return x, y, tx, ty


# ---------------------------------------------------------------------------
# 적 행군 경로(중앙선) — 벽이 아닌 전장 바닥 전체가 배치 가능한 단일 전장
#   - 적은 중앙선(PATH_POINTS)을 따라 행군하고, 아군은 벽이 아닌 바닥 어디에든 배치할 수 있다.
# ---------------------------------------------------------------------------
PATH_TILES = bfs_path(set()) or []
PATH_SET = set(PATH_TILES)


def _build_tile_s():
    """타일 → 중앙선 진행거리(가장 가까운 지점).

    전장 바닥 전체를 포함한다 — 입구에서 먼 순서 정렬,
    '경로 전 구간에 골고루 배치' 같은 배치 전략에 쓴다 (tests/balance.py 등).
    """
    out = {}
    for _y in range(GY):
        for _x in range(GX):
            if LAYOUT[_y][_x] != '#':
                out[(_x, _y)] = nearest_dist(CL_PTS, _x + 0.5, _y + 0.5)
    return out


TILE_S = _build_tile_s()
CENTER_DIST = TILE_S
# 클라이언트에 내려주는 경로 점선 — 적이 실제로 행군하는 통로 중앙선을 그대로 보여준다
PATH_POINTS = [(round(CL_PTS[i][0], 2), round(CL_PTS[i][1], 2)) for i in range(0, CL_N, 2)]
if PATH_POINTS[-1] != (round(CL_PTS[-1][0], 2), round(CL_PTS[-1][1], 2)):
    PATH_POINTS.append((round(CL_PTS[-1][0], 2), round(CL_PTS[-1][1], 2)))
# ---------------------------------------------------------------------------
# 섹터 1/2/3/4 — 코너 정사각형 4개 (5×5 = 25칸씩)
#   소용돌이 통로의 4개 코너에만 정사각형 구역을 둔다 (나머지 통로는 섹터 0 = 적 행군 전용):
#     1섹터 오른쪽 위 코너 : x=75..79, y=0..4   (상단 → 오른쪽 세로로 꺾이는 첫 코너)
#     2섹터 왼쪽 아래 코너 : x=0..4,   y=51..55 (하단 → 왼쪽 세로로 꺾이는 코너)
#     3섹터 왼쪽 안쪽 코너 : x=0..4,   y=25..29 (왼쪽 세로 → 안쪽 통로로 꺾이는 코너)
#     4섹터 코어 앞 코너   : x=26..30, y=25..29 (생명 건물 (32,27) 직전 최종 코너)
# ---------------------------------------------------------------------------
SECTOR_ROWS = [
    '00000000000000000000000000000000000000000000000000000000000000000000000000011111',
    '00000000000000000000000000000000000000000000000000000000000000000000000000011111',
    '00000000000000000000000000000000000000000000000000000000000000000000000000011111',
    '00000000000000000000000000000000000000000000000000000000000000000000000000011111',
    '00000000000000000000000000000000000000000000000000000000000000000000000000011111',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '33333000000000000000000000444440000000000000000000000000000000000000000000000000',
    '33333000000000000000000000444440000000000000000000000000000000000000000000000000',
    '33333000000000000000000000444440000000000000000000000000000000000000000000000000',
    '33333000000000000000000000444440000000000000000000000000000000000000000000000000',
    '33333000000000000000000000444440000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '00000000000000000000000000000000000000000000000000000000000000000000000000000000',
    '22222000000000000000000000000000000000000000000000000000000000000000000000000000',
    '22222000000000000000000000000000000000000000000000000000000000000000000000000000',
    '22222000000000000000000000000000000000000000000000000000000000000000000000000000',
    '22222000000000000000000000000000000000000000000000000000000000000000000000000000',
    '22222000000000000000000000000000000000000000000000000000000000000000000000000000',
]
SECTOR = [[int(ch) for ch in row] for row in SECTOR_ROWS]
SECTOR_STR = "/".join(SECTOR_ROWS)
SECTOR_N = 4


def sector_of(gx, gy):
    """타일의 소속 섹터(1~4). 벽·맵 밖·일반 통로는 0."""
    if 0 <= gx < GX and 0 <= gy < GY:
        return SECTOR[gy][gx]
    return 0


def sector_cap_for(supm):
    """섹터별 배치 한도 — max(5, ceil(최대 인구수 / 4)).

    기본 17 → 5기, 40 → 10기(5×5 = 25칸에 여유롭게 배치 — 9기 상한 제거).
    """
    return max(5, int(math.ceil(max(1, supm) / 4.0)))


# ---------------------------------------------------------------------------
# 배치 가능 타일 — 4개 코너 정사각형 섹터 안쪽만
#   · 1~4번 섹터(5×5 = 25칸씩, 총 100칸)만 아군 배치·이동 가능
#   · 나머지 회색 직선 통로(섹터 0)는 적 행군로 전용 — 유닛을 세울 수 없다
#   · 입구(스폰)·코어 바로 위는 섹터 안이 아니므로 자연히 배치 불가
# ---------------------------------------------------------------------------
PLACEABLE = {}
for _y in range(GY):
    _row = []
    for _x in range(GX):
        _ch = LAYOUT[_y][_x]
        _dsp = math.hypot(_x + 0.5 - (SPAWN[0] + 0.5), _y + 0.5 - (SPAWN[1] + 0.5))
        _dex = math.hypot(_x + 0.5 - (EXIT[0] + 0.5), _y + 0.5 - (EXIT[1] + 0.5))
        _ok = ((_ch == '.') and SECTOR[_y][_x] in (1, 2, 3, 4)
               and _dsp >= 2.6 and _dex >= 1.6)
        _row.append(1 if _ok else 0)
    PLACEABLE[_y] = _row

BUILDABLE = PLACEABLE
BUILDABLE_STR = "/".join("".join(str(v) for v in BUILDABLE[y]) for y in range(GY))

# 섹터별 배치 가능 타일 목록 (테스트·봇·자동 배치용) — 각 섹터 9칸
SECTOR_TILES = {1: [], 2: [], 3: [], 4: []}
for _y in range(GY):
    for _x in range(GX):
        if PLACEABLE[_y][_x] == 1 and SECTOR[_y][_x] in SECTOR_TILES:
            SECTOR_TILES[SECTOR[_y][_x]].append((_x, _y))


# 상점·뽑기 유닛은 코너 섹터(배치 가능 타일)에만 놓는다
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
    # `rng` = 원거리 사거리(타일). 없으면 근접(칼·발톱) — BLOCK_R 안에서만 때린다.
    # 원작 스타1 사거리 감각(해병 4 · 히드라 4 · 드라군 4~6 · 골리앗 6 · 탱크 12 · 리버 8)을
    # 이 맵 스케일(5칸 통로 · 5×5 섹터)에 맞춰 키웠다. 적 원거리는 아군보다 짧게 두어 아군이 먼저 쏜다.
    # 킬 보상(min)은 물량 2.3배 증가에 맞춰 절반 수준으로 낮췄다(미네랄 인플레 방지).
    # 초반
    "zergling":   dict(name="저글링", race="zerg", hp=38, speed=1.55, armor=1, air=False, leak=1, min=1, dps=11),
    "marine":     dict(name="마린", race="terran", hp=40, speed=1.45, armor=1, air=False, leak=1, min=1, dps=9, rng=7.0),
    "zealot":     dict(name="질럿", race="protoss", hp=47, speed=1.15, armor=2, shield=3, air=False, leak=1, min=2, dps=18),
    "firebat":    dict(name="파이어뱃", race="terran", hp=70, speed=1.30, armor=1, air=False, leak=1, min=1, dps=14, rng=4.5),
    "reaver":     dict(name="리버", race="protoss", hp=150, speed=0.95, armor=3, shield=40, air=False, leak=2, min=3, dps=20, rng=9.0),
    # 초중반
    "hydralisk":  dict(name="히드라리스크", race="zerg", hp=43, speed=1.25, armor=1, air=False, leak=1, min=2, dps=13, rng=6.5),
    "dragoon":    dict(name="드라군", race="protoss", hp=41, speed=1.10, armor=1, shield=3, air=False, leak=1, min=2, dps=22, rng=7.0),
    "vulture":    dict(name="벌쳐", race="terran", hp=55, speed=2.20, armor=1, air=False, leak=1, min=1, dps=9, rng=5.0),
    "scourge":    dict(name="스커지", race="zerg", hp=45, speed=2.30, armor=0, air=True, leak=1, min=2, dps=7),
    "mutalisk":   dict(name="뮤탈리스크", race="zerg", hp=85, speed=1.75, armor=0, air=True, leak=1, min=2, dps=12),
    # 중반
    "ghost":      dict(name="고스트", race="terran", hp=130, speed=1.35, armor=4, air=False, leak=1, min=3, dps=16, rng=9.0),
    "darktemplar": dict(name="암흑 기사", race="protoss", hp=113, speed=1.45, armor=3, shield=29, air=False, leak=1, min=3, dps=110),
    "goliath":    dict(name="골리앗", race="terran", hp=48, speed=1.00, armor=2, air=False, leak=2, min=5, dps=20, rng=8.5),
    "siegetank":  dict(name="시즈 탱크", race="terran", hp=75, speed=0.85, armor=2, air=False, leak=2, min=5, dps=35, rng=12.0),
    "hightemplar": dict(name="하이 템플러", race="protoss", hp=90, speed=1.20, armor=2, shield=40, air=False, leak=2, min=3, dps=16, rng=8.5),
    # 후반
    "ultralisk":  dict(name="울트라리스크", race="zerg", hp=109, speed=0.85, armor=4, air=False, leak=3, min=5, dps=28),
    "torrasque":  dict(name="토라스크", race="zerg", hp=245, speed=0.78, armor=7, air=False, leak=4, min=9, dps=83),
    "archon":     dict(name="아콘", race="protoss", hp=55, speed=1.00, armor=2, shield=7, air=False, leak=2, min=4, dps=22, rng=5.5),
    "guardian":   dict(name="가디언", race="zerg", hp=260, speed=0.70, armor=4, air=True, leak=3, min=6, dps=22),
    "battlecruiser": dict(name="배틀크루저", race="terran", hp=1300, speed=0.78, armor=3, shield=200, air=True, leak=5, min=19, boss=True, dps=80),
    "hero_archon": dict(name="영웅 아콘", race="protoss", hp=3800, speed=0.62, armor=7, shield=1200, air=False, leak=10, min=160, boss=True, hero=True, dps=80, rng=7.0),
    "devouring_one": dict(name="포식자",      race="zerg",    hp=63,  shield=0,  armor=4,  air=False, leak=1, min=4,  dps=29,  speed=1.80, hero=True),
    "hunter_killer": dict(name="추적 도살자", race="zerg",    hp=88,  shield=0,  armor=4,  air=False, leak=1, min=5,  dps=43,  speed=1.30, rng=9.5, hero=True),
    "fenix_zealot": dict(name="아이어 광전사", race="protoss", hp=153, shield=25, armor=3,  air=False, leak=1, min=6,  dps=33,  speed=1.15, hero=True),
    "fenix_dragoon": dict(name="불멸자",      race="protoss", hp=152, shield=23, armor=3,  air=False, leak=1, min=6,  dps=34,  speed=1.10, rng=11.0, hero=True),
    "alan_goliath": dict(name="스파르타 중대", race="terran",  hp=116, shield=0,  armor=5,  air=False, leak=2, min=6,  dps=33,  speed=1.00, rng=11.5, hero=True),
    "edmund_tank":  dict(name="공성 파괴단",   race="terran",  hp=188, shield=0,  armor=7,  air=False, leak=2, min=7,  dps=32,  speed=0.85, rng=18.0, hero=True),
    "kerrigan_ghost": dict(name="사라 케리건", race="terran",  hp=351, shield=0,  armor=10, air=False, leak=2, min=9,  dps=60,  speed=1.35, rng=13.0, hero=True),
    "twilight_archon": dict(name="황혼 집정관", race="protoss", hp=255, shield=29, armor=10, air=False, leak=2, min=9, dps=72,  speed=1.00, rng=8.0, hero=True),
    "tassadar":     dict(name="심판관",       race="protoss", hp=88,  shield=50, armor=10, air=False, leak=2, min=8,  dps=100, speed=1.20, rng=11.0, hero=True),
    "infested_kerrigan": dict(name="감염된 케리건", race="zerg", hp=445, shield=0, armor=10, air=False, leak=2, min=10, dps=83, speed=1.10, rng=10.5, hero=True),
    "infested_duran": dict(name="감염된 듀란", race="zerg",    hp=445, shield=0,  armor=10, air=False, leak=2, min=10, dps=80, speed=1.25, rng=13.0, hero=True),
    "jim_vulture":  dict(name="짐 레이너",     race="terran",  hp=515, shield=9,  armor=10, air=False, leak=2, min=11, dps=85,  speed=2.20, rng=10.0, hero=True),
    "broodling":    dict(name="공생충",       race="zerg",    hp=30,  shield=0,  armor=1,  air=False, leak=1, min=1,  dps=11,  speed=1.90, rng=4.5),
}
# 23라운드 유닛 스탯은 원작 scenario.chk UNIx 커스텀 값(HP×256·shield·armor·weaponDamage)을
# 옵기한 것이다: hp=round((hp+shield)^0.55×0.50) · shield=round(sh^0.55×0.30) ·
# armor=min(12, round(ar^0.5×0.6)) · dps=min(110, round(wd^0.5×1.2)). 원문 값은 아래 A23_ORIG.

# 원작 scenario.chk UNIx 에서 그대로 뽑은 23라운드 적 스탯 — (UNIx HP, UNIx shield, UNIx armor, 무기 데미지, 무기 ID)
# (scenario.chk 의 UNIx: u32 HP×256 / u16 shield / u8 armor / u16 weaponDamage — 원본 값 그대로)
A23_ORIG = {
    "broodling":        (1700,   0,    2, 88,    "42 Toxic Spores"),
    "zergling":         (2600,   0,    2, 88,    "35 Claws"),
    "hydralisk":        (3300,   0,    4, 111,   "38 Needle Spines"),
    "zealot":           (3850,   70,   9, 220,   "64 Psi Blades"),
    "dragoon":          (3000,   70,   6, 340,   "66 Phase Disruptor"),
    "goliath":          (4000,   0,    16, 290,  "7 Twin Autocannons"),
    "archon":           (4800,   300,  12, 340,  "70 Psionic Shockwave"),
    "siegetank":        (9000,   0,    12, 840,  "11 Arclite Cannon"),
    "ultralisk":        (18000,  0,    35, 540,  "40 Kaiser Blades"),
    "devouring_one":    (6500,   0,    45, 580,  "36 Claws (Devouring One)"),
    "hunter_killer":    (12000,  0,    50, 1300, "39 Needle Spines (Hunter Killer)"),
    "fenix_zealot":     (30000,  3000, 30, 750,  "65 Psi Blades (Fenix)"),
    "fenix_dragoon":    (30000,  2600, 30, 800,  "67 Phase Disruptor (Fenix)"),
    "darktemplar":      (15000,  4000, 30, 48000, "111 Warp Blades"),
    "alan_goliath":     (20000,  0,    70, 750,  "9 Twin Autocannons (Alan Schezar)"),
    "edmund_tank":      (48000,  0,    120, 700, "12 Arclite Cannon (Edmund Duke)"),
    "torrasque":        (78000,  0,    150, 4800, "41 Kaiser Blades (Torrasque)"),
    "kerrigan_ghost":   (150000, 0,    255, 2500, "3 C-10 (Sarah Kerrigan)"),
    "twilight_archon":  (80000,  4000, 255, 3600, "71 Psionic Shockwave (T/Z Archon)"),
    "tassadar":         (1000,   11000, 255, 7000, "69 Psi Assault (Tassadar)"),
    "infested_kerrigan": (230000, 0,   255, 4800, "37 Claws (Infested Kerrigan)"),
    "infested_duran":   (230000, 0,    255, 4444, "113 C-10 (Infested Duran)"),
    "jim_vulture":      (299999, 500,  255, 5000, "5 Frag Grenade (Jim Raynor)"),
}

# 원작 23라운드 — scenario.chk TRIG "N Wave" (P1): 매 웨이브 40회 × 1배치 12기(11+1) = 480기
# 11라운드만 보강 트리거가 함께 돌아 12기 + 44기 = 56기씩 나온다(480+640=1,120기).
A23_WAVE_BATCHES = 40
A23_WAVE_BATCH = 12
A23_WAVE_COUNT = A23_WAVE_BATCHES * A23_WAVE_BATCH        # 480
A23_W11_COUNT = 1120                                       # 11 Wave: 12기 + 보강 44기
MTYPES = list(MONSTERS.keys())
MIDX = {k: i for i, k in enumerate(MTYPES)}


# 유닛 상점 (미네랄로 구매 → 자유롭게 배치). style: single / splash / line / storm / scarab
# range = 사거리(타일). MELEE_R 이하(저글링·질럿·다크템플러·토라스크)만 붙어서 근접 공격하고,
# 나머지는 원작 스타1 사거리 감각을 이 맵(5×5 섹터 · 5칸 통로)에 맞춰 대폭 키워
# 섹터 뒤쪽이나 인접 코너에서도 통로를 가로질러 사격·포격·빔을 날린다.
#   마린 10 · 벌쳐 9 · 히드라 9.5 · 드라군 11 · 골리앗 11.5 · 고스트 13 · 시즈탱크 18(장거리 포격)
#   리버 13 · 하이템플러 11 · 아콘 8 · 가디언 16 · 배틀크루저 16 · 파이어뱃 5.5(근/중거리 화염)
SHOP = [
    dict(key="zergling",    name="저글링",       cost=35,   dmg=10,   cd=0.65, range=2.6,  air=False, splash=0.0, style="single", tier=1, hp=70,  armor=0, desc="값싼 근접 요원 · 빠른 연타"),
    dict(key="marine",      name="마린",         cost=45,   dmg=11,  cd=0.55, range=10.0, air=True,  splash=0.0, style="single", tier=1, hp=80,  armor=1, desc="지상/공중 사격 · 가성비 기본병"),
    dict(key="zealot",      name="질럿",         cost=70,   dmg=22,  cd=0.85, range=2.8,  air=False, splash=0.0, style="single", tier=1, hp=180, armor=2, desc="근접 쌍수 블레이드 · 튼튼한 앞줄"),
    dict(key="firebat",     name="파이어뱃",     cost=105,  dmg=20,  cd=0.85, range=5.5,  air=False, splash=1.1, style="splash", tier=1, hp=120, armor=1, desc="근거리 화염 스플래시"),
    dict(key="vulture",     name="벌쳐",         cost=110,  dmg=18,  cd=0.50, range=9.0,  air=False, splash=0.0, style="single", tier=2, hp=90,  armor=1, desc="초고속 연사 레이서"),
    dict(key="hydralisk",   name="히드라리스크", cost=140,  dmg=20,  cd=0.90, range=9.5,  air=True,  splash=0.0, style="single", tier=2, hp=110, armor=1, desc="지상/공중 모두 사격"),
    dict(key="dragoon",     name="드라군",       cost=170,  dmg=34,  cd=1.10, range=11.0, air=True,  splash=0.0, style="single", tier=2, hp=200, armor=2, desc="사거리 긴 플라즈마 포"),
    dict(key="goliath",     name="골리앗",       cost=180,  dmg=24,  cd=0.60, range=11.5, air=True,  splash=0.0, style="single", tier=2, hp=260, armor=3, desc="공중 대응 기계 병기"),
    dict(key="ghost",       name="고스트",       cost=205,  dmg=48,  cd=1.25, range=13.0, air=True,  splash=0.0, style="single", tier=2, hp=90,  armor=1, desc="초장거리 저격"),
    dict(key="mutalisk",    name="뮤탈리스크",   cost=220,  dmg=18,  cd=0.70, range=8.5,  air=True,  splash=0.8, style="splash", tier=2, hp=140, armor=1, desc="공중 연쇄 스플래시"),
    dict(key="darktemplar", name="다크 템플러",  cost=230,  dmg=60,  cd=0.80, range=3.0,  air=False, splash=1.0, style="splash", tier=2, hp=130, armor=2, desc="근접 베기 · 소형 스플래시"),
    dict(key="hightemplar", name="하이 템플러",  cost=270,  dmg=42,  cd=1.80, range=11.0, air=True,  splash=2.3, style="storm", tier=2, hp=100, armor=1, desc="사이오닉 스톰 — 넓은 범위 마법"),
    dict(key="tank",        name="시즈 탱크",    cost=290,  dmg=68,  cd=2.00, range=18.0, air=False, splash=1.5, style="splash", tier=3, hp=320, armor=4, desc="초장거리 광역 포격 · 물량 학살"),
    dict(key="lurker",      name="러커",         cost=255,  dmg=40,  cd=1.30, range=9.0,  air=False, splash=0.0, style="line", tier=3, hp=160, armor=2, desc="직선 관통 가시"),
    dict(key="reaver",      name="리버",         cost=340,  dmg=90,  cd=2.10, range=13.0, air=False, splash=2.0, style="scarab", tier=3, hp=260, armor=3, desc="스캐럽 강력 스플래시"),
    dict(key="archon",      name="아콘",         cost=350,  dmg=52,  cd=0.90, range=8.0,  air=True,  splash=1.1, style="splash", tier=3, hp=260, armor=2, desc="플라즈마 광역"),
    dict(key="guardian",    name="가디언",       cost=400,  dmg=75,  cd=2.00, range=16.0, air=True,  splash=1.6, style="splash", tier=3, hp=240, armor=3, desc="초장거리 폭격"),
    dict(key="torrasque",   name="토라스크",     cost=420,  dmg=85,  cd=1.20, range=3.8,  air=False, splash=1.4, style="splash", tier=3, hp=600, armor=5, desc="거대 울트라 — 근접 학살"),
    dict(key="rayner",      name="짐 레이너",    cost=560,  dmg=70,  cd=0.45, range=13.0, air=True,  splash=0.0, style="single", tier=4, hp=500, armor=4, desc="테란 영웅 — 초고속 저격"),
    dict(key="kerrigan",    name="케리건",       cost=660,  dmg=110, cd=0.70, range=10.5, air=True, splash=1.0, style="splash", tier=4, hp=550, armor=4, desc="저그 여왕 — 광역 사이오닉"),
    dict(key="battlecruiser", name="배틀크루저", cost=790,  dmg=120, cd=1.40, range=16.0, air=True, splash=1.8, style="splash", tier=4, hp=800, armor=5, desc="테란 제독함 — 대함 폭격"),
]
SIDX = {s["key"]: i for i, s in enumerate(SHOP)}
SHOP_TIERS = {t: [i for i, s in enumerate(SHOP) if s["tier"] == t] for t in (1, 2, 3, 4)}

# ---------------------------------------------------------------------------
# 5.0 — 1~4구역 유닛 세트(비콘) · 업그레이드 건물
#   · 편성(4회): 1구역 → 2구역 → 3구역 → 4구역 순서로 각 구역의 세트 1개를 고른다
#   · 각 세트 = 5기 (섹터 한도 5기와 같다) — 고른 즉시 해당 섹터에 자동 배치
#   · 성장: 전투 보상(킬·라운드 돌파)으로 얻은 자원만으로 업그레이드 건물 4동에서 8종 업글
# ---------------------------------------------------------------------------
SET_UNITS_PER_SET = 5
SELECT_SETS = [
    # 1구역 — 입구에서 첫 코너(오른쪽 위). 초반부터 바로 부딪히는 자리
    [
        dict(id="fire", name="화염 방화 소대", tag="테란", units=[("marine", 2), ("firebat", 2), ("ghost", 1)],
             desc="마린·파이어뱃·고스트 — 사거리 화력 + 근접 화염 스플래시"),
        dict(id="zealot", name="질럿 선봉대", tag="프로토스", units=[("zealot", 3), ("dragoon", 2)],
             desc="질럿 3 + 드라군 2 — 단단한 앞줄 근접과 긴 사거리"),
        dict(id="hydra", name="히드라 사격대", tag="저그", units=[("hydralisk", 3), ("marine", 2)],
             desc="히드라 3 + 마린 2 — 지상/공중 모두 사격"),
        dict(id="vulture", name="벌쳐 기동대", tag="테란", units=[("vulture", 3), ("marine", 1), ("firebat", 1)],
             desc="벌쳐 3 — 초고속 연사로 물량을 갈아낸다"),
    ],
    # 2구역 — 왼쪽 아래 코너
    [
        dict(id="dragoon", name="드라군 방진", tag="프로토스", units=[("dragoon", 3), ("zealot", 2)],
             desc="드라군 3 + 질럿 2 — 사거리와 체력의 균형"),
        dict(id="mech", name="기계화 소대", tag="테란", units=[("goliath", 2), ("vulture", 2), ("tank", 1)],
             desc="골리앗·벌쳐·시즈 탱크 — 광역 포격 중심"),
        dict(id="dark", name="다크 기습조", tag="프로토스", units=[("darktemplar", 2), ("zealot", 2), ("dragoon", 1)],
             desc="다크 템플러 2 — 근접 스플래시 베기"),
        dict(id="mutal", name="뮤탈 폭격대", tag="저그", units=[("mutalisk", 3), ("hydralisk", 2)],
             desc="뮤탈 3 — 공중 연쇄 스플래시"),
    ],
    # 3구역 — 왼쪽 안쪽 코너
    [
        dict(id="lurker", name="러커 매복조", tag="저그", units=[("lurker", 2), ("hydralisk", 2), ("zergling", 1)],
             desc="러커 2 — 통로를 따라 늘어선 적을 직선 관통"),
        dict(id="siege", name="시즈 포격대", tag="테란", units=[("tank", 2), ("goliath", 2), ("vulture", 1)],
             desc="시즈 탱크 2 — 초장거리 광역 포격"),
        dict(id="reaver", name="리버 포격대", tag="프로토스", units=[("reaver", 2), ("dragoon", 2), ("zealot", 1)],
             desc="리버 2 — 스캐럽 강력 스플래시"),
        dict(id="archon", name="아콘 광역대", tag="프로토스", units=[("archon", 2), ("hightemplar", 1), ("dragoon", 2)],
             desc="아콘 2 + 하이 템플러 — 플라즈마 광역과 스톰"),
    ],
    # 4구역 — 코어 앞 마지막 코너
    [
        dict(id="storm", name="스톰 성소", tag="프로토스", units=[("hightemplar", 2), ("archon", 2), ("zealot", 1)],
             desc="하이 템플러 2 — 방어 무시 사이오닉 스톰(보스 카운터)"),
        dict(id="ultra", name="울트라 수호대", tag="저그", units=[("torrasque", 2), ("hydralisk", 3)],
             desc="토라스크 2 + 히드라 3 — 거대 근접 학살"),
        dict(id="hero", name="지휘관 결전조", tag="영웅", units=[("rayner", 1), ("kerrigan", 1), ("archon", 1), ("marine", 2)],
             desc="짐 레이너·케리건 — 영웅 2기와 함께하는 결전 편성"),
        dict(id="fleet", name="함대 수호대", tag="테란", units=[("battlecruiser", 1), ("goliath", 2), ("marine", 2)],
             desc="배틀크루저 — 대함 광역 폭격"),
    ],
]
SELECT_SETS_NET = [
    [dict(i=j, id=s["id"], n=s["name"], tag=s["tag"], d=s["desc"],
          u=[[SIDX[k], c] for k, c in s["units"]]) for j, s in enumerate(opts)]
    for opts in SELECT_SETS
]

UPG_KINDS = ("weapon", "crit", "armor", "vital", "adrenal", "special", "supply", "buff")
UPG_NAME = {"weapon": "공격력", "crit": "화력", "armor": "방어력", "vital": "체력",
            "adrenal": "공속", "special": "특수", "supply": "인구수 확장", "buff": "보급 버프"}

# 업그레이드 건물 4동 — 건물을 클릭하면 그 건물의 업그레이드 버튼이 커맨드 카드에 뜨고,
# 전투 보상으로 얻은 자원(미네랄)만으로 공/방/특수 스탯을 올린다.
BUILDINGS = [
    dict(id="armory", name="테란 아머리", short="테란 아머리", eng="Armory", race="terran", ups=["weapon", "crit"],
         desc="공격력(+12%/Lv) · 화력(치명타 확률/피해)"),
    dict(id="evo", name="에볼루션 챔버", short="에볼루션 챔버", eng="Evolution Chamber", race="zerg", ups=["armor", "vital"],
         desc="방어력(받는 피해·생명 건물 피해 감소) · 체력(+8%/Lv)"),
    dict(id="cyber", name="사이언스 퍼실리티", short="사이언스 퍼실리티", eng="Science Facility", race="protoss", ups=["adrenal", "special"],
         desc="공속(공격 속도 +6%/Lv) · 특수(스톰·광역·관통 피해/반경)"),
    dict(id="pylon", name="프로토스 코어·파일런", short="프로토스 코어·파일런", eng="Protoss Core / Pylon", race="protoss", ups=["supply", "buff"],
         desc="인구수 확장(+5 · 전군 체력 +4%) · 보급 버프(재생·받는 피해 감소)"),
]
BUILDINGS_NET = [dict(i=i, id=b["id"], n=b["name"], s=b["short"], e=b["eng"], r=b["race"], ups=b["ups"], d=b["desc"])
                 for i, b in enumerate(BUILDINGS)]


def building_of_up(kind):
    """업그레이드 종류 → 건물 인덱스(0~3). 없으면 0."""
    for i, b in enumerate(BUILDINGS):
        if kind in b["ups"]:
            return i
    return 0

BASE_HP = 1000.0         # 중앙 생명 건물(본진) 체력 — 0이 되면 패배
START_MIN = 0            # 5.0: 시작 자원 0 — 전투 보상(킬·라운드 돌파)으로만 자원을 얻는다
START_CIV = 0            # 5.0: 일꾼 없음 (구 세이브 호환 필드만 유지)
GAS_TO_MIN = 3          # 구(가스) 재화 → 미네랄 단일 재화 환산율 (옛 세이브 호환)
PASSIVE_INCOME = 0.0     # 5.0: 패시브 수입 없음 — 전투 보상만
CIV_INCOME = 0.0         # 5.0: 일꾼 수입 없음
PREP_FIRST = 25.0
PREP_NEXT = 16.0
def kill_minerals(spec, m=None):
    """킬 미네랄 — 원작 23라운드 대물량(총 11,680기)에 맞춰 인플레가 안 나게 65%로 낮췄다."""
    g = int(round(spec["min"] * KILL_MIN_MUL))
    if m is not None and getattr(m, "elite", 0):
        g *= 3
    return max(1, g)


WAVE_MAX = 23            # Round 1 ~ Final 23 — 원작 《개인 물량 막기 1 A2.3 hell》 23웨이브
TICK = 0.05
SAVE_VERSION = 11        # v11: 80×56 대확장 전장(섹터 좌표 변경) — 옛 세이브(v10)는 새 판으로 안전 리셋(최고 기록 유지)
SPEED_SCALE = 2.85       # 80×56 대확장 통로 길이(≈2.29배)에 맞춘 적 교전 이동속도 배율 — 교전 구역에서의 체감·밸런스를 기존과 동일하게 유지
SPAWN_INT_EARLY = 0.060  # (호환용) 초반 스폰 간격(초)
SPAWN_INT_LATE = 0.012   # (호환용) 후반 스폰 간격(초)
SPAWN_CAP = 47           # 원작 TRIG "Bring at most 47 AnyUnit" — 동시에 살아 있는 적 상한
SPAWN_BURST = 12         # 원작 "N Wave" 1배치 = 11 + 1 = 12기
SPAWN_BURST_INT = 0.22   # 배치 사이 간격(초) — 상한 밑으로 내려가면 12기씩 쫰아 나온다
CIV_PER_KILLS = 14
ARMOR_STEP = 0.055       # 방어력 업글 1레벨당 생명 건물 피해 -5.5%
MAX_ARMOR_LV = 10
MAX_WEAPON_LV = 15
MAX_ADRENAL_LV = 10
MAX_CRIT_LV = 10         # 화력(치명타) 업글 최대
MAX_LUCK_LV = 0          # (삭제된 뽑기 확률 업글 — 호환용 0)
MAX_VITAL_LV = 10        # 체력 업글 최대 (에볼루션 챔버)
MAX_SPECIAL_LV = 10      # 특수 업글 최대 (사이언스 퍼실리티 — 스톰·광역·관통)
MAX_BUFF_LV = 8          # 보급 버프 업글 최대 (프로토스 코어·파일런 — 재생·피해 감소)
MAX_SUPPLY_LV = 5        # 인구수 확장 업글 최대 (20 → 45)
SUPPLY_START = 20        # 시작 인구수 상한 (4세트 × 5기 = 20기)
SUPPLY_STEP = 5          # 인구수 확장 1레벨당 +5
SUPPLY_MAX = 45          # 인구수 최대 상한 (추가 뽑기 최대 25기)
GACHA_COST = 120         # 정비 시간 추가 뽑기 1회 비용 (미네랄)
GACHA_TH = ((1, 0.50), (2, 0.82), (3, 0.98), (4, 1.01))   # 추가 뽑기 등급 확률 누적 임계값
SELL_RATE = 0.6          # 판매·중복정리 환급률 (상점 가격 기준)
KILL_MIN_MUL = 0.65      # 킬 보상 배율 — 물량 6.5배(1,801→11,680기)에 맞춰 킬 미네랄을 낮춰 인플레 방지
SURGE_DMG = 0.014        # 웨이브 n마다 적의 생명 건물 공격력 +1.4%
# 5.0 밸런스 — 4회 편성(총 20기) + 업그레이드만으로 15라운드를 막을 수 있게 보정
ALLY_HP_MUL = 1.10       # 아군 유닛 최대 체력 배율
ALLY_DMG_MUL = 1.05      # 아군 유닛 공격력 배율
VITAL_STEP = 0.08        # 체력 업글 1레벨당 최대 체력 +8%
SPECIAL_STEP = 0.07      # 특수 업글 1레벨당 스톰·광역·관통 피해/반경 +7%
SPECIAL_PIERCE = 1.5     # 특수 업글 1레벨당 모든 공격의 적 방어력 관통 -1.5
BUFF_DR = 1.5            # 보급 버프 1레벨당 아군이 받는 피해 -1.5
BUFF_REGEN = 0.0012      # 보급 버프 1레벨당 자동 재생 +0.12%/s
SUPPLY_HP_STEP = 0.04    # 인구수 확장 1레벨당 전군 최대 체력 +4%
ALLY_DMG_GROWTH = 0.05    # 웨이브 n마다 적이 아군 유닛에게 주는 피해 +5%
BLOCK_R = 1.30           # 적을 멈춰 세우는 아군 유닛 저지 반경(타일) — 5칸 통로(레인 ±1.85)에서 1기는 중앙만 막고, 5×5 섹터에 2~3기를 가로로 세우면 길목이 꽉 막힌다
BLOCK_BACK = 0.65        # 진행 방향으로 이미 이만큼 지나친 적도 뒤에서 끌어당겨 교전(헛되이 새지 않게)
MAX_ATTACKERS = 4        # 한 아군 유닛을 동시에 때릴 수 있는 적 수(앞줄) — 대물량에서 길막이 뚫리지 않으려면 방어 업글이 필요하다
MELEE_R = 4.0            # 이 사거리 이하는 근접(칼·발톱·이빨) 공격 — 투사체 없이 붙어서 때린다
ENEMY_SHOT_MAX = 2       # 한 틱에 내보내는 적 원거리 사격 이펙트 상한(수백 기가 쏠 때 폭주 방지)
ENEMY_RNG_MUL = 0.55     # 적 원거리 사거리 보정 — 원작 유닛 사거리(위 rng)를 이 맵 적 교전 거리로 줄여 쓴다
ALLY_HEAL_ON_CLEAR = 0.15  # 웨이브 클리어 시 생존 유닛 최대 체력 15% 회복
MAX_UNITS = SUPPLY_MAX   # 하드 상한(인구수 최대 40기 — 실제 제한은 supply_cap())

RACES = ["zerg", "terran", "protoss"]
COLORS = 8

# ---------------------------------------------------------------------------
# 15 라운드 (Round 1 ~ Final 15) — 압축·고밀도 물량
#   · 각 라운드는 같은 종류의 적만 대량으로 쏟아진다 (1라운드 = 적 1종 단일 물량)
#   · 5 · 10 · 15 라운드 = 보스(elite = 거대 체력·큰 스프라이트·방어력 보너스) + 같은 계열 물량
#   · Final 15 = 영웅 아콘 최종 보스 + 아콘 대물량
# ---------------------------------------------------------------------------
STAGES = {
    1:  dict(name="공생충 물량", comp=[("broodling", 480)]),
    2:  dict(name="저글링 물량", comp=[("zergling", 480)]),
    3:  dict(name="히드라 무리", comp=[("hydralisk", 480)]),
    4:  dict(name="질럿 돌격", comp=[("zealot", 480)]),
    5:  dict(name="드라군 대형", comp=[("dragoon", 480)]),
    6:  dict(name="골리앗 부대", comp=[("goliath", 480)]),
    7:  dict(name="집정관 광역", comp=[("archon", 480)]),
    8:  dict(name="시즈 포격", comp=[("siegetank", 480)]),
    9:  dict(name="울트라 돌격", comp=[("ultralisk", 480)]),
    10: dict(name="포식자 습격", comp=[("devouring_one", 480)]),
    11: dict(name="추적 도살자", comp=[("hunter_killer", 1120)]),
    12: dict(name="아이어 광전사", comp=[("fenix_zealot", 480)]),
    13: dict(name="불멸자 돌격", comp=[("fenix_dragoon", 480)]),
    14: dict(name="암흑 기사", comp=[("darktemplar", 480)]),
    15: dict(name="스파르타 중대", comp=[("alan_goliath", 480)]),
    16: dict(name="공성 파괴단", comp=[("edmund_tank", 480)]),
    17: dict(name="토라스크", comp=[("torrasque", 480)]),
    18: dict(name="사라 케리건", comp=[("kerrigan_ghost", 480)]),
    19: dict(name="황혼 집정관", comp=[("twilight_archon", 480)]),
    20: dict(name="심판관", comp=[("tassadar", 480)]),
    21: dict(name="감염된 케리건", comp=[("infested_kerrigan", 480)]),
    22: dict(name="감염된 듀란", comp=[("infested_duran", 480)]),
    23: dict(name="Final 23 · 짐 레이너", comp=[("jim_vulture", 480)], final=True),
}


def stage_info(n):
    st = STAGES.get(n)
    label = ("Final %d" % WAVE_MAX) if n >= WAVE_MAX else ("Round %d" % max(1, n))
    if st:
        return dict(name=st["name"], mini=bool(st.get("mini")), boss=bool(st.get("boss")),
                    final=bool(st.get("final") or st.get("boss_final")), round=int(n), label=label)
    return dict(name=f"무한 웨이브 {n}", mini=(n % 5 == 0), boss=(n % 5 == 0), final=False, round=int(n), label=label)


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
        comp = [("ultralisk", 30 + over * 4), ("archon", 40 + over * 4),
                ("hydralisk", 70 + over * 6), ("mutalisk", 40 + over * 4)]
    for k, cnt, _hm, _sc, _ab in _boss_def(n):
        comp.append(k if False else (k, cnt))
    return comp


def horde_mul(n):
    """(구) 스테이지 물량 배율 — 이제 수량은 STAGES 에 직접 적는다(호환용 1.0)."""
    return 1.0


def wave_scale(n):
    """라운드별 적 개체 체력 배율 — 원작 UNIx 스탯(위 MONSTERS)에 23라운드 난이도 경사를 얹는다.
    1라운드 ×1.0 → Final 23 ×8.7 (스마트 봇 기준 5편성 × 3시드 전遮 클리어, 방치 패배)."""
    return 1.0 + 0.35 * max(0, n - 1)


def stage_hp(n):
    """스테이지 총 체력(원작 23라운드 · UNIx 스탯 반영)."""
    sc = wave_scale(n)
    total = 0.0
    for k, c in _wave_def(n):
        hp = MONSTERS[k]["hp"] + MONSTERS[k].get("shield", 0)
        total += hp * c * min(sc, 5.0)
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
            "weapon": 0, "armor": 0, "adrenal": 0, "crit": 0, "vital": 0, "special": 0,
            "luck": 0, "supply": 0, "buff": 0, "speed": 1,
            "civ": START_CIV, "kills": 0, "tickets": 0, "picks": [-1, -1, -1, -1], "units": [],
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
    raw_picks = save.get("picks") if isinstance(save.get("picks"), (list, tuple)) else []
    picks = []
    for i in range(4):
        try:
            v = int(raw_picks[i]) if i < len(raw_picks) else -1
        except Exception:
            v = -1
        if v < 0 or v >= len(SELECT_SETS[i]):
            v = -1
        picks.append(v)
    # 편성은 1→2→3→4 순서 — 중간에 비면 뒤쪽 선택은 버린다
    hole = False
    for i in range(4):
        if picks[i] < 0:
            hole = True
        elif hole:
            picks[i] = -1
    return {
        "v": SAVE_VERSION,
        "stage": stage,
        "best": _num(save.get("best"), 0, 999, max(0, stage - 1)),
        "lives": _num(save.get("lives"), 1, int(BASE_HP), int(BASE_HP)),
        "minerals": _num(save.get("minerals"), 0, 99999, START_MIN),
        "weapon": _num(save.get("weapon"), 0, MAX_WEAPON_LV, 0),
        "armor": _num(save.get("armor"), 0, MAX_ARMOR_LV, 0),
        "adrenal": _num(save.get("adrenal"), 0, MAX_ADRENAL_LV, 0),
        "crit": _num(save.get("crit"), 0, MAX_CRIT_LV, 0),
        "vital": _num(save.get("vital"), 0, MAX_VITAL_LV, 0),
        "special": _num(save.get("special"), 0, MAX_SPECIAL_LV, 0),
        "luck": 0,
        "supply": _num(save.get("supply"), 0, MAX_SUPPLY_LV, 0),
        "buff": _num(save.get("buff"), 0, MAX_BUFF_LV, 0),
        "speed": _num(save.get("speed"), 1, 3, 1),
        "civ": 0,
        "kills": _num(save.get("kills"), 0, 10 ** 7, 0),
        "tickets": _num(save.get("tickets"), 0, 999, 0),
        "picks": picks,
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

    발판 구분 없이 **전장 바닥 어디에든** 설 수 있으며, 적 행군로 앞에 선 유닛은
    체력·방어력으로 적의 진격을 직접 가로막는다(길막·몸빵). HP가 0이 되면 사망 모션과 함께 제거된다.
    """
    __slots__ = ("id", "key", "x", "y", "cd", "aim", "kills", "hp", "maxhp", "armor", "hit", "focus")

    def __init__(self, uid, key, x, y, hp_ratio=1.0, hp_mult=1.0):
        spec = SHOP[SIDX[key]]
        self.id = uid
        self.key = key
        self.x = x
        self.y = y
        self.cd = 0.0
        self.aim = 0.0
        self.kills = 0
        self.maxhp = float(spec.get("hp", 80)) * ALLY_HP_MUL * max(0.2, float(hp_mult))
        self.hp = self.maxhp * max(0.05, min(1.0, hp_ratio))
        self.armor = float(spec.get("armor", 0))
        self.hit = 0.0            # 최근 피격 표시(클라이언트 붉은 깜빡임)
        self.focus = 0            # 일점사 대상 몬스터 id (0 = 없음)


# 5칸 통로를 고르게 채우는 좌우 오프셋 슬롯(타일) — 스폰 순서대로 교차 배정 (최대 ±1.65 < CL_OFFSET_MAX 1.85)
LANE_SLOTS = (-1.65, 1.65, -1.1, 1.1, -0.55, 0.55, 0.0)


class Monster:
    __slots__ = ("id", "ti", "hp", "maxhp", "shield", "maxshield", "speed",
                 "x", "y", "dirx", "diry", "s", "lane", "lane_t", "dmg", "att",
                 "adps", "sc", "elite", "tgt", "arm_bonus", "rng", "shot_cd")

    def __init__(self, mid, ti, wave, pos=None, elite_mul=1.0, scale=1.0, arm_bonus=0):
        self.id = mid
        self.ti = ti
        spec = MONSTERS[MTYPES[ti]]
        sc = wave_scale(wave)
        if spec.get("boss") and elite_mul != 1.0:
            # (구 보스) 보스는 기본 체력이 이미 크므로 체력 배율을 완만하게 키운다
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
        if spec["air"]:
            # 공중 적은 길막을 지나쳐 코어를 괴롭히지만, 지상처럼 건물을 부수지는 못한다
            self.dmg *= 0.45
        # 아군 유닛에게 주는 피해(초당) — 통로를 막은 유닛을 갉아먹는 힘
        self.adps = float(spec.get("dps", 10)) * (1.0 + ALLY_DMG_GROWTH * max(0, wave - 1)) * float(elite_mul) ** 0.25
        # 입구 통로 폭 전체에 흩어져 스폰 — 통로 중앙선 위 진행거리(s) + 좌우 오프셋(lane).
        # 7개 레인 슬롯을 교차 배정해 5칸 통로를 한쪽 벽에 붙지 않고 고르게 채운다.
        self.s = random.uniform(0.15, 2.10)
        lane0 = LANE_SLOTS[mid % len(LANE_SLOTS)] + random.uniform(-0.07, 0.07)
        self.lane = max(-CL_OFFSET_MAX, min(CL_OFFSET_MAX, lane0))
        self.lane_t = self.lane
        self.x, self.y, self.dirx, self.diry = centerline_sample(self.s, self.lane)
        if pos is not None:                       # (테스트 호환) 명시 좌표가 오면 그대로 둔다
            self.x, self.y = pos
        self.att = 0                              # 0=행군 / 1=생명 건물 공격 / 2=아군 유닛 공격
        self.tgt = 0                              # 공격 중인 아군 유닛 id
        self.rng = round(float(spec.get("rng", 0.0)) * ENEMY_RNG_MUL, 2) if not spec.get("air") else 0.0   # 원거리 사거리(타일), 0=근접
        self.shot_cd = random.uniform(0.0, 0.6)   # 적 원거리 사격 이펙트 간격


# ----------------------------------------------------------------------------
# 세션 — 개인 물량막기
#   · 맵 중앙 '생명 건물'(hp/lives)이 적에게 공격당한다. 0이 되면 패배.
#   · 유닛은 뽑기/상점으로 사서 벽이 아닌 회색 전장 바닥 어디에든 배치(발판 구분 없음).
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
        self.watch_id = None              # 관전 중인 다른 플레이어 세션 id (None = 내 구역)
        self.watch_nick = None
        self.reset()

    # -- 상태 -----------------------------------------------------------
    def reset(self):
        self.lives = BASE_HP              # 중앙 생명 건물 HP (0이 되면 패배)
        self.max_lives = BASE_HP
        self.minerals = float(START_MIN)
        self.civ = START_CIV              # 일꾼(5.0에서는 없음 — 호환 필드)
        self.kills = 0
        self.kills_to_civ = 0
        self.stage = 0
        self.alive = False
        self.started = False
        self.units = {}
        self.fallen = []                  # 전사한 병력 (key, gx, gy) — 라운드 돌파 시 복귀
        self.picks = [-1, -1, -1, -1]     # 1~4구역 비콘 선택: 세트 인덱스 (-1 = 미선택)
        self.weapon = 0
        self.armor_lv = 0
        self.adrenal = 0
        self.crit = 0                     # 화력(치명타) 업글
        self.vital = 0                    # 체력 업글
        self.special = 0                  # 특수 업글 (스톰·광역·관통)
        self.buff = 0                     # 보급 버프 업글 (재생·피해 감소)
        self.luck = 0                     # (삭제된 뽑기 확률 호환 필드)
        self.supply = 0                   # 인구수 확장 업글 레벨 (20 → 40)
        self.speed = 1                    # 1x / 2x / 3x 배속
        self.push_cd = 0.0                # [강제 이동/정리] 쿨다운
        self.queue = []
        self.monsters = []
        self.bosses = []
        self.boss_left = {}
        self.spawn_t = 0.0
        self.spawn_interval = 0.7
        self.tower_ver = 0                # 유닛/상태 변경 버전 (클라이언트 갱신용)
        self.prep = PREP_FIRST
        self.wave_active = False
        self.over = False
        self.victory = False
        self.dead_at = None
        self.last_unit_id = 0
        self.char_seq = 1
        self.events = []
        self.ev_seq = 0
        self.cleared = 0
        self.path = list(PATH_POINTS)     # 고정 행군 중앙선 (타워 없음 → 안 변한다)
        self.path_ver = 1
        self.auto_start = False           # 기본: 수동 시작(정비 대기)
        self.ready = False                # 정비 완료 — 플레이어의 시작 명령을 기다리는 상태
        self.tickets = 0                  # 원작 "선택권" — 라운드 돌파마다 1장씩 적립 (추가 뽑기/도박에 사용)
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
        """플레이어가 [라운드 시작]을 눌렀을 때 다음 웨이브를 시작한다."""
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "이미 웨이브가 진행 중입니다"
        if not self.picks_done():
            n = sum(1 for p in self.picks if p >= 0)
            return "1~4구역 유닛 세트를 모두 선택하세요 (현재 %d/4 — 💠 유닛 선택 구역에서 비콘을 클릭)" % n
        self.ready = False
        self.prep = PREP_NEXT
        self.next_stage()
        return None

    # -- 5.0 편성: 1→2→3→4구역 비콘(유닛 세트) 선택 ----------------------
    def picks_done(self):
        return all(p >= 0 for p in self.picks)

    def next_pick_sector(self):
        """지금 선택할 차례인 구역(1~4). 4회 모두 마쳤으면 0."""
        for i, p in enumerate(self.picks):
            if p < 0:
                return i + 1
        return 0

    def picked_count(self):
        return sum(1 for p in self.picks if p >= 0)

    def _spawn_set_unit(self, key, sector):
        """고른 세트의 유닛 1기를 해당 섹터 빈 타일에 자동 배치 (뒤쪽에 고르게 퍼지게)."""
        if sector not in SECTOR_TILES:
            return None
        cands = [(gx, gy) for (gx, gy) in SECTOR_TILES[sector] if not self.unit_at(gx, gy)]
        if not cands:
            return None
        ss = [TILE_S.get((gx, gy), 0.0) for gx, gy in SECTOR_TILES[sector]]
        lo, hi = min(ss), max(ss)
        span = max(1e-6, hi - lo)
        taken = [(u.x, u.y) for u in self.units.values()]
        best = None
        for gx, gy in cands:
            sv = TILE_S.get((gx, gy), 0.0)
            late = 0.50 + 0.50 * min(1.0, max(0.0, (sv - lo) / span))   # 섹터 뒤쪽(다음 섹터·코어 쪽) 선호
            cx, cy = gx + 0.5, gy + 0.5
            dmin = min([(cx - ux) ** 2 + (cy - uy) ** 2 for ux, uy in taken] or [9.0])
            score = late * (1.2 + min(dmin, 5.0))
            if best is None or score > best[0]:
                best = (score, gx, gy)
        gx, gy = best[1], best[2]
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5, 1.0, self.unit_hp_mult())
        self.units[u.id] = u
        return u

    def pick(self, sector=None, set_idx=None):
        """비콘(유닛 세트) 선택 — 1구역→2구역→3구역→4구역 순서로 각 1회, 총 4회."""
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "전투 중에는 편성(비콘 선택)을 바꿀 수 없습니다"
        nxt = self.next_pick_sector()
        if nxt == 0:
            return "이미 1~4구역 편성이 완료되었습니다 (총 4회 선택 완료)"
        try:
            sec = int(sector) if sector is not None else nxt
        except Exception:
            sec = nxt
        if not (1 <= sec <= 4):
            sec = nxt
        if sec != nxt:
            if self.picks[sec - 1] >= 0:
                return "%d구역은 이미 선택했습니다 — 지금은 %d구역 차례입니다" % (sec, nxt)
            return "편성은 1구역 → 2구역 → 3구역 → 4구역 순서입니다 (지금은 %d구역)" % nxt
        try:
            si = int(set_idx)
        except Exception:
            si = -1
        opts = SELECT_SETS[sec - 1]
        if si < 0 or si >= len(opts):
            return "%d구역에 없는 유닛 세트입니다" % sec
        s = opts[si]
        total = sum(c for _k, c in s["units"])
        if self.sector_count(sec) + total > self.sector_cap():
            return "섹터 %d에 자리가 부족합니다 (%d/%d)" % (sec, self.sector_count(sec), self.sector_cap())
        self.picks[sec - 1] = si
        placed = []
        for key, cnt in s["units"]:
            for _ in range(cnt):
                u = self._spawn_set_unit(key, sec)
                if u is not None:
                    placed.append(u)
                    self.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": SIDX[u.key]})
        self.tower_ver += 1
        self.emit({"k": "pick", "sec": sec, "set": si, "name": s["name"],
                   "units": [SHOP[SIDX[k]]["name"] for k, c in s["units"] for _ in range(c)],
                   "n": len(placed), "done": 1 if self.picks_done() else 0,
                   "next": self.next_pick_sector()})
        return None

    def revive_fallen(self):
        """라운드 돌파 시 전사한 병력 복귀 — 4회 편성한 세트가 유지된다."""
        if not self.fallen:
            return 0
        need = list(self.fallen)
        self.fallen = []
        n = 0
        for key, gx, gy in need:
            sec = sector_of(gx, gy)
            pos = None
            if in_bounds(gx, gy) and is_unitable(gx, gy) and not self.unit_at(gx, gy):
                pos = (gx, gy)
            else:
                cands = [(TILE_S.get((x, y), 0.0), x, y) for (x, y) in SECTOR_TILES.get(sec, [])
                         if not self.unit_at(x, y)]
                if not cands:
                    cands = [(TILE_S.get((x, y), 0.0), x, y) for s2 in (1, 2, 3, 4)
                             for (x, y) in SECTOR_TILES[s2] if not self.unit_at(x, y)]
                if not cands:
                    self.fallen.append((key, gx, gy))
                    continue
                cands.sort(key=lambda q: (abs(q[1] - gx) + abs(q[2] - gy), -q[0]))
                pos = (cands[0][1], cands[0][2])
            u = Ally(self.next_unit_id(), key, pos[0] + 0.5, pos[1] + 0.5, 1.0, self.unit_hp_mult())
            self.units[u.id] = u
            self.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": SIDX[u.key]})
            n += 1
        if n:
            self.tower_ver += 1
            self.emit({"k": "revive", "n": n})
        return n

    def next_wave_info(self):
        """정비 시간에 입구에 미리 보여줄 다음 라운드 정보(대표 적·수량·배지)."""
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
            "sname": info["name"], "label": info["label"],
            "comp": [f"{MONSTERS[k]['name']} x{c}" for k, c in comp],
        }

    def emit(self, ev):
        self.ev_seq += 1
        ev["s"] = self.ev_seq
        self.events.append(ev)
        if len(self.events) > 300:
            del self.events[:150]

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
        if not in_bounds(gx, gy) or LAYOUT[gy][gx] == '#':
            return "절벽 벽에는 배치할 수 없습니다 — 회색 전장 바닥을 고르세요"
        if sector_of(gx, gy) not in (1, 2, 3, 4):
            return "유닛은 1~4번 코너 섹터(녹색 정사각형)에만 배치할 수 있습니다"
        if not is_unitable(gx, gy):
            return "이 코너 타일에는 배치할 수 없습니다"
        if self.unit_at(gx, gy):
            return "이미 유닛이 있습니다"
        return None

    def supply_cap(self):
        """현재 최대 인구수 — 시작 20, 인구수 확장 업글 1레벨당 +5 (최대 40)."""
        return min(SUPPLY_MAX, SUPPLY_START + SUPPLY_STEP * self.supply)

    def supply_used(self):
        """현재 사용 인구수 (유닛 1기당 1)."""
        return len(self.units)

    def unit_hp_mult(self):
        """체력 업글(×1.08/Lv) · 인구수 확장(+4%/Lv)을 반영한 아군 최대 체력 배율."""
        return (1.0 + VITAL_STEP) ** self.vital * (1.0 + SUPPLY_HP_STEP * self.supply)

    def scale_ally_hp(self, factor):
        """업그레이드로 전 아군 최대 체력을 같은 비율로 올린다 (현재 HP 비율 유지)."""
        for u in self.units.values():
            u.maxhp *= factor
            u.hp = min(u.maxhp, u.hp * factor)

    def _supply_err(self):
        if len(self.units) >= self.supply_cap():
            return "인구 부족 — 프로토스 코어·파일런의 인구수 확장 업그레이드 필요 (인구 %d/%d)" % (len(self.units), self.supply_cap())
        return None

    # -- 섹터 1/2/3/4 배치 한도 --------------------------------------------
    def sector_cap(self):
        """섹터별 최대 배치 유닛 수 — max(5, ceil(최대 인구수 / 4)). 기본 17 → 5기, 최대 40 → 10기."""
        return sector_cap_for(self.supply_cap())

    def sector_counts(self):
        """섹터별 현재 배치 유닛 수 {1:.., 2:.., 3:.., 4:..}."""
        c = {1: 0, 2: 0, 3: 0, 4: 0}
        for u in self.units.values():
            sx = sector_of(int(u.x), int(u.y))
            if sx in c:
                c[sx] += 1
        return c

    def sector_count(self, sec):
        return self.sector_counts().get(sec, 0)

    def sector_free(self, sec):
        return self.sector_count(sec) < self.sector_cap()

    def _pick_free_sector(self, prefer=4):
        """자리가 남은 섹터 중 유닛이 가장 적은 곳 (동률이면 prefer 쪽/뒤 섹터 우선)."""
        cap = self.sector_cap()
        c = self.sector_counts()
        order = sorted((1, 2, 3, 4), key=lambda k: (c[k], abs(k - prefer), -k))
        for k in order:
            if c[k] < cap:
                return k
        return None

    def _sector_full_err(self, sec):
        c = self.sector_count(sec) if sec else 0
        cap = self.sector_cap()
        if sec in (1, 2, 3, 4) and c >= cap:
            return "섹터 %d: 가득 찼습니다 (%d/%d) — 다른 섹터를 선택하거나 판매·인구수 확장으로 자리를 확보하세요" % (sec, c, cap)
        return None

    def summon(self, key, gx, gy):
        """5.0: 상점 소환(무한 미네랄 뽑기)은 제거 — 유닛은 1~4구역 비콘(세트)으로만 편성한다."""
        return "5.0 개편 — 유닛은 💠 유닛 선택 구역의 비콘(세트)에서만 편성합니다 (상점 소환 없음)"

    def move_unit(self, uid, gx, gy):
        """선택한 아군 유닛을 빈 전장 타일로 재배치 — 앞줄로 올려 길을 막을 수 있다."""
        return self.move_units([uid], gx, gy)

    def move_units(self, ids, gx, gy):
        """선택한 아군 유닛 여러 기를 목표 타일(과 주변 빈 타일)로 즉시 이동.

        첫 유닛은 목표 타일에, 나머지는 목표에 가까운 빈 전장 타일에 차례로 배치된다.
        """
        us = [self.units[i] for i in ids if i in self.units]
        if not us:
            return "유닛을 선택하세요"
        sel = {u.id for u in us}
        if (gx, gy) in ((SPAWN[0], SPAWN[1]), (EXIT[0], EXIT[1])):
            return "입구·코어 바로 위에는 배치할 수 없습니다"
        if not in_bounds(gx, gy) or LAYOUT[gy][gx] == '#':
            return "절벽 벽에는 이동할 수 없습니다"
        if sector_of(gx, gy) not in (1, 2, 3, 4):
            return "유닛은 1~4번 코너 섹터(녹색 정사각형)로만 이동할 수 있습니다"
        if not is_unitable(gx, gy):
            return "이 코너 타일에는 이동할 수 없습니다"
        other = self.unit_at(gx, gy)
        if other is not None and other.id not in sel:
            return "이미 유닛이 있습니다"
        old = {u.id: (int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in us}
        used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in self.units.values() if u.id not in sel}
        if (gx, gy) in used:
            return "이미 유닛이 있습니다"
        # 대상 섹터 한도 — 다른 섹터에서 들어오는 유닛 수만큼 자리가 있어야 한다 (같은 섹터 내 이동은 한도 유지)
        ts = sector_of(gx, gy)
        if ts not in (1, 2, 3, 4):
            return "이동할 수 없는 타일입니다"
        incoming = sum(1 for u in us if sector_of(int(round(u.x - 0.5)), int(round(u.y - 0.5))) != ts)
        cap = self.sector_cap()
        cnt_ts = self.sector_count(ts)
        if incoming > 0 and cnt_ts + incoming > cap:
            return "섹터 %d: 자리가 부족합니다 (%d/%d, 이동 %d기) — 다른 섹터로 이동하거나 판매·인구수 확장으로 자리를 확보하세요" % (ts, cnt_ts, cap, incoming)
        cands = []
        for yy in range(GY):
            for xx in range(GX):
                if PLACEABLE[yy][xx] == 1 and SECTOR[yy][xx] == ts and (xx, yy) not in used:
                    cands.append(((xx - gx) ** 2 + (yy - gy) ** 2, yy, xx))
        cands.sort()
        if len(cands) < len(us):
            return "섹터 %d에 빈 타일이 부족합니다 (%d기 이동 가능)" % (ts, len(cands))
        ci, moved = 0, 0
        for u in us:
            while ci < len(cands) and (cands[ci][2], cands[ci][1]) in used:
                ci += 1
            if ci >= len(cands):
                break
            _d, ty, tx = cands[ci]
            ci += 1
            used.add((tx, ty))
            u.x, u.y = tx + 0.5, ty + 0.5
            moved += 1
            if old.get(u.id) != (tx, ty):
                self.emit({"k": "move", "x": round(u.x, 2), "y": round(u.y, 2), "id": u.id, "uk": SIDX[u.key]})
        if moved:
            self.tower_ver += 1
        return None

    def focus_units(self, ids, mid):
        """선택한 유닛들에게 일점사 대상 몬스터를 지정한다 (mid=0 이면 해제)."""
        us = [self.units[i] for i in ids if i in self.units]
        if not us:
            return "유닛을 선택하세요"
        try:
            mid = int(mid or 0)
        except Exception:
            mid = 0
        m = None
        if mid:
            for q in self.monsters:
                if q.id == mid and q.hp > 0:
                    m = q
                    break
            if m is None:
                return "그 적은 이미 사라졌습니다"
        for u in us:
            u.focus = mid if m is not None else 0
        self.tower_ver += 1
        if m is not None:
            self.emit({"k": "focus", "mid": mid, "x": round(m.x, 2), "y": round(m.y, 2), "n": len(us)})
        return None

    def free_unit_tiles(self, near=None, limit=24):
        """비어 있는 배치 가능 타일 (near가 있으면 그 점에서 가까운 순)."""
        taken_u = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in self.units.values()}
        out = []
        for gy in range(GY):
            for gx in range(GX):
                if PLACEABLE[gy][gx] != 1 or (gx, gy) in taken_u:
                    continue
                d = 0.0 if near is None else (gx + 0.5 - near[0]) ** 2 + (gy + 0.5 - near[1]) ** 2
                out.append((d, gx, gy))
        out.sort()
        return [(gx, gy) for _d, gx, gy in out[:limit]]

    def spawn_unit_random(self, key, sector=None):
        """뽑기로 얻은 유닛을 지정 섹터(없으면 자리가 남은 섹터 자동 선택)의 빈 전장 타일에 배치.

        해당 섹터 안에서 다음 섹터/코어 쪽(진행거리 뒤쪽 40~100%)을 선호하고,
        기존 유닛과 가장 넓게 떨어진 자리를 골라 섹터 안에 자연스럽게 퍼진다.
        """
        if not self.path:
            return None
        sec = sector if sector in (1, 2, 3, 4) else (self._pick_free_sector() or 0)
        if sec not in SECTOR_TILES:
            return None
        cands = [(gx, gy) for (gx, gy) in SECTOR_TILES[sec]
                 if not self.unit_at(gx, gy)]
        if not cands:
            return None
        ss = [TILE_S.get((gx, gy), 0.0) for gx, gy in SECTOR_TILES[sec]]
        lo, hi = min(ss), max(ss)
        span = max(1e-6, hi - lo)
        taken = [(u.x, u.y) for u in self.units.values()]
        best = None
        for gx, gy in cands:
            sv = TILE_S.get((gx, gy), 0.0)
            late = 0.35 + 0.65 * min(1.0, max(0.0, (sv - lo) / span))   # 섹터 뒤쪽(다음 섹터·코어 쪽) 선호
            cx, cy = gx + 0.5, gy + 0.5
            dmin = min([(cx - ux) ** 2 + (cy - uy) ** 2 for ux, uy in taken] or [9.0])
            score = late * (1.5 + min(dmin, 6.0)) + random.random() * 0.6
            if best is None or score > best[0]:
                best = (score, gx, gy)
        gx, gy = best[1], best[2]
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5, 1.0, self.unit_hp_mult())
        self.units[u.id] = u
        self.tower_ver += 1
        return u

    def ally_regen(self):
        """아군 자동 수리(메딕) 초당 최대 체력 회복 비율 — 방어력 업글·보급 버프와 시너지."""
        return 0.0015 + 0.0006 * self.armor_lv + BUFF_REGEN * self.buff

    def crit_chance(self):
        # 화력 업글: 치명타 확률 +6%/Lv (최대 78%)
        return min(0.78, 0.05 + 0.06 * self.crit)

    def crit_mult(self):
        return 2.2 + 0.08 * self.crit

    def special_mult(self):
        return 1.0 + SPECIAL_STEP * self.special

    def gacha_tier(self, r):
        """rand(0~1) → 등급(1~4). 등급이 높을수록 비싼 유닛(영웅은 티어4)."""
        for tier, th in GACHA_TH:
            if r < th:
                return tier
        return 4

    def gacha(self, kind="unit", sector=None):
        """정비 시간 추가 뽑기 — Round 1 이후 라운드 돌파 정비 시간(!wave_active && picks_done)에만.

        전투 보상 미네랄(GACHA_COST)로 유닛 1기를 무작위 등급으로 뽑아 지정 섹터(1~4)에 배치한다.
        지정 섹터가 가득 찼으면 자리가 남은 다른 섹터를 자동 선택한다.
        인구 상한(supply_cap)이 가득이면 프로토스 코어·파일런의 인구수 확장 업그레이드를 안내한다.
        """
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "전투 중에는 추가 뽑기를 할 수 없습니다 — 스테이지 돌파 후 정비 시간에 뽑으세요"
        if not self.picks_done():
            return "1~4구역 비콘 편성을 마친 뒤 정비 시간에 추가 뽑기를 할 수 있습니다"
        err = self._supply_err()
        if err:
            return err
        cm = GACHA_COST
        use_ticket = self.tickets > 0          # 원작 "선택권" 이 있으면 먼저 쓴다 (적립형)
        if not use_ticket and not self.can_pay(cm):
            return "선택권이 없고 미네랄이 부족합니다 (추가 뽑기 %d)" % cm
        try:
            sec = int(sector) if sector is not None else 0
        except Exception:
            sec = 0
        if sec not in (1, 2, 3, 4):
            sec = 0
        auto_sec = False
        if sec and not self.sector_free(sec):
            alt = self._pick_free_sector()
            if alt is None:
                return "모든 섹터가 가득 찼습니다 (%d/%d×4) — 판매·인구수 확장으로 자리를 확보하세요" % (self.sector_cap(), self.sector_cap())
            sec, auto_sec = alt, True
        elif not sec:
            sec = self._pick_free_sector()
            auto_sec = True
            if sec is None:
                return "모든 섹터가 가득 찼습니다 (%d/%d×4) — 판매·인구수 확장으로 자리를 확보하세요" % (self.sector_cap(), self.sector_cap())
        if use_ticket:
            self.tickets -= 1
        else:
            self.pay(cm)
        tier = self.gacha_tier(random.random())
        si = random.choice(SHOP_TIERS[tier])
        u = self.spawn_unit_random(SHOP[si]["key"], sec)
        if u is None:
            if use_ticket:
                self.tickets += 1
            else:
                self.minerals += cm
            return "섹터 %d에 배치할 빈 타일이 없습니다" % sec
        name = SHOP[si]["name"]
        cost_txt = "선택권 1" if use_ticket else "미네랄 %d" % cm
        res = dict(kind="hero" if tier == 4 else ("rare" if tier == 3 else "unit"),
                   text=f"{cost_txt} → {name}! ({sec}구역)", name=name, cost=(0 if use_ticket else cm),
                   ticket=(1 if use_ticket else 0), tk=self.tickets,
                   units=[name], n=1, tier=tier, sec=sec, auto=1 if auto_sec else 0)
        self.emit({"k": "gacha", "res": res})
        self.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": si})
        return None

    def remove_unit(self, uid):
        if uid in self.units:
            del self.units[uid]
            self.tower_ver += 1
            return None
        return "유닛을 선택하세요"

    def sell_unit(self, uid):
        """정비 시간 판매 — 유닛 1기를 상점 가격의 60%로 환급하고 자리를 비운다."""
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "전투 중에는 판매할 수 없습니다 — 스테이지 돌파 후 정비 시간에 판매하세요"
        u = self.units.get(uid)
        if u is None:
            return "판매할 유닛을 선택하세요"
        rm = int(SHOP[SIDX[u.key]]["cost"] * SELL_RATE)
        self.add_res(rm)
        self.emit({"k": "sell", "x": round(u.x, 2), "y": round(u.y, 2), "ty": -1, "m": rm})
        return self.remove_unit(uid)

    def dedupe(self, key=None, keep=2):
        """정비 시간 중복 정리 — 같은 유닛별로 keep 기만 남기고 나머지를 60% 환급 판매한다."""
        if not self.started or self.over or not self.alive:
            return "게임이 진행 중이 아닙니다"
        if self.wave_active:
            return "전투 중에는 중복정리 할 수 없습니다 — 스테이지 돌파 후 정비 시간에 하세요"
        try:
            keep = max(0, min(20, int(keep)))
        except Exception:
            keep = 2
        groups = {}
        for u in sorted(self.units.values(), key=lambda q: q.id):
            groups.setdefault(u.key, []).append(u)
        sold, refund = 0, 0
        for k, lst in groups.items():
            if key and k != key:
                continue
            for u in lst[keep:]:
                rm = int(SHOP[SIDX[k]]["cost"] * SELL_RATE)
                refund += rm
                self.emit({"k": "sell", "x": round(u.x, 2), "y": round(u.y, 2), "ty": -1, "m": rm})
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

    # -- 업그레이드 (업그레이드 건물 구역 4동 — 건물별 2종, 총 8종) ----------
    UPG_MAX = {"weapon": MAX_WEAPON_LV, "crit": MAX_CRIT_LV, "armor": MAX_ARMOR_LV,
               "vital": MAX_VITAL_LV, "adrenal": MAX_ADRENAL_LV, "special": MAX_SPECIAL_LV,
               "supply": MAX_SUPPLY_LV, "buff": MAX_BUFF_LV}
    UPG_FIELD = {"weapon": "weapon", "crit": "crit", "armor": "armor_lv", "vital": "vital",
                 "adrenal": "adrenal", "special": "special", "supply": "supply", "buff": "buff"}
    UPG_COST = {"weapon": (120, 80), "crit": (140, 95), "armor": (110, 75), "vital": (120, 80),
                "adrenal": (120, 80), "special": (150, 100), "supply": (150, 130), "buff": (130, 90)}

    def up_lv(self, kind):
        return getattr(self, self.UPG_FIELD.get(kind, "weapon"), 0)

    def up_cost(self, kind):
        lv = self.up_lv(kind)
        base = self.UPG_COST.get(kind)
        if not base:
            return 0
        return base[0] + base[1] * lv

    def global_up(self, kind):
        mx = self.UPG_MAX.get(kind)
        if mx is None:
            return "알 수 없는 업그레이드"
        label = UPG_NAME.get(kind, kind)
        lv = self.up_lv(kind)
        if lv >= mx:
            return "%s 업그레이드가 최대입니다" % label
        m = self.up_cost(kind)
        if self.minerals < m:
            return "전투 보상 자원이 부족합니다 (%s Lv.%d → %d 필요)" % (label, lv, m)
        self.minerals -= m
        setattr(self, self.UPG_FIELD[kind], lv + 1)
        if kind == "vital":
            self.scale_ally_hp(1.0 + VITAL_STEP)
        elif kind == "supply":
            self.scale_ally_hp(1.0 + SUPPLY_HP_STEP)
        self.tower_ver += 1
        b = building_of_up(kind)
        self.emit({"k": "upg", "kind": kind, "b": b, "lv": lv + 1})
        return None

    def weapon_mult(self):
        # 대확장 전장(교전 구역 분산)에서도 업그레이드 성장이 23라운드를 받쳐 주도록 +22%/Lv
        return 1.0 + 0.22 * self.weapon

    def cd_mult(self):
        return max(0.40, 1.0 - 0.06 * self.adrenal)

    def base_damage_mult(self):
        """방어력 업글: 생명 건물이 받는 피해 감소."""
        return max(0.35, 1.0 - ARMOR_STEP * self.armor_lv)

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
            "vital": int(self.vital),
            "special": int(self.special),
            "buff": int(self.buff),
            "luck": 0,
            "supply": int(self.supply),
            "speed": int(self.speed),
            "civ": 0,
            "kills": int(self.kills),
            "tickets": int(self.tickets),
            "nick": self.nick,
            "color": self.color,
            "picks": [int(p) for p in self.picks],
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
        self.vital = norm.get("vital", 0)
        self.special = norm.get("special", 0)
        self.buff = norm.get("buff", 0)
        self.luck = 0
        self.supply = norm.get("supply", 0)
        self.speed = max(1, min(3, int(norm.get("speed", 1))))
        self.civ = 0
        self.kills = norm["kills"]
        self.tickets = norm.get("tickets", 0)
        self.picks = list(norm.get("picks") or [-1, -1, -1, -1])[:4]
        while len(self.picks) < 4:
            self.picks.append(-1)
        self.best_stage = max(self.best_stage, norm["best"])
        self.cleared = max(self.cleared, norm["best"])
        self.units = {}
        self.fallen = []
        self.last_unit_id = 0
        for row in norm.get("units", []):
            key, gx, gy = row[0], row[1], row[2]
            hp_ratio = row[3] if len(row) > 3 else 1.0
            if self.unit_at(gx, gy):
                continue
            u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5, hp_ratio, self.unit_hp_mult())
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
            "civ": 0, "wv": self.stage, "bw": max(self.best_stage, self.cleared),
            "al": 1 if self.alive else 0, "st": 1 if self.started else 0,
            "wp": self.weapon, "ar": self.armor_lv, "ad": self.adrenal,
            "cr": self.crit, "vit": self.vital, "spx": self.special, "bf": self.buff,
            "lk": 0, "sp": self.speed,
            "tk": self.tickets,
            "sup": self.supply_used(), "supm": self.supply_cap(), "supl": self.supply,
            "pk": [int(p) for p in self.picks], "pkx": self.next_pick_sector(),
            "sec": [self.sector_count(1), self.sector_count(2), self.sector_count(3), self.sector_count(4)],
            "seccap": self.sector_cap(),
            "tv": self.tower_ver,
            "rem": len(self.queue) + len(self.monsters),
            "blk": self.blocked_n,
            "ov": 1 if self.over else 0, "vic": 1 if self.victory else 0,
            "au": 1 if self.auto_start else 0, "rdy": 1 if self.ready and not self.wave_active else 0,
            "pc": round(self.push_cd, 1),
            "fl": len(self.fallen),
            "un": [[u.id, SIDX[u.key], round(u.x, 2), round(u.y, 2), u.kills,
                    round(max(0.0, u.hp) / max(1.0, u.maxhp), 2), u.focus] for u in self.units.values()],
            "mo": [[m.id, m.ti, round(m.x, 1), round(m.y, 1),
                    round(max(0.0, m.hp + m.shield) / (m.maxhp + m.maxshield), 2), m.att]
                   + ([round(m.sc, 2)] if m.elite else [])
                   for m in self.monsters],
        }

    # -- 진행 -----------------------------------------------------------
    def spawn_interval_for(self, n):
        return max(SPAWN_INT_LATE, SPAWN_INT_EARLY - 0.0035 * max(0, n - 1))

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
        self.boss_left = {b[0]: int(b[1]) for b in bosses}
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
                   "label": info["label"],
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
        """진행 방향 앞쪽(또는 바로 뒤 소폭)의 근접 거리에 있는 아군 유닛(길막) — 없으면 None.

        BLOCK_R(1.3타일) 안이면 5칸 통로(레인 ±1.85)에서 1기는 중앙 차선만 막고,
        같은 열에 2~3기를 가로로 세우면 통로 폭 전체를 막는다.
        진행 방향으로 BLOCK_BACK 만큼 지나친 적도 뒤에서 끌어당겨 교전한다.
        """
        best, bd = None, rng * rng
        for u in self._near(agrid, 1.0, m.x, m.y, rng):
            dx, dy = u.x - m.x, u.y - m.y
            if dx * m.dirx + dy * m.diry < -BLOCK_BACK:      # 이미 지나친 뒤쪽 유닛은 무시
                continue
            d2 = dx * dx + dy * dy
            if d2 <= bd:
                bd, best = d2, u
        return best

    def _ally_boxes(self):
        """섹터별 아군 바운딩 박스(4개) — 원거리 적이 사거리 안 아군을 빨리 찾는 데 쓴다."""
        boxes = [None, None, None, None, None]
        for u in self.units.values():
            sec = sector_of(int(u.x), int(u.y))
            if not (1 <= sec <= 4):
                continue
            b = boxes[sec]
            if b is None:
                boxes[sec] = [u.x, u.x, u.y, u.y, [u]]
            else:
                if u.x < b[0]: b[0] = u.x
                if u.x > b[1]: b[1] = u.x
                if u.y < b[2]: b[2] = u.y
                if u.y > b[3]: b[3] = u.y
                b[4].append(u)
        return boxes

    def _ranged_ally(self, m, boxes, rng):
        """원거리 적이 쏠 아군 — 사거리(rng) 안에서 가장 가까운 아군(없으면 None)."""
        best, bd = None, rng * rng
        for sec in (1, 2, 3, 4):
            b = boxes[sec]
            if b is None:
                continue
            if m.x < b[0] - rng or m.x > b[1] + rng or m.y < b[2] - rng or m.y > b[3] + rng:
                continue
            for u in b[4]:
                d2 = (u.x - m.x) ** 2 + (u.y - m.y) ** 2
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
        # 5.0: 패시브 수입·일꾼 수입 없음 — 자원은 전투 보상(킬·라운드 돌파)으로만 얻는다
        if not self.wave_active and self.auto_start:
            self.prep -= dt
            if self.prep <= 0:
                self.next_stage()
        elif not self.wave_active:
            # 수동 시작 모드: 정비 대기. begin_stage() 명령을 기다린다
            self.prep = max(self.prep, 0.0)
        # ---- 적 스폰: 원작 "N Wave" 트리거처럼 12기 배치 단위 · 살아있는 적이 47기 미만일 때만 쏟아진다 ----
        if self.queue:
            if len(self.monsters) < SPAWN_CAP:
                self.spawn_t -= dt
                if self.spawn_t <= 0:
                    burst = min(SPAWN_BURST, SPAWN_CAP - len(self.monsters), len(self.queue))
                    for _ in range(burst):
                        key = self.queue.pop(0)
                        elite = None
                        for bkey, _bc, hm, sc, ab in getattr(self, "bosses", []) or []:
                            if bkey == key and getattr(self, "boss_left", {}).get(bkey, 0) > 0:
                                elite = (hm, sc, ab)
                                self.boss_left[bkey] = self.boss_left.get(bkey, 0) - 1
                                break
                        m = Monster(self.char_seq, MIDX[key], max(1, self.stage),
                                    elite_mul=(elite[0] if elite else 1.0),
                                    scale=(elite[1] if elite else 1.0),
                                    arm_bonus=(elite[2] if elite else 0))
                        self.char_seq += 1
                        self.monsters.append(m)
                    self.spawn_t = SPAWN_BURST_INT
            else:
                self.spawn_t = 0.0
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
        abox = self._ally_boxes()
        self._shot_budget = ENEMY_SHOT_MAX
        for m in sorted(self.monsters, key=lambda q: -q.s):
            spec = MONSTERS[MTYPES[m.ti]]
            if m.shot_cd > 0:
                m.shot_cd = max(0.0, m.shot_cd - dt)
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
            # --- 길막/원거리 사격: 근접 적은 BLOCK_R 안에서 멈추고, 원거리 적은 사거리(rng) 안에서 멈춰 쏜다 ---
            blocker = None
            if not spec["air"]:
                if m.rng > 0.0:
                    blocker = self._ranged_ally(m, abox, m.rng)
                else:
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
                    eff = max(m.adps * 0.20, m.adps - (blocker.armor * 2.0 + self.armor_lv * 2.4 + self.buff * BUFF_DR))
                    blocker.hp -= eff * dt
                    blocker.hit = 0.16
                    if m.rng > 0.0 and m.shot_cd <= 0 and self._shot_budget > 0:
                        self._shot_budget -= 1
                        m.shot_cd = random.uniform(0.45, 0.85)
                        self.emit({"k": "sh", "t": m.id, "ty": m.ti, "x": round(m.x, 2), "y": round(m.y, 2),
                                   "tx": round(blocker.x, 2), "ty2": round(blocker.y, 2),
                                   "a": round(math.atan2(blocker.y - m.y, blocker.x - m.x), 3),
                                   "w": "monster", "st": "enemy"})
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
                self.fallen.append((u.key, int(u.x), int(u.y)))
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
        crit_mult = self.crit_mult()
        sp_mult = self.special_mult()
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
            tgt = self.pick_target(u.x, u.y, spec["range"], spec["air"], mgrid, mcell, u.focus)
            if not tgt:
                continue
            u.cd = spec["cd"] * self.cd_mult()
            u.aim = math.atan2(tgt.y - u.y, tgt.x - u.x)
            is_crit = random.random() < crit
            dmg = spec["dmg"] * ALLY_DMG_MUL * self.weapon_mult() * (crit_mult if is_crit else 1.0)
            if spec.get("style") != "single":
                dmg *= sp_mult            # 특수 업글: 스톰·광역·관통 피해/반경 보너스
            self.emit({"k": "sh", "t": -u.id, "ty": -1, "x": round(u.x, 2), "y": round(u.y, 2),
                       "tx": round(tgt.x, 2), "ty2": round(tgt.y, 2), "a": round(u.aim, 3), "w": "unit",
                       "uk": SIDX[u.key], "st": spec.get("style", "single"),
                       "ml": 1 if spec["range"] <= MELEE_R else 0})
            if spec.get("style") == "line":
                self.line_attack(u, tgt, dmg, spec["range"], spec["air"], mgrid, mcell, is_crit,
                                 width=0.9 * sp_mult)
            elif spec["splash"] > 0:
                # 하이 템플러의 사이오닉 스톰은 방어력을 무시하는 고정 피해 — 고방어 보스 카운터
                self.splash_attack(u, tgt, dmg, spec["splash"] * sp_mult, spec["air"], u, spec.get("style"),
                                   mgrid, mcell, is_crit, spec.get("style") == "storm")
            else:
                self.damage(u, tgt, dmg, is_crit)
        if self.monsters:
            self.monsters = [m for m in self.monsters if m.hp > 0]
        if self.wave_active and not self.queue and not self.monsters and self.alive:
            self.wave_active = False
            self.prep = PREP_NEXT
            self.ready = True
            bonus_m = 60 + 22 * self.stage
            healed = 0
            for u in self.units.values():
                if u.hp < u.maxhp:
                    u.hp = min(u.maxhp, u.hp + u.maxhp * ALLY_HEAL_ON_CLEAR)
                    healed += 1
            revived = self.revive_fallen()      # 전사한 병력 복귀 — 편성(4세트)이 유지된다
            self.cleared = max(self.cleared, self.stage)
            self.best_stage = max(self.best_stage, self.stage)
            self.tickets += 1               # 원작 "유닛과 선택권은 적립이 됩니다" — 라운드 돌파 시 선택권 +1
            self.tower_ver += 1
            self.emit({"k": "clear", "n": self.stage, "max": WAVE_MAX, "m": bonus_m,
                       "heal": healed, "rev": revived, "tk": self.tickets, "label": stage_info(self.stage)["label"]})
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
    def pick_target(self, x, y, rng, air, mgrid=None, mcell=2.0, focus=0):
        """사거리 안의 적 중 우선 대상 선정 — 일점사(focus) 대상이 있으면 그것을 최우선."""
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
                if focus and m.id == focus:
                    return m                       # 일점사 대상 최우선
                # 생명 건물에 가장 가까운(거리장 값이 작은) 적을 먼저 저격
                d = DIST.get((int(math.floor(m.x)), int(math.floor(m.y))), 999)
                if d < bestd:
                    bestd = d
                    best = m
        return best

    def damage(self, src, m, dmg, crit=False, ignore_armor=False):
        armor = MONSTERS[MTYPES[m.ti]]["armor"] + getattr(m, "arm_bonus", 0)
        # 특수 업글 = 방어력 관통: 모든 공격의 적 방어력을 특수 Lv×1.5 만큼 깎는다
        if not ignore_armor:
            armor = max(0.0, armor - self.special * SPECIAL_PIERCE)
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

    def line_attack(self, src, tgt, dmg, rng, air, mgrid=None, mcell=2.0, crit=False, ignore_armor=False, width=0.9):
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
            if abs(rx * uy - ry * ux) <= width:
                self.damage(src, m, dmg, crit, ignore_armor)

    def kill(self, src, m):
        spec = MONSTERS[MTYPES[m.ti]]
        if m in self.monsters:
            self.monsters.remove(m)
        self.kills += 1
        if src is not None:
            src.kills += 1
        gain = kill_minerals(spec, m)
        self.add_res(gain)
        self.emit({"k": "die", "x": round(m.x, 2), "y": round(m.y, 2),
                   "ti": m.ti, "m": gain})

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
        self.chat_seq = 0

    def emit_ann(self, nick, stage, kind="clear"):
        self.ann_seq += 1
        if kind == "final":
            msg = f"🏆 {nick}님이 Final {WAVE_MAX} 최종 클리어!"
        elif kind == "spectate":
            msg = nick
        else:
            msg = f"{nick}님이 Round {stage} 돌파!"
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
            s.emit({"k": "sys", "m": f"Round {max(1, s.stage + 1)} 시작"})
            self.board.upsert(s.token, s.nick, max(s.best_stage, s.cleared), s.stage + 1, s.kills)

    def cmd(self, s, msg):
        t = msg.get("t")
        with self.lock:
            s.last_seen = time.time()
            if t == "ping":
                return None
            if t == "spectate":
                # 다른 플레이어 구역 실시간 관전 (id 또는 nick) — id 없으면 관전 종료
                wid = msg.get("id")
                if not wid:
                    s.watch_id = None
                    s.watch_nick = None
                    return None
                tgt = self.sessions.get(str(wid))
                if tgt is None and msg.get("nick"):
                    for q in self.sessions.values():
                        if q.nick == str(msg.get("nick")):
                            tgt = q
                            break
                if tgt is None or tgt.id == s.id:
                    return "관전할 수 없는 플레이어입니다"
                s.watch_id = tgt.id
                s.watch_nick = tgt.nick
                return None
            if t == "chat":
                # 실시간 채팅 — 같은 서버에 접속한 모든 플레이어(로비·관전 포함)가 공유한다.
                raw = msg.get("m")
                text = ("" if raw is None else str(raw)).replace("\x00", "").strip()[:120]
                if text:
                    self.chat_seq += 1
                    self.chat.append({"i": self.chat_seq, "s": s.id, "n": s.nick, "c": s.color,
                                      "m": text, "t": round(time.time(), 1)})
                    if len(self.chat) > 60:
                        del self.chat[:-60]
                return None
            if s.watch_id:
                return "관전 중에는 조작할 수 없습니다 — 내 구역으로 돌아가세요"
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
                s.boss_left = {}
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
            if t == "pick":
                sec = msg.get("sec", msg.get("sector"))
                si = msg.get("set", msg.get("i"))
                return s.pick(sec, si)
            if t == "summon":
                return s.summon(str(msg.get("k")), int(msg.get("x", -1)), int(msg.get("y", -1)))
            if t == "move":
                ids = msg.get("ids")
                if not isinstance(ids, list) or not ids:
                    raw = int(msg.get("id", -1))
                    ids = [-raw if raw < 0 else raw]
                ids = [int(i) for i in ids if str(i).lstrip("-").isdigit() and int(i) != 0]
                return s.move_units(ids, int(msg.get("x", -1)), int(msg.get("y", -1)))
            if t == "focus" or t == "attack":
                ids = msg.get("ids")
                if not isinstance(ids, list) or not ids:
                    raw = int(msg.get("id", -1))
                    ids = [-raw if raw < 0 else raw]
                ids = [int(i) for i in ids if str(i).lstrip("-").isdigit() and int(i) != 0]
                return s.focus_units(ids, msg.get("mid", 0))
            if t == "sell":
                try:
                    raw = int(msg.get("id", -1))
                except Exception:
                    raw = -1
                uid = -raw if raw < 0 else raw
                return s.sell_unit(uid)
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
                return s.gacha(msg.get("kind") or "unit", msg.get("sector"))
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
                if isinstance(r, str):
                    return r
                if not r["sold"]:
                    return "정리할 중복 유닛이 없습니다"
                return None
        return "알 수 없는 명령"

    def leaderboard(self, n=10, me=None):
        rows = self.board.top(n * 3)
        merged = []
        with self.lock:
            for s in self.sessions.values():
                best = min(WAVE_MAX, max(s.best_stage, s.cleared))
                if best > 0:
                    merged.append(dict(n=s.nick, b=best, s=max(1, min(WAVE_MAX, s.stage)), k=s.kills,
                                       live=True, me=(s.token == me)))
        for r in rows:
            match = None
            for c in merged:
                if c["n"] == r["n"]:
                    match = c
                    break
            rb = min(WAVE_MAX, int(r["b"]))
            if match:
                match["b"] = max(match["b"], rb)
            else:
                merged.append(dict(n=r["n"], b=rb, s=max(1, min(WAVE_MAX, r["s"])), k=r["k"], live=False, me=False))
        merged.sort(key=lambda q: (-q["b"], -q["s"], -q["k"]))
        out = merged[:n]
        for i, q in enumerate(out):
            q["r"] = i + 1
        return out

    def online_list(self, me=None, maxn=24, timeout=45.0):
        """지금 접속해 있는 플레이어와 각자의 현재 라운드 (상단 현황 바·관전 클릭용)."""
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
            rows.append(dict(id=sess.id, n=sess.nick, s=st, b=min(WAVE_MAX, max(sess.best_stage, sess.cleared)),
                             on=1 if sess.started else 0, al=1 if sess.alive else 0,
                             ov=1 if sess.over else 0, me=1 if (me and sess.token == me) else 0,
                             t=round(now - sess.last_seen, 1)))
        rows.sort(key=lambda q: (-q["on"], -q["s"], q["n"]))
        return rows[:maxn]

    def tick(self, dt):
        with self.lock:
            self.time += dt
            for s in list(self.sessions.values()):
                if getattr(s, "watch_id", None):
                    continue                      # 관전 중에는 내 구역 일시 대기
                try:
                    s.tick(dt, self)
                except Exception as e:
                    print("session tick error", e)

    def _zone_snapshot(self, s):
        """한 플레이어 구역의 실시간 상태 (내 구역·관전 공용)."""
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
                "label": info["label"],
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
                # 실시간 채팅 — 최근 40줄을 [번호, 보낸사람id, 닉네임, 색, 내용, 시각] 으로 동봉
                "ch": [[c["i"], c["s"], c["n"], c["c"], c["m"], c["t"]] for c in self.chat[-40:]],
                "chs": self.chat_seq,
                "map": BUILDABLE_STR,
                "walk": WALK_STR,
                "lay": LAYOUT_STR,
                "smap": SECTOR_STR,
                "sets": SELECT_SETS_NET,
                "blds": BUILDINGS_NET,
                "tm": round(self.time, 1),
            }

    def snapshot(self, s):
        """내 구역 스냅샷. 관전 중이면 그 플레이어 구역(snap['spec'])도 함께 싣는다."""
        with self.lock:
            snap = self._zone_snapshot(s)
            if getattr(s, "watch_id", None):
                tgt = self.sessions.get(s.watch_id)
                if tgt is not None:
                    sp = self._zone_snapshot(tgt)
                    sp["t"] = "spec"
                    sp["watch"] = {"id": tgt.id, "n": tgt.nick}
                    # 관전 화면에는 정적 정보·랭킹을 빼고 가볍게
                    for k in ("ann", "lb", "online", "ch", "chs", "map", "walk", "lay", "trk", "smap", "sets", "blds"):
                        sp.pop(k, None)
                    snap["spec"] = sp
                else:
                    snap["specGone"] = 1
            snap["watch"] = s.watch_id
            return snap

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
