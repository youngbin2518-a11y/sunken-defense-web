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
# 맵 — 소용돌이(달팽이 껍질) 절벽 미로 — 28×24
#   입구(왼쪽 위) → 바깥 통로를 큰 한 바퀴 → 안쪽 통로로 꺾여 한 바퀴 더 → 중앙 코어(넥서스)
#   고정 절벽 벽(#)과 통로/플랫폼 바닥(.)으로 구성된다.
# ----------------------------------------------------------------------------
TILE = 32
GX, GY = 28, 24
SPAWN = (0, 2)
EXIT = (14, 12)
LANE_W = 2          # 통로 폭(칸)
WALL_W = 2          # 절벽 벽 두께(칸)
MIN_CORE = (6, 4)   # 중앙 코어 최소 크기 — 더 조이면 링을 만들지 않는다


def _spiral_rows():
    """소용돌이 미로 타일 배치를 만든다. '#'=절벽 벽, '.'=통로/플랫폼 바닥."""
    g = [[1] * GX for _ in range(GY)]

    def carve(x0, x1, y0, y1, v=0):
        for y in range(max(0, y0), min(GY - 1, y1) + 1):
            for x in range(max(0, x0), min(GX - 1, x1) + 1):
                g[y][x] = v

    # 1) 동심 사각 링을 바깥에서 안쪽으로 배치
    rings, off = [], 1
    while True:
        x0, y0, x1, y1 = off, off, GX - 1 - off, GY - 1 - off
        inner_w = (x1 - x0 + 1) - 2 * (LANE_W + WALL_W)
        inner_h = (y1 - y0 + 1) - 2 * (LANE_W + WALL_W)
        if inner_w < MIN_CORE[0] or inner_h < MIN_CORE[1]:
            break
        rings.append((off, x0, y0, x1, y1))
        off += LANE_W + WALL_W

    # 2) 각 링의 통로(폭 LANE_W)를 파고, 안쪽 코어 광장을 판다
    for o, x0, y0, x1, y1 in rings:
        carve(x0, x0 + LANE_W - 1, y0, y1)
        carve(x1 - LANE_W + 1, x1, y0, y1)
        carve(x0, x1, y0, y0 + LANE_W - 1)
        carve(x0, x1, y1 - LANE_W + 1, y1)
    lo = rings[-1][0] + LANE_W + WALL_W
    carve(lo, GX - 1 - lo, lo, GY - 1 - lo)

    # 3) 링→안쪽 연결구(왼쪽 위)와, 그 바로 위 통로를 막는 마개(소용돌이가 한 줄로 이어지게)
    for o, x0, y0, x1, y1 in rings:
        inner0 = o + LANE_W + WALL_W
        carve(o + LANE_W, inner0 - 1, inner0, inner0 + LANE_W - 1)      # 안쪽으로 통하는 문
        carve(o, o + LANE_W - 1, o + LANE_W, o + LANE_W + WALL_W - 1, 1)  # 소용돌이 마개

    # 4) 각 링의 안쪽 모서리 벽을 깎아 4×4 건설 플랫폼 광장을 만든다
    for o, x0, y0, x1, y1 in rings:
        carve(x1 - LANE_W - WALL_W + 1, x1 - LANE_W, y0 + LANE_W, y0 + LANE_W + WALL_W - 1)
        carve(x1 - LANE_W - WALL_W + 1, x1 - LANE_W, y1 - LANE_W - WALL_W + 1, y1 - LANE_W)
        carve(x0 + LANE_W, x0 + LANE_W + WALL_W - 1, y1 - LANE_W - WALL_W + 1, y1 - LANE_W)

    g[SPAWN[1]][SPAWN[0]] = 0
    rows = []
    for y in range(GY):
        row = []
        for x in range(GX):
            if (x, y) == SPAWN:
                row.append('S')
            elif (x, y) == EXIT:
                row.append('E')
            elif g[y][x] == 0:
                row.append('.')
            else:
                row.append('#')
        rows.append(''.join(row))
    return rows


LAYOUT = _spiral_rows()
WALK_MASK = [[1 if ch != '#' else 0 for ch in row] for row in LAYOUT]
BUILDABLE = {}
for _y in range(GY):
    _row = []
    for _x in range(GX):
        ok = WALK_MASK[_y][_x] == 1
        if abs(_x - SPAWN[0]) <= 1 and abs(_y - SPAWN[1]) <= 1:
            ok = False
        if abs(_x - EXIT[0]) <= 1 and abs(_y - EXIT[1]) <= 1:
            ok = False
        _row.append(1 if ok else 0)
    BUILDABLE[_y] = _row
BUILDABLE_STR = "/".join("".join(str(v) for v in BUILDABLE[y]) for y in range(GY))
WALK_STR = "/".join("".join(str(v) for v in WALK_MASK[y]) for y in range(GY))
LAYOUT_STR = "/".join(LAYOUT)

# 상점 유닛도 같은 바닥(플랫폼)에만 놓는다
UNITABLE = BUILDABLE


def is_buildable(gx, gy):
    return 0 <= gx < GX and 0 <= gy < GY and BUILDABLE[gy][gx] == 1


def is_unitable(gx, gy):
    return is_buildable(gx, gy)


def in_bounds(gx, gy):
    return 0 <= gx < GX and 0 <= gy < GY


def is_walkable(gx, gy):
    """플랫폼 바닥(통로·플랫폼·입구·출구)만 이동 가능 — 절벽 벽은 못 지나간다."""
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


# ----------------------------------------------------------------------------
# 유닛 / 타워 / 상점 정의
# ----------------------------------------------------------------------------
MONSTERS = {
    # 초반
    "zergling":   dict(name="저글링", race="zerg", hp=30, speed=1.55, armor=0, air=False, leak=1, min=3, gas=0),
    "marine":     dict(name="마린", race="terran", hp=40, speed=1.45, armor=1, air=False, leak=1, min=3, gas=0),
    "zealot":     dict(name="질럿", race="protoss", hp=115, speed=1.15, armor=2, shield=30, air=False, leak=1, min=5, gas=0),
    "firebat":    dict(name="파이어뱃", race="terran", hp=70, speed=1.30, armor=1, air=False, leak=1, min=4, gas=0),
    "reaver":     dict(name="리버", race="protoss", hp=150, speed=0.95, armor=3, shield=40, air=False, leak=2, min=8, gas=1),
    # 초중반
    "hydralisk":  dict(name="히드라리스크", race="zerg", hp=62, speed=1.25, armor=0, air=False, leak=1, min=5, gas=0),
    "dragoon":    dict(name="드라군", race="protoss", hp=100, speed=1.10, armor=1, shield=50, air=False, leak=1, min=7, gas=0),
    "vulture":    dict(name="벌쳐", race="terran", hp=55, speed=2.20, armor=1, air=False, leak=1, min=4, gas=0),
    "scourge":    dict(name="스커지", race="zerg", hp=45, speed=2.30, armor=0, air=True, leak=1, min=4, gas=1),
    "mutalisk":   dict(name="뮤탈리스크", race="zerg", hp=85, speed=1.75, armor=0, air=True, leak=1, min=6, gas=1),
    # 중반
    "ghost":      dict(name="고스트", race="terran", hp=130, speed=1.35, armor=4, air=False, leak=1, min=9, gas=1, cloak=True),
    "darktemplar": dict(name="다크 템플러", race="protoss", hp=100, speed=1.45, armor=3, shield=30, air=False, leak=1, min=8, gas=1, cloak=True),
    "goliath":    dict(name="골리앗", race="terran", hp=240, speed=1.00, armor=4, air=False, leak=2, min=11, gas=2),
    "siegetank":  dict(name="시즈 탱크", race="terran", hp=300, speed=0.85, armor=5, air=False, leak=2, min=12, gas=2),
    "hightemplar": dict(name="하이 템플러", race="protoss", hp=90, speed=1.20, armor=2, shield=40, air=False, leak=2, min=8, gas=1),
    # 후반
    "ultralisk":  dict(name="울트라리스크", race="zerg", hp=400, speed=0.85, armor=4, air=False, leak=3, min=12, gas=2),
    "torrasque":  dict(name="토라스크", race="zerg", hp=1200, speed=0.78, armor=6, air=False, leak=4, min=22, gas=4, boss=True),
    "archon":     dict(name="아콘", race="protoss", hp=200, speed=1.00, armor=2, shield=90, air=False, leak=2, min=10, gas=2),
    "guardian":   dict(name="가디언", race="zerg", hp=260, speed=0.70, armor=4, air=True, leak=3, min=14, gas=3),
    "battlecruiser": dict(name="배틀크루저", race="terran", hp=1300, speed=0.78, armor=3, shield=200, air=True, leak=5, min=40, gas=12, boss=True),
    "hero_archon": dict(name="영웅 아콘", race="protoss", hp=9999, speed=0.62, armor=8, shield=1500, air=False, leak=10, min=200, gas=40, boss=True, hero=True),
}
MTYPES = list(MONSTERS.keys())
MIDX = {k: i for i, k in enumerate(MTYPES)}

TOWERS = [
    # detect > 0 인 타워(포토 캐논·탐지탑)의 탐지 범위 안에서만 은신 유닛을 타격할 수 있다
    dict(key="sunken",  name="성큰 콜로니", short="성큰", cost=(75, 0),  dmg=16, cd=1.00, range=3.4, air=False, splash=0.0, detect=0.0, style="single"),
    dict(key="greater", name="강화 성큰", short="강화", cost=(110, 20), dmg=34, cd=0.95, range=3.9, air=False, splash=0.0, detect=0.0, style="single"),
    dict(key="king",    name="킹 성큰", short="킹",   cost=(190, 60), dmg=74, cd=0.90, range=4.4, air=False, splash=0.8, detect=0.0, style="splash"),
    dict(key="cannon",  name="포토 캐논", short="캐논", cost=(130, 0), dmg=14, cd=0.42, range=3.6, air=True,  splash=0.0, detect=6.0, style="single"),
    dict(key="tank",    name="시즈 탱크", short="탱크", cost=(180, 40), dmg=62, cd=2.20, range=6.5, air=False, splash=1.3, detect=0.0, style="splash"),
    dict(key="lurker",  name="러커", short="러커",   cost=(150, 40), dmg=30, cd=1.45, range=4.2, air=False, splash=0.0, detect=0.0, style="line"),
    dict(key="detector", name="탐지탑", short="탐지", cost=(90, 0),  dmg=0,  cd=1.00, range=0.0, air=False, splash=0.0, detect=8.5, style="detect"),
]
TIDX = {t["key"]: i for i, t in enumerate(TOWERS)}
UPGRADE_PATH = {"sunken": "greater", "greater": "king"}
BUILD_KEYS = ["sunken", "cannon", "tank", "lurker", "detector"]

# 유닛 상점 (미네랄/가스로 구매 → 자유롭게 배치). style: single / splash / line / storm / scarab
# tier 1~3 = 일반, 4 = 영웅(뽑기 대박)
SHOP = [
    dict(key="zergling",    name="저글링",       cost=(35, 0),   dmg=9,   cd=0.65, range=2.0, air=False, splash=0.0, style="single", tier=1, desc="값싼 근접 요원 · 빠른 연타"),
    dict(key="marine",      name="마린",         cost=(45, 0),   dmg=11,  cd=0.55, range=4.4, air=True,  splash=0.0, style="single", tier=1, desc="지상/공중 사격 · 가성비 기본병"),
    dict(key="zealot",      name="질럿",         cost=(70, 0),   dmg=22,  cd=0.85, range=2.2, air=False, splash=0.0, style="single", tier=1, desc="근접 쌍수 사이오닉 블레이드"),
    dict(key="firebat",     name="파이어뱃",     cost=(75, 10),  dmg=20,  cd=0.85, range=2.4, air=False, splash=1.1, style="splash", tier=1, desc="근접 화염 스플래시"),
    dict(key="vulture",     name="벌쳐",         cost=(80, 10),  dmg=18,  cd=0.50, range=4.0, air=False, splash=0.0, style="single", tier=2, desc="초고속 연사 레이서"),
    dict(key="hydralisk",   name="히드라리스크", cost=(95, 15),  dmg=20,  cd=0.90, range=4.6, air=True,  splash=0.0, style="single", tier=2, desc="지상/공중 모두 사격"),
    dict(key="dragoon",     name="드라군",       cost=(110, 20), dmg=34,  cd=1.10, range=5.0, air=True,  splash=0.0, style="single", tier=2, desc="사거리 긴 플라즈마 포"),
    dict(key="goliath",     name="골리앗",       cost=(120, 20), dmg=24,  cd=0.60, range=4.6, air=True,  splash=0.0, style="single", tier=2, desc="공중 대응 기계 병기"),
    dict(key="ghost",       name="고스트",       cost=(130, 25), dmg=48,  cd=1.25, range=6.2, air=True,  splash=0.0, style="single", tier=2, desc="초장거리 저격"),
    dict(key="mutalisk",    name="뮤탈리스크",   cost=(130, 30), dmg=18,  cd=0.70, range=4.0, air=True,  splash=0.8, style="splash", tier=2, desc="공중 연쇄 스플래시"),
    dict(key="darktemplar", name="다크 템플러",  cost=(140, 30), dmg=60,  cd=0.80, range=2.4, air=False, splash=1.0, style="splash", tier=2, desc="근접 베기 · 소형 스플래시"),
    dict(key="hightemplar", name="하이 템플러",  cost=(150, 40), dmg=42,  cd=1.80, range=6.0, air=True,  splash=2.3, style="storm", tier=2, desc="사이오닉 스톰 — 넓은 범위 마법"),
    dict(key="tank",        name="시즈 탱크",    cost=(170, 40), dmg=68,  cd=2.00, range=7.0, air=False, splash=1.5, style="splash", tier=3, desc="초장거리 광역 포격"),
    dict(key="lurker",      name="러커",         cost=(150, 35), dmg=40,  cd=1.30, range=4.6, air=False, splash=0.0, style="line", tier=3, desc="직선 관통 가시"),
    dict(key="reaver",      name="리버",         cost=(190, 50), dmg=90,  cd=2.10, range=6.5, air=False, splash=2.0, style="scarab", tier=3, desc="스캐럽 강력 스플래시"),
    dict(key="archon",      name="아콘",         cost=(200, 50), dmg=52,  cd=0.90, range=3.6, air=True,  splash=1.1, style="splash", tier=3, desc="플라즈마 광역"),
    dict(key="guardian",    name="가디언",       cost=(220, 60), dmg=75,  cd=2.00, range=8.0, air=True,  splash=1.6, style="splash", tier=3, desc="초장거리 폭격"),
    dict(key="torrasque",   name="토라스크",     cost=(240, 60), dmg=85,  cd=1.20, range=3.2, air=False, splash=1.4, style="splash", tier=3, desc="거대 울트라 — 근접 학살"),
    dict(key="rayner",      name="짐 레이너",    cost=(320, 80), dmg=70,  cd=0.45, range=6.0, air=True,  splash=0.0, style="single", tier=4, desc="테란 영웅 — 초고속 저격"),
    dict(key="kerrigan",    name="케리건",       cost=(360, 100), dmg=110, cd=0.70, range=5.0, air=True, splash=1.0, style="splash", tier=4, desc="저그 여왕 — 광역 사이오닉"),
    dict(key="battlecruiser", name="배틀크루저", cost=(400, 130), dmg=120, cd=1.40, range=8.0, air=True, splash=1.8, style="splash", tier=4, desc="테란 제독함 — 대함 폭격"),
]
SIDX = {s["key"]: i for i, s in enumerate(SHOP)}
SHOP_TIERS = {t: [i for i, s in enumerate(SHOP) if s["tier"] == t] for t in (1, 2, 3, 4)}

START_LIVES = 20
START_MIN = 320
START_CIV = 2
PASSIVE_INCOME = 4.0
PASSIVE_GAS = 0.40
PREP_FIRST = 25.0
PREP_NEXT = 16.0
WAVE_MAX = 30
TICK = 0.05
SAVE_VERSION = 2          # v2: 소용돌이 맵(28×24) — 이전 맵 타워 좌표는 버린다
# 소용돌이 맵 경로(145칸)에 맞춘 이동속도·스폰 간격 배율 (render.js MSPEED_SCALE 과 맞춤)
SPEED_SCALE = 2.0
SPAWN_INT_EARLY = 0.45
SPAWN_INT_LATE = 0.32
SCAN_COST = 50
SCAN_TIME = 10.0
CIV_PER_KILLS = 10

RACES = ["zerg", "terran", "protoss"]
RACE_DISCOUNT = {"zerg": "sunken", "terran": "tank", "protoss": "cannon"}
COLORS = 8

STAGES = {
    1:  dict(name="첫 침공", comp=[("zergling", 18)]),
    2:  dict(name="마린 분대", comp=[("zergling", 16), ("marine", 10)]),
    3:  dict(name="질럿 하강", comp=[("marine", 16), ("zealot", 8)]),
    4:  dict(name="화염 병력", comp=[("zealot", 10), ("firebat", 8), ("zergling", 10)]),
    5:  dict(name="리버 포격", comp=[("reaver", 4), ("zergling", 18), ("marine", 6)]),
    6:  dict(name="히드라 무리", comp=[("hydralisk", 22), ("marine", 8)]),
    7:  dict(name="드라군 대형", comp=[("dragoon", 16), ("zealot", 12)]),
    8:  dict(name="벌쳐 기습", comp=[("vulture", 18), ("hydralisk", 12)]),
    9:  dict(name="공중 출현", comp=[("mutalisk", 14), ("scourge", 12)]),
    10: dict(name="고스트·암흑", comp=[("ghost", 6), ("darktemplar", 6), ("marine", 12)], mini=True),
    11: dict(name="기계화 부대", comp=[("goliath", 12), ("vulture", 16)]),
    12: dict(name="뮤탈 떼", comp=[("mutalisk", 22), ("scourge", 16)]),
    13: dict(name="시즈 라인", comp=[("siegetank", 8), ("marine", 24)]),
    14: dict(name="화염 물결", comp=[("hydralisk", 26), ("firebat", 16)]),
    15: dict(name="하이 템플러", comp=[("hightemplar", 10), ("goliath", 10), ("darktemplar", 6)], mini=True),
    16: dict(name="아콘 강림", comp=[("archon", 12), ("zealot", 16)]),
    17: dict(name="벌쳐 폭주", comp=[("vulture", 28), ("mutalisk", 16)]),
    18: dict(name="울트라 돌격", comp=[("ultralisk", 8), ("zergling", 30)]),
    19: dict(name="혼성 군단", comp=[("dragoon", 18), ("reaver", 10), ("ghost", 8)]),
    20: dict(name="배틀크루저", comp=[("battlecruiser", 2), ("goliath", 12), ("ghost", 8), ("marine", 16)], mini=True),
    21: dict(name="아콘 성전", comp=[("archon", 14), ("hightemplar", 10), ("zealot", 16)]),
    22: dict(name="울트라 무리", comp=[("ultralisk", 12), ("hydralisk", 28)]),
    23: dict(name="가디언 폭격", comp=[("guardian", 12), ("mutalisk", 22), ("scourge", 18)]),
    24: dict(name="프로토스 총공세", comp=[("archon", 14), ("dragoon", 20), ("darktemplar", 6)]),
    25: dict(name="토라스크", comp=[("torrasque", 1), ("darktemplar", 8), ("ultralisk", 8), ("zergling", 22)], mini=True),
    26: dict(name="가디언 떼", comp=[("guardian", 18), ("scourge", 24), ("mutalisk", 22)]),
    27: dict(name="울트라·아콘", comp=[("ultralisk", 12), ("archon", 10), ("hydralisk", 20)]),
    28: dict(name="최후의 혼성", comp=[("reaver", 12), ("siegetank", 10), ("zealot", 24)]),
    29: dict(name="총력전", comp=[("archon", 16), ("ultralisk", 10), ("guardian", 10), ("torrasque", 1)]),
    30: dict(name="영웅 아콘", comp=[("hero_archon", 1), ("battlecruiser", 3), ("ultralisk", 8), ("archon", 8), ("torrasque", 1), ("ghost", 6)], boss=True),
}


def stage_info(n):
    st = STAGES.get(n)
    if st:
        return dict(name=st["name"], mini=bool(st.get("mini")), boss=bool(st.get("boss")))
    return dict(name=f"무한 웨이브 {n}", mini=(n % 10 == 0), boss=(n % 10 == 0))


def _wave_def(n):
    st = STAGES.get(n)
    if st:
        return list(st["comp"])
    over = n - WAVE_MAX
    return [("ultralisk", 4 + over), ("archon", 6 + over), ("hydralisk", 16 + over * 2), ("mutalisk", 8 + over)]


def wave_scale(n):
    late = 0.085 * max(0, n - 20) ** 1.6 if n > 20 else 0.0
    return 1.0 + 0.74 * (n - 1) + late + 0.006 * max(0, n - 30) ** 2


def stage_hp(n):
    return sum((MONSTERS[k]["hp"] + MONSTERS[k].get("shield", 0)) * c for k, c in _wave_def(n)) * wave_scale(n)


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
    old_layout = False
    try:
        old_layout = "v" in save and int(save["v"]) != SAVE_VERSION
    except Exception:
        old_layout = True
    towers, seen = [], set()
    for row in ([] if old_layout else (save.get("towers") or []))[:220]:
        if not isinstance(row, (list, tuple)) or len(row) < 3:
            continue
        key = str(row[-3])
        if key not in TIDX:
            continue
        gx, gy = _num(row[-2], 0, GX - 1, -1), _num(row[-1], 0, GY - 1, -1)
        if not is_buildable(gx, gy) or (gx, gy) in seen:
            continue
        seen.add((gx, gy))
        towers.append([key, gx, gy])
    # 저장된 타워가 길을 완전히 막으면 뒤에서부터 풀어 준다
    def _blocked(rows):
        return {(r[1], r[2]) for r in rows}
    if bfs_path(_blocked(towers)) is None:
        kept = []
        for row in towers:
            if bfs_path(_blocked(kept + [row])) is not None:
                kept.append(row)
        towers = kept
    units, useen = [], set()
    for row in ([] if old_layout else (save.get("units") or []))[:120]:
        if not isinstance(row, (list, tuple)) or len(row) < 3:
            continue
        key = str(row[-3])
        if key not in SIDX:
            continue
        gx, gy = _num(row[-2], 0, GX - 1, -1), _num(row[-1], 0, GY - 1, -1)
        if not is_unitable(gx, gy) or (gx, gy) in useen:
            continue
        useen.add((gx, gy))
        units.append([key, gx, gy])
    return {
        "v": SAVE_VERSION,
        "stage": stage,
        "best": _num(save.get("best"), 0, 999, max(0, stage - 1)),
        "lives": _num(save.get("lives"), 1, START_LIVES, START_LIVES),
        "minerals": _num(save.get("minerals"), 0, 99999, START_MIN),
        "gas": _num(save.get("gas"), 0, 99999, 0),
        "weapon": _num(save.get("weapon"), 0, 10, 0),
        "adrenal": _num(save.get("adrenal"), 0, 8, 0),
        "civ": _num(save.get("civ"), 0, 999, 0),
        "kills": _num(save.get("kills"), 0, 10 ** 7, 0),
        "towers": towers,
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
class Tower:
    __slots__ = ("id", "type", "x", "y", "kills", "cd", "fire_t", "aim", "dmg_dealt")

    def __init__(self, tid, ttype, x, y):
        self.id = tid
        self.type = ttype
        self.x = x
        self.y = y
        self.kills = 0
        self.cd = 0.0
        self.fire_t = -99.0
        self.aim = 0.0
        self.dmg_dealt = 0

    def net(self):
        return [self.id, self.type, round(self.x, 3), round(self.y, 3), self.kills]


class Ally:
    """상점에서 시민으로 소환한 아군 유닛 (경로를 막지 않는다)."""
    __slots__ = ("id", "key", "x", "y", "cd", "aim", "kills")

    def __init__(self, uid, key, x, y):
        self.id = uid
        self.key = key
        self.x = x
        self.y = y
        self.cd = 0.0
        self.aim = 0.0
        self.kills = 0


class Monster:
    __slots__ = ("id", "ti", "d", "hp", "maxhp", "shield", "maxshield", "speed", "x", "y", "dx", "dy")

    def __init__(self, mid, ti, wave, d=None):
        self.id = mid
        self.ti = ti
        spec = MONSTERS[MTYPES[ti]]
        sc = wave_scale(wave)
        if spec.get("boss"):
            # 보스는 기본 체력이 이미 크므로 체력 배율을 완만하게 키운다
            sc = min(sc, 5.0)
        self.maxhp = spec["hp"] * sc
        self.hp = self.maxhp
        self.maxshield = spec.get("shield", 0) * sc
        self.shield = self.maxshield
        self.d = -random.uniform(0.0, 0.8) if d is None else d
        self.speed = spec["speed"] * SPEED_SCALE * random.uniform(0.94, 1.06)
        self.x, self.y, self.dx, self.dy = SPAWN[0] + 0.5, SPAWN[1] + 0.5, 1.0, 0.0


# ----------------------------------------------------------------------------
# 세션
# ----------------------------------------------------------------------------
class Session:
    def __init__(self, sid, nick, race, color, token, board=None):
        self.id = sid
        self.token = token
        self.nick = (nick or "플레이어")[:12]
        self.race = race if race in RACES else "zerg"
        self.color = int(color) % COLORS
        self.board = board
        self.conn = None
        self.last_seen = time.time()
        self.best_stage = 0
        self.games = 0
        self.reset()

    # -- 상태 -----------------------------------------------------------
    def reset(self):
        self.lives = START_LIVES
        self.minerals = float(START_MIN)
        self.gas = 0.0
        self.civ = START_CIV
        self.kills = 0
        self.kills_to_civ = 0
        self.stage = 0
        self.alive = False
        self.started = False
        self.towers = {}
        self.units = {}
        self.weapon = 0
        self.adrenal = 0
        self.queue = []
        self.monsters = []
        self.spawn_t = 0.0
        self.spawn_interval = 0.7
        self.tower_ver = 0
        self.prep = PREP_FIRST
        self.wave_active = False
        self.over = False
        self.victory = False
        self.dead_at = None
        self.last_tower_id = 0
        self.last_unit_id = 0
        self.char_seq = 0
        self.events = []
        self.ev_seq = 0
        self.cleared = 0
        self.path = path_points(bfs_path(set()) or [])
        self.path_ver = 0
        self.scan_t = 0.0
        self.auto_start = False        # 기본: 수동 시작(정비 대기). 켜면 자동 카운트다운
        self.ready = False             # 정비 완료 — 플레이어의 시작 명령을 기다리는 상태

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

    def emit(self, ev):
        self.ev_seq += 1
        ev["s"] = self.ev_seq
        self.events.append(ev)
        if len(self.events) > 300:
            del self.events[:150]

    # -- 경로 -----------------------------------------------------------
    def blocked_tiles(self):
        return {(int(round(t.x - 0.5)), int(round(t.y - 0.5))) for t in self.towers.values()}

    def rebuild_path(self):
        tiles = bfs_path(self.blocked_tiles())
        if tiles is None:
            return False
        self.path = path_points(tiles)
        self.path_ver += 1
        for m in self.monsters:
            m.d = nearest_dist(self.path, m.x, m.y)
            m.x, m.y, m.dx, m.dy = pos_on(self.path, m.d)
        return True

    # -- 자원 -----------------------------------------------------------
    def cost_for(self, key):
        t = TOWERS[TIDX[key]]
        m, g = t["cost"]
        if RACE_DISCOUNT.get(self.race) == key:
            m = int(round(m * 0.9))
        return m, g

    def can_pay(self, m, g):
        return self.minerals >= m and self.gas >= g

    def pay(self, m, g):
        self.minerals -= m
        self.gas -= g

    def add_res(self, m, g=0):
        self.minerals += m
        self.gas += g

    def next_tower_id(self):
        self.last_tower_id += 1
        return self.last_tower_id

    def next_unit_id(self):
        self.last_unit_id += 1
        return self.last_unit_id

    # -- 건설 -----------------------------------------------------------
    def tower_at(self, gx, gy):
        for t in self.towers.values():
            if abs(t.x - (gx + 0.5)) < 0.1 and abs(t.y - (gy + 0.5)) < 0.1:
                return t
        return None

    def tower(self, tid):
        return self.towers.get(tid)

    def build(self, key, gx, gy):
        if key not in BUILD_KEYS:
            return "그 타워는 건설할 수 없습니다"
        if not is_buildable(gx, gy):
            return "여기에는 건설할 수 없습니다"
        if self.tower_at(gx, gy):
            return "이미 타워가 있습니다"
        m, g = self.cost_for(key)
        if not self.can_pay(m, g):
            return "미네랄이 부족합니다" if self.minerals < m else "가스가 부족합니다"
        # 길을 완전히 막는지 검사
        blocked = self.blocked_tiles()
        blocked.add((gx, gy))
        if bfs_path(blocked) is None:
            return "입구에서 출구까지 길이 막힙니다 — 다른 곳에 건설하세요"
        self.pay(m, g)
        t = Tower(self.next_tower_id(), TIDX[key], gx + 0.5, gy + 0.5)
        self.towers[t.id] = t
        self.tower_ver += 1
        self.rebuild_path()
        return None

    def upgrade(self, tid):
        t = self.towers.get(tid)
        if not t:
            return "타워를 선택하세요"
        nxt = UPGRADE_PATH.get(TOWERS[t.type]["key"])
        if not nxt:
            return "더 이상 진화할 수 없습니다"
        m, g = self.cost_for(nxt)
        if not self.can_pay(m, g):
            return "미네랄이 부족합니다" if self.minerals < m else "가스가 부족합니다"
        self.pay(m, g)
        t.type = TIDX[nxt]
        t.fire_t = -99
        self.tower_ver += 1
        return None

    def sell(self, tid):
        t = self.towers.get(tid)
        if not t:
            return "타워를 선택하세요"
        spec = TOWERS[t.type]
        m, g = spec["cost"]
        self.add_res(int(m * 0.7), int(g * 0.7))
        del self.towers[t.id]
        self.tower_ver += 1
        self.rebuild_path()
        return None

    def summon(self, key, gx, gy):
        """미네랄/가스로 상점 유닛 구매·배치."""
        if key not in SIDX:
            return "그 유닛은 살 수 없습니다"
        spec = SHOP[SIDX[key]]
        if not is_unitable(gx, gy):
            return "여기에는 배치할 수 없습니다"
        if self.tower_at(gx, gy):
            return "타워가 있는 타일입니다"
        if self.unit_at(gx, gy):
            return "이미 유닛이 있습니다"
        if len(self.units) >= 80:
            return "유닛이 너무 많습니다 (최대 80)"
        m, g = spec["cost"]
        if not self.can_pay(m, g):
            return "미네랄이 부족합니다" if self.minerals < m else "가스가 부족합니다"
        self.pay(m, g)
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5)
        self.units[u.id] = u
        self.tower_ver += 1
        return None

    def free_unit_tiles(self, near=None, limit=24):
        """비어 있는 배치 가능 타일 (near가 있으면 그 점에서 가까운 순)."""
        taken_t = {(int(round(t.x - 0.5)), int(round(t.y - 0.5))) for t in self.towers.values()}
        taken_u = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in self.units.values()}
        out = []
        for gy in range(GY):
            for gx in range(GX):
                if BUILDABLE[gy][gx] != 1 or (gx, gy) in taken_t or (gx, gy) in taken_u:
                    continue
                d = 0.0 if near is None else (gx + 0.5 - near[0]) ** 2 + (gy + 0.5 - near[1]) ** 2
                out.append((d, gx, gy))
        out.sort()
        return [(gx, gy) for _d, gx, gy in out[:limit]]

    def spawn_unit_random(self, key):
        """뽑기로 얻은 유닛을 경로 근처 빈 타일에 자동 배치."""
        if not self.path:
            return None
        px, py = random.choice(self.path)
        tiles = self.free_unit_tiles((px, py), 16)
        if not tiles:
            return None
        gx, gy = random.choice(tiles[:6])
        u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5)
        self.units[u.id] = u
        self.tower_ver += 1
        return u

    def gacha(self, kind="unit"):
        """유닛 랜덤 뽑기 — 소액으로 1~다수/영웅 대박."""
        if kind == "civ":
            if self.civ < 2:
                return "시민이 부족합니다 (시민 뽑기 2)"
            self.civ -= 2
            cost_txt = "시민 2"
        elif kind == "hero":
            if self.minerals < 250:
                return "미네랄이 부족합니다 (영웅 뽑기 250)"
            self.minerals -= 250
            cost_txt = "미네랄 250"
        else:
            if self.minerals < 90:
                return "미네랄이 부족합니다 (유닛 뽑기 90)"
            self.minerals -= 90
            cost_txt = "미네랄 90"
        r = random.random()
        picks = []
        if kind == "hero":
            if r < 0.40:
                picks = [random.choice(SHOP_TIERS[2])]
            elif r < 0.65:
                picks = [random.choice(SHOP_TIERS[3])]
            elif r < 0.80:
                picks = [random.choice(SHOP_TIERS[2]), random.choice(SHOP_TIERS[2])]
            elif r < 0.92:
                picks = [random.choice(SHOP_TIERS[3]), random.choice(SHOP_TIERS[3])]
            else:
                picks = [random.choice(SHOP_TIERS[4])]
                picks.append(random.choice(SHOP_TIERS[4]))
        else:
            if r < 0.45:
                picks = [random.choice(SHOP_TIERS[1])]
            elif r < 0.67:
                picks = [random.choice(SHOP_TIERS[1]), random.choice(SHOP_TIERS[1])]
            elif r < 0.83:
                picks = [random.choice(SHOP_TIERS[2])]
            elif r < 0.93:
                picks = [random.choice(SHOP_TIERS[2]), random.choice(SHOP_TIERS[2])]
            elif r < 0.98:
                picks = [random.choice(SHOP_TIERS[3])]
            elif r < 0.995:
                picks = [random.choice(SHOP_TIERS[1]), random.choice(SHOP_TIERS[2]), random.choice(SHOP_TIERS[3])]
            else:
                picks = [random.choice(SHOP_TIERS[4])]
        got = []
        for si in picks:
            u = self.spawn_unit_random(SHOP[si]["key"])
            if u is not None:
                got.append((u, si))
        if not got:
            # 빈 자리가 없으면 비용 환불
            if kind == "civ":
                self.civ += 2
            elif kind == "hero":
                self.minerals += 250
            else:
                self.minerals += 90
            return "배치할 빈 타일이 없습니다"
        names = [SHOP[si]["name"] for _u, si in got]
        hero = any(SHOP[si]["tier"] == 4 for _u, si in got)
        res = dict(kind="hero" if hero else ("jackpot" if len(got) >= 2 else "unit"),
                   text=f"{cost_txt} → {' + '.join(names)}!", units=names, n=len(got))
        self.emit({"k": "gacha", "res": res})
        for u, si in got:
            self.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": si})
        return None

    def unit_at(self, gx, gy):
        for u in self.units.values():
            if abs(u.x - (gx + 0.5)) < 0.1 and abs(u.y - (gy + 0.5)) < 0.1:
                return u
        return None

    def scan(self):
        """전술 스캔 — 60 미네랄로 8초 동안 모든 은신 유닛을 탐지한다."""
        if self.scan_t > 0:
            return "스캔이 이미 작동 중입니다"
        if self.minerals < SCAN_COST:
            return f"미네랄이 부족합니다 (스캔 {SCAN_COST})"
        self.minerals -= SCAN_COST
        self.scan_t = SCAN_TIME
        self.tower_ver += 1
        return None

    def remove_unit(self, uid):
        if uid in self.units:
            del self.units[uid]
            self.tower_ver += 1
            return None
        return "유닛을 선택하세요"

    def global_up(self, kind):
        if kind == "weapon":
            if self.weapon >= 10:
                return "공격력 업그레이드가 최대입니다"
            m = 100 + 65 * self.weapon
            if self.minerals < m:
                return "미네랄이 부족합니다"
            self.minerals -= m
            self.weapon += 1
            self.tower_ver += 1
            return None
        if kind == "adrenal":
            if self.adrenal >= 8:
                return "공격 속도 업그레이드가 최대입니다"
            m = 120 + 80 * self.adrenal
            if self.minerals < m:
                return "미네랄이 부족합니다"
            self.minerals -= m
            self.adrenal += 1
            self.tower_ver += 1
            return None
        return "알 수 없는 업그레이드"

    def weapon_mult(self):
        return 1.0 + 0.12 * self.weapon

    def cd_mult(self):
        return max(0.45, 1.0 - 0.07 * self.adrenal)

    # -- 세이브 ---------------------------------------------------------
    def save_state(self):
        st = self.stage if self.wave_active or self.stage > 0 else 1
        return {
            "v": SAVE_VERSION,
            "stage": max(1, min(WAVE_MAX, int(st))),
            "best": int(max(self.best_stage, self.cleared)),
            "lives": int(self.lives),
            "minerals": int(self.minerals),
            "gas": int(self.gas),
            "weapon": int(self.weapon),
            "adrenal": int(self.adrenal),
            "civ": int(self.civ),
            "kills": int(self.kills),
            "nick": self.nick,
            "race": self.race,
            "color": self.color,
            "towers": [[TOWERS[t.type]["key"], int(t.x - 0.5), int(t.y - 0.5)]
                       for t in sorted(self.towers.values(), key=lambda q: q.id)],
            "units": [[u.key, int(u.x - 0.5), int(u.y - 0.5)]
                      for u in sorted(self.units.values(), key=lambda q: q.id)],
        }

    def load_save(self, norm):
        if not norm:
            return False
        self.lives = norm["lives"]
        self.minerals = float(norm["minerals"])
        self.gas = float(norm["gas"])
        self.weapon = norm["weapon"]
        self.adrenal = norm["adrenal"]
        self.civ = norm.get("civ", START_CIV)
        self.kills = norm["kills"]
        self.best_stage = max(self.best_stage, norm["best"])
        self.cleared = max(self.cleared, norm["best"])
        self.towers = {}
        self.units = {}
        self.last_tower_id = 0
        self.last_unit_id = 0
        for key, gx, gy in norm["towers"]:
            if self.tower_at(gx, gy):
                continue
            t = Tower(self.next_tower_id(), TIDX[key], gx + 0.5, gy + 0.5)
            self.towers[t.id] = t
        for key, gx, gy in norm.get("units", []):
            if self.unit_at(gx, gy):
                continue
            u = Ally(self.next_unit_id(), key, gx + 0.5, gy + 0.5)
            self.units[u.id] = u
        self.tower_ver += 1
        self.rebuild_path()
        return True

    # -- 네트워크 -------------------------------------------------------
    def net(self):
        dets = self.dets()
        return {
            "i": self.id, "n": self.nick, "r": self.race, "c": self.color,
            "l": self.lives, "k": self.kills, "m": int(self.minerals), "g": int(self.gas),
            "civ": int(self.civ), "wv": self.stage, "bw": max(self.best_stage, self.cleared),
            "al": 1 if self.alive else 0, "st": 1 if self.started else 0,
            "wp": self.weapon, "ad": self.adrenal, "tv": self.tower_ver,
            "rem": len(self.queue) + len(self.monsters),
            "sc": round(self.scan_t, 1),
            "ov": 1 if self.over else 0, "vic": 1 if self.victory else 0,
            "au": 1 if self.auto_start else 0, "rdy": 1 if self.ready and not self.wave_active else 0,
            "to": [t.net() for t in self.towers.values()],
            "un": [[u.id, SIDX[u.key], round(u.x, 2), round(u.y, 2), u.kills] for u in self.units.values()],
            "mo": [[m.id, m.ti, round(m.d, 2),
                    round(max(0.0, m.hp + m.shield) / (m.maxhp + m.maxshield), 3),
                    1 if self.is_detected(m, dets) else 0] for m in self.monsters],
        }

    # -- 진행 -----------------------------------------------------------
    def next_stage(self):
        self.stage += 1
        self.wave_active = True
        comp = _wave_def(self.stage)
        q, bosses = [], []
        for key, cnt in comp:
            target = bosses if MONSTERS[key].get("boss") else q
            for _ in range(cnt):
                target.append(key)
        random.shuffle(q)
        q.extend(bosses)
        self.queue = q
        self.spawn_t = 0.0
        self.spawn_interval = SPAWN_INT_EARLY if self.stage < 10 else SPAWN_INT_LATE
        info = stage_info(self.stage)
        boss_keys = [k for k, _c in comp if MONSTERS[k].get("boss")]
        cloak_keys = [k for k, _c in comp if MONSTERS[k].get("cloak")]
        self.emit({"k": "wave", "n": self.stage, "max": WAVE_MAX, "boss": bool(boss_keys),
                   "mini": info["mini"], "name": info["name"],
                   "bosses": [MONSTERS[b]["name"] for b in boss_keys],
                   "cloak": [MONSTERS[b]["name"] for b in cloak_keys],
                   "count": len(self.queue),
                   "comp": [f"{MONSTERS[k]['name']} x{c}" + (" (은신)" if MONSTERS[k].get("cloak") else "")
                            for k, c in comp]})

    def tick(self, dt, game=None):
        if not self.started or self.over or not self.alive:
            return
        # 정비 대기 중에는 패시브 수입을 줄인다 (무한 대기로 자원 파밍 방지)
        if self.wave_active:
            self.add_res(PASSIVE_INCOME * dt, PASSIVE_GAS * dt)
        else:
            self.add_res(PASSIVE_INCOME * 0.15 * dt, PASSIVE_GAS * 0.15 * dt)
        if self.scan_t > 0:
            self.scan_t = max(0.0, self.scan_t - dt)
        if not self.wave_active and self.auto_start:
            self.prep -= dt
            if self.prep <= 0:
                self.next_stage()
        elif not self.wave_active:
            # 수동 시작 모드: 정비 대기. begin_stage() 명령을 기다린다
            self.prep = max(self.prep, 0.0)
        if self.queue:
            self.spawn_t -= dt
            if self.spawn_t <= 0:
                key = self.queue.pop(0)
                self.spawn_t = self.spawn_interval
                m = Monster(self.char_seq, MIDX[key], max(1, self.stage))
                self.char_seq += 1
                self.monsters.append(m)
        plen = path_len(self.path)
        for m in list(self.monsters):
            spec = MONSTERS[MTYPES[m.ti]]
            m.d += m.speed * dt
            m.x, m.y, m.dx, m.dy = pos_on(self.path, m.d)
            if m.d >= plen:
                self.monsters.remove(m)
                dmg = spec["leak"]
                self.lives = max(0, self.lives - dmg)
                self.emit({"k": "leak", "x": round(m.x, 2), "y": round(m.y, 2),
                           "d": dmg, "l": self.lives})
                if self.lives <= 0 and self.alive:
                    self.die()
                    return
        dets = self.dets()
        for t in self.towers.values():
            t.cd -= dt
            if t.cd > 0:
                continue
            spec = TOWERS[t.type]
            if spec["dmg"] <= 0:
                continue
            tgt = self.pick_target(t.x, t.y, spec["range"], spec["air"], dets)
            if not tgt:
                continue
            t.cd = spec["cd"] * self.cd_mult()
            t.fire_t = time.time()
            t.aim = math.atan2(tgt.y - t.y, tgt.x - t.x)
            dmg = spec["dmg"] * self.weapon_mult()
            self.emit({"k": "sh", "t": t.id, "ty": t.type, "x": round(t.x, 2), "y": round(t.y, 2),
                       "tx": round(tgt.x, 2), "ty2": round(tgt.y, 2), "a": round(t.aim, 3),
                       "w": TOWERS[t.type]["key"], "st": spec.get("style", "single")})
            if spec.get("style") == "line":
                self.line_attack(t, tgt, dmg, spec["range"], spec["air"], dets)
            elif spec["splash"] > 0:
                self.splash_attack(t, tgt, dmg, spec["splash"], spec["air"], t, dets, spec.get("style"))
            else:
                self.damage(t, tgt, dmg)
        for u in self.units.values():
            u.cd -= dt
            if u.cd > 0:
                continue
            spec = SHOP[SIDX[u.key]]
            if spec["dmg"] <= 0:
                continue
            tgt = self.pick_target(u.x, u.y, spec["range"], spec["air"], dets)
            if not tgt:
                continue
            u.cd = spec["cd"] * self.cd_mult()
            u.aim = math.atan2(tgt.y - u.y, tgt.x - u.x)
            dmg = spec["dmg"] * self.weapon_mult()
            self.emit({"k": "sh", "t": -u.id, "ty": -1, "x": round(u.x, 2), "y": round(u.y, 2),
                       "tx": round(tgt.x, 2), "ty2": round(tgt.y, 2), "a": round(u.aim, 3), "w": "unit",
                       "uk": SIDX[u.key], "st": spec.get("style", "single")})
            if spec.get("style") == "line":
                self.line_attack(u, tgt, dmg, spec["range"], spec["air"], dets)
            elif spec["splash"] > 0:
                self.splash_attack(u, tgt, dmg, spec["splash"], spec["air"], u, dets, spec.get("style"))
            else:
                self.damage(u, tgt, dmg)
        self.monsters = [m for m in self.monsters if m.hp > 0]
        if self.wave_active and not self.queue and not self.monsters and self.alive:
            self.wave_active = False
            self.prep = PREP_NEXT
            self.ready = True
            bonus_m = 40 + self.stage * 8
            bonus_g = 10 + self.stage
            self.add_res(bonus_m, bonus_g)
            self.civ += 2
            self.cleared = max(self.cleared, self.stage)
            self.best_stage = max(self.best_stage, self.stage)
            self.emit({"k": "clear", "n": self.stage, "max": WAVE_MAX, "m": bonus_m, "g": bonus_g, "civ": 2})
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
    def dets(self):
        """탐지 범위를 가진 타워(포토 캐논·탐지탑) 목록."""
        out = []
        for t in self.towers.values():
            r = TOWERS[t.type]["detect"]
            if r > 0:
                out.append((t.x, t.y, r))
        return out

    def is_detected(self, m, dets=None):
        if not MONSTERS[MTYPES[m.ti]].get("cloak"):
            return True
        if self.scan_t > 0:
            return True
        if dets is None:
            dets = self.dets()
        for dx, dy, r in dets:
            if (m.x - dx) ** 2 + (m.y - dy) ** 2 <= r * r:
                return True
        return False

    def pick_target(self, x, y, rng, air, dets=None):
        best, bestd = None, -1
        for m in self.monsters:
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            if ms.get("cloak") and not self.is_detected(m, dets):
                continue
            if (m.x - x) ** 2 + (m.y - y) ** 2 <= rng * rng:
                if m.d > bestd:
                    bestd = m.d
                    best = m
        return best

    def damage(self, src, m, dmg):
        armor = MONSTERS[MTYPES[m.ti]]["armor"]
        real = max(1.0, dmg - armor)
        if m.shield > 0:
            absorb = min(m.shield, real)
            m.shield -= absorb
            hp_dmg = real - absorb
        else:
            hp_dmg = real
        m.hp -= hp_dmg
        self.emit({"k": "hit", "x": round(m.x, 2), "y": round(m.y, 2), "d": int(real),
                   "sh": 1 if (m.shield > 0 and absorb >= real) else 0})
        if m.hp <= 0:
            self.kill(src, m)
            return True
        return False

    def hit(self, src, m, dmg):
        return self.damage(src, m, dmg)

    def splash_attack(self, src, tgt, dmg, radius, air, owner, dets=None, style=None):
        for m in list(self.monsters):
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            if ms.get("cloak") and not self.is_detected(m, dets):
                continue
            if math.hypot(m.x - tgt.x, m.y - tgt.y) <= radius:
                self.damage(src, m, dmg)
        self.emit({"k": "boom", "x": round(tgt.x, 2), "y": round(tgt.y, 2), "r": radius,
                   "st": style or "splash"})

    def line_attack(self, src, tgt, dmg, rng, air, dets=None):
        """러커류 직선 관통 공격."""
        dx, dy = tgt.x - src.x, tgt.y - src.y
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        for m in list(self.monsters):
            if m.hp <= 0:
                continue
            ms = MONSTERS[MTYPES[m.ti]]
            if ms["air"] and not air:
                continue
            if ms.get("cloak") and not self.is_detected(m, dets):
                continue
            rx, ry = m.x - src.x, m.y - src.y
            proj = rx * ux + ry * uy
            if proj < -0.4 or proj > rng + 1.4:
                continue
            if abs(rx * uy - ry * ux) <= 0.9:
                self.damage(src, m, dmg)

    def kill(self, src, m):
        spec = MONSTERS[MTYPES[m.ti]]
        if m in self.monsters:
            self.monsters.remove(m)
        self.kills += 1
        self.kills_to_civ += 1
        if src is not None:
            src.kills += 1
        self.add_res(spec["min"], spec["gas"])
        if self.kills_to_civ >= CIV_PER_KILLS:
            self.kills_to_civ -= CIV_PER_KILLS
            self.civ += 1
            self.emit({"k": "civ", "civ": self.civ, "why": "kill"})
        self.emit({"k": "die", "x": round(m.x, 2), "y": round(m.y, 2),
                   "ti": m.ti, "m": spec["min"], "g": spec["gas"]})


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
                    s.emit({"k": "restore", "stage": norm["stage"], "towers": len(s.towers),
                            "units": len(s.units)})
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
                s.emit({"k": "restore", "stage": norm["stage"], "towers": len(s.towers),
                        "units": len(s.units)})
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
                s.minerals += float(msg.get("m", 0))
                s.gas += float(msg.get("g", 0))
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
            if t == "build":
                err = s.build(str(msg.get("k")), int(msg.get("x", -1)), int(msg.get("y", -1)))
                if err:
                    return err
                tw = s.tower_at(int(msg.get("x", -1)), int(msg.get("y", -1)))
                if tw is not None:
                    s.emit({"k": "built", "x": round(tw.x, 2), "y": round(tw.y, 2), "ty": tw.type})
                    s.emit({"k": "path"})
                return None
            if t == "sell":
                tw = s.tower(int(msg.get("id", -1)))
                if tw is None:
                    uid = -int(msg.get("id", -1))
                    u = s.units.get(uid)
                    if u is None:
                        return "대상을 선택하세요"
                    spec = SHOP[SIDX[u.key]]
                    rm, rg = int(spec["cost"][0] * 0.6), int(spec["cost"][1] * 0.6)
                    s.add_res(rm, rg)
                    s.emit({"k": "sell", "x": round(u.x, 2), "y": round(u.y, 2), "ty": -1, "m": rm, "g": rg})
                    return s.remove_unit(uid)
                spec = TOWERS[tw.type]
                mx, my, ty = round(tw.x, 2), round(tw.y, 2), tw.type
                err = s.sell(int(msg.get("id", -1)))
                if err is None:
                    s.emit({"k": "sell", "x": mx, "y": my, "ty": ty,
                            "m": int(spec["cost"][0] * 0.7), "g": int(spec["cost"][1] * 0.7)})
                return err
            if t == "upgrade":
                err = s.upgrade(int(msg.get("id", -1)))
                if err is None:
                    tw = s.tower(int(msg.get("id", -1)))
                    if tw is not None:
                        s.emit({"k": "upg", "x": round(tw.x, 2), "y": round(tw.y, 2), "ty": tw.type})
                return err
            if t == "summon":
                key = str(msg.get("k"))
                err = s.summon(key, int(msg.get("x", -1)), int(msg.get("y", -1)))
                if err:
                    return err
                u = s.unit_at(int(msg.get("x", -1)), int(msg.get("y", -1)))
                if u is not None:
                    s.emit({"k": "summon", "x": round(u.x, 2), "y": round(u.y, 2), "uk": SIDX[u.key]})
                return None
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
            if t == "scan":
                err = s.scan()
                if err is None:
                    s.emit({"k": "scan"})
                return err
            if t == "gacha":
                return s.gacha(msg.get("kind") or "unit")
            if t == "gamble":
                return self.gamble(s)
            if t == "lotto":
                return self.lotto(s, msg.get("kind") or "civ")
        return "알 수 없는 명령"

    def gamble(self, s):
        cost = 100
        if s.minerals < cost:
            return "미네랄이 부족합니다 (뽑기 100)"
        s.minerals -= cost
        r = random.random()
        if r < 0.06:
            s.add_res(420, 100)
            res = dict(kind="jackpot", text="대박! 미네랄 420 + 가스 100")
        elif r < 0.30:
            m = random.randint(150, 260)
            s.add_res(m)
            res = dict(kind="mineral", text=f"미네랄 {m}")
        elif r < 0.55:
            g = random.randint(20, 45)
            s.add_res(0, g)
            res = dict(kind="gas", text=f"베스핀 가스 {g}")
        elif r < 0.73:
            if s.weapon < 10:
                s.weapon += 1
                res = dict(kind="weapon", text="공격력 업그레이드 무료!")
            else:
                s.add_res(120)
                res = dict(kind="mineral", text="미네랄 120")
        elif r < 0.88:
            if s.adrenal < 8:
                s.adrenal += 1
                res = dict(kind="adrenal", text="공격 속도 업그레이드 무료!")
            else:
                s.add_res(0, 30)
                res = dict(kind="gas", text="가스 30")
        else:
            m = random.randint(30, 60)
            s.add_res(m)
            res = dict(kind="small", text=f"미네랄 {m} (아쉽네요)")
        s.emit({"k": "gamble", "res": res})
        return None

    def lotto(self, s, kind="civ"):
        """XY 성큰디펜스의 시민 복권."""
        if kind == "min":
            if s.minerals < 150:
                return "미네랄이 부족합니다 (복권 150)"
            s.minerals -= 150
            r = random.random()
            if r < 0.08:
                s.civ += 2
                res = dict(kind="jackpot", text="복권 대박! 시민 +2")
            elif r < 0.28:
                s.civ += 1
                res = dict(kind="civ", text="시민 +1 당첨!")
            elif r < 0.55:
                s.add_res(150)
                res = dict(kind="small", text="미네랄 150 환불 (꽝)")
            else:
                res = dict(kind="miss", text="꽝… 다음 기회에")
        else:
            if s.civ < 1:
                return "시민이 부족합니다 (복권 1시민)"
            s.civ -= 1
            r = random.random()
            if r < 0.10:
                s.civ += 4
                res = dict(kind="jackpot", text="시민 복권 대박! 시민 +4")
            elif r < 0.32:
                s.civ += 2
                res = dict(kind="civ", text="시민 +2 당첨!")
            elif r < 0.55:
                s.civ += 1
                res = dict(kind="civ", text="시민 +1 (본전)")
            else:
                res = dict(kind="miss", text="꽝… 시민 1 소멸")
        s.emit({"k": "lotto", "res": res})
        return None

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
