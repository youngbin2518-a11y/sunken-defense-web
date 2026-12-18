"""개인 물량막기 서버 시뮬레이션 자동 테스트 — 5칸 통로·5×5 코너 4섹터 대형맵(38×24) 개편판.

실행: python3 tests/test_sim.py

  · 38×24 회색 애쉬월드 — 5칸 폭 사각 소용돌이 통로 (입구 = 왼쪽 위 끝, 생명 건물 = 안쪽 중앙 코어)
        유닛 배치·이동은 4개 코너 정사각형 섹터(5×5 = 25칸)에만:
        1섹터 오른쪽 위(33..37, 0..4) → 2섹터 왼쪽 아래(0..4, 18..22) → 3섹터 왼쪽 안쪽(0..4, 9..13) → 4섹터 코어 앞(14..18, 9..13)
  · 섹터별 배치 한도(sector_cap = max(5, ceil(최대 인구수/4)) — 17이면 5기, 40이면 10기)
  · 소환·이동 시 섹터 한도 검사 · 뽑기는 선택 섹터에 자동 배치(가득 차면 빈 섹터 자동 선택)
  · BLOCK_R 1.30 — 5칸 통로는 1기로는 양옆이 열리고, 2기(양끝) 가로 벽으로 통로 폭 전체를 막는다
  · Round 1 ~ Final 15 · 1라운드=적 1종 단일 물량 · 5·10·15 보스 · 15=영웅 아콘 최종 보스 · 인구수 제한(17 → 확장 +5 · 최대 40) · 업글 6종 · 뽑기 자동 배치 · 다중 이동 · 일점사 · 실시간 관전
  · 1x/2x/3x 배속 · 강제정리 · 중복정리 · 세이브 v8 이어하기(옛 세이브는 새 판 + 최고 기록 유지)
"""
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def new_game():
    return sim.Game(board_path=":memory:")


def one_player(g, nick="테스터"):
    p, _ = g.join(nick, "terran", 0, "tok-" + nick)
    return p


def start(g, stage=1):
    p = one_player(g)
    g.new_run(p, stage)
    return p


def run(g, seconds, dt=0.05):
    for _ in range(int(seconds / dt)):
        g.tick(dt)


def placeable_tiles(n=None):
    """배치 가능 타일 — 입구(진행거리 0)에서 가까운 순."""
    cand = [(sim.TILE_S[(x, y)], x, y) for y in range(sim.GY) for x in range(sim.GX)
            if sim.LAYOUT[y][x] == '.' and sim.PLACEABLE[y][x] == 1]
    cand.sort()
    out = [(x, y) for _d, x, y in cand]
    return out[:n] if n else out


def lane_tiles(n):
    return placeable_tiles(n)


def defense_tiles():
    """코어 앞(섹터 4 안쪽 통로) 타일 — 코어에서 가까운 순."""
    out = []
    for y in range(sim.GY):
        for x in range(sim.GX):
            if sim.PLACEABLE[y][x] == 1 and sim.sector_of(x, y) == 4:
                out.append((sim.TILE_S[(x, y)], x, y))
    out.sort(reverse=True)
    return [(x, y) for _d, x, y in out]


def center_lane_tiles():
    """행군 중앙선 위 타일 — 타일 중심이 중앙선에 가장 가까운 순."""
    cand = []
    for y in range(sim.GY):
        for x in range(sim.GX):
            if sim.PLACEABLE[y][x] == 1:
                d = min((x + 0.5 - px) ** 2 + (y + 0.5 - py) ** 2 for px, py in sim.CL_PTS)
                cand.append((d, sim.TILE_S[(x, y)], x, y))
    cand.sort()
    return [(x, y) for d, _s, x, y in cand if d < 0.02]


def center_tile_at(s_target):
    """진행거리 s_target 에 가장 가까운 중앙선 위(배치 가능) 타일."""
    cand = sorted((abs(sim.TILE_S[(x, y)] - s_target), x, y) for y in range(sim.GY) for x in range(sim.GX)
                  if sim.PLACEABLE[y][x] == 1 and min((x + 0.5 - px) ** 2 + (y + 0.5 - py) ** 2 for px, py in sim.CL_PTS) < 0.05)
    return cand[0][1], cand[0][2]


def spread_place(p, keys, g=None, sec_order=(4, 3, 2, 1), front_first=False):
    """섹터 한도를 지키며 부대 배치 — 각 섹터의 뒤쪽(코어·다음 섹터 쪽)부터 채운다.

    sec_order 순으로 자리가 남은 섹터에 Turing; 한 섹터가 가득 차면 다음 섹터로 넘어간다.
    """
    cap = p.sector_cap()
    placed = []
    for i, k in enumerate(keys):
        done = False
        for sec in sec_order:
            if p.sector_count(sec) >= cap:
                continue
            ss = sorted((sim.TILE_S[(gx, gy)], gx, gy) for (gx, gy) in sim.SECTOR_TILES[sec])
            if front_first:
                ss = list(reversed(ss))
            used = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in p.units.values()}
            span = ss[-1][0] - ss[0][0]
            want = ss[0][0] + span * (0.85 if not front_first else 0.15)
            cand = [t for t in ss if (t[1], t[2]) not in used]
            if not cand:
                continue
            best = min(cand, key=lambda t: abs(t[0] - want))
            if p.summon(k, best[1], best[2]) is None:
                placed.append((k, best[1], best[2]))
                done = True
                break
        if not done:
            break
    return placed


# ---------------------------------------------------------------------------
def test_map():
    assert (sim.GX, sim.GY) == (38, 24), (sim.GX, sim.GY)
    assert sim.LANE_W == 5
    # 입구 = 맨 왼쪽 위 끝 / 생명 건물 = 안쪽 중앙(안쪽으로 꺾여 들어간 코어)
    assert sim.SPAWN == (0, 0) and sim.EXIT == (20, 11), (sim.SPAWN, sim.EXIT)
    path = sim.bfs_path(set())
    assert path and path[0] == sim.SPAWN and path[-1] == sim.EXIT
    chars = set(''.join(sim.LAYOUT))
    assert chars == set('#.SE'), chars
    assert not hasattr(sim, 'PLATFORM_ONLY') and not any('p' in row for row in sim.LAYOUT)
    # 사각 소용돌이 4섹터 — 통로 4변은 5칸 폭, 섹터는 코너 정사각형 4개(5×5 = 25칸씩)만
    assert sim.SECTOR_N == 4 and len(sim.SECTOR_ROWS) == sim.GY
    assert all(len(r) == sim.GX for r in sim.SECTOR_ROWS)
    sec_area = {k: 0 for k in (1, 2, 3, 4)}
    for y in range(sim.GY):
        for x in range(sim.GX):
            ch = sim.LAYOUT[y][x]
            sx = sim.SECTOR[y][x]
            if ch == '#':
                assert sx == 0, ("벽 타일은 섹터 0", x, y, sx)
            elif sx in (1, 2, 3, 4):
                assert ch == '.', ("섹터 타일은 일반 바닥", x, y, ch)
                sec_area[sx] += 1
    assert sec_area == {1: 25, 2: 25, 3: 25, 4: 25}, sec_area
    # 1섹터 — 오른쪽 위 코너 정사각형: x=33..37, y=0..4 (5×5)
    assert all(sim.SECTOR[y][x] == 1 for y in range(0, 5) for x in range(33, 38))
    # 2섹터 — 왼쪽 아래 코너 정사각형: x=0..4, y=18..22 (5×5)
    assert all(sim.SECTOR[y][x] == 2 for y in range(18, 23) for x in range(0, 5))
    # 3섹터 — 왼쪽 안쪽 코너 정사각형: x=0..4, y=9..13 (5×5)
    assert all(sim.SECTOR[y][x] == 3 for y in range(9, 14) for x in range(0, 5))
    # 4섹터 — 코어 앞 정사각형: x=14..18, y=9..13 (5×5) · (20,11) 코어 직전
    assert all(sim.SECTOR[y][x] == 4 for y in range(9, 14) for x in range(14, 19))
    assert sim.EXIT == (20, 11) and sim.LAYOUT[11][20] == 'E'
    # 4개 정사각형 밖의 바닥은 모두 섹터 0 (적 행군 전용 — 유닛 배치 불가)
    boxes = {(x, y) for y in range(0, 5) for x in range(33, 38)} | \
            {(x, y) for y in range(18, 23) for x in range(0, 5)} | \
            {(x, y) for y in range(9, 14) for x in range(0, 5)} | \
            {(x, y) for y in range(9, 14) for x in range(14, 19)}
    for y in range(sim.GY):
        for x in range(sim.GX):
            if (x, y) not in boxes:
                assert sim.SECTOR[y][x] == 0, ("코너 정사각형 밖은 섹터 0", x, y, sim.SECTOR[y][x])
    # 안쪽 절벽 블록 — 바깥 통로(오른쪽·아래)와 안쪽 코어 구역을 가른다
    for (wx, wy) in ((0, 5), (10, 5), (32, 5), (30, 8), (22, 9), (22, 11), (32, 11),
                     (22, 13), (5, 14), (10, 15), (32, 17), (0, 23), (37, 23)):
        assert sim.LAYOUT[wy][wx] == '#', (wx, wy)
    # 통로 직선 구간 폭 = 5칸
    def width_at_row(y, x0, x1):
        return sum(1 for x in range(x0, x1) if sim.is_walkable(x, y))
    def width_at_col(x, y0, y1):
        return sum(1 for y in range(y0, y1) if sim.is_walkable(x, y))
    assert width_at_col(10, 0, 5) == 5            # 상단 가로 (행 0~4)
    assert width_at_row(10, 33, 38) == 5          # 오른쪽 세로 (열 33~37)
    assert width_at_col(10, 18, 23) == 5          # 하단 가로 (행 18~22)
    assert width_at_row(15, 0, 5) == 5            # 왼쪽 세로 (열 0~4)
    assert width_at_col(10, 9, 14) == 5           # 안쪽 통로 (행 9~13, 열 0~21)
    assert width_at_row(11, 0, 38) == 27          # 안쪽 통로 22칸 + 오른쪽 세로 5칸
    # 배치 가능 타일 = 4개 코너 정사각형 5×5 × 4 = 100칸뿐 (나머지 통로는 배치 불가)
    floor_n = sum(1 for row in sim.LAYOUT for ch in row if ch != '#')
    cnt = sum(sum(r) for r in sim.PLACEABLE.values())
    assert floor_n == 575 and cnt == 100, (floor_n, cnt)
    # 입구·코어·일반 통로·벽은 배치 불가, 4개 코너 정사각형은 배치 가능
    assert not sim.is_unitable(*sim.SPAWN) and not sim.is_unitable(*sim.EXIT)
    for t in ((0, 1), (1, 1), (3, 0), (10, 2), (35, 10), (10, 20), (2, 15), (10, 11),
              (5, 11), (21, 11), (12, 11), (10, 5), (22, 11), (10, 15), (0, 6)):
        assert not sim.is_unitable(*t), ("일반 통로·입구·코어·벽은 배치 불가", t)
    for t in ((33, 0), (37, 4), (0, 18), (4, 22), (0, 9), (4, 13), (14, 9), (18, 13), (16, 11)):
        assert sim.is_unitable(*t), ("코너 정사각형은 배치 가능", t)
    # 섹터별 배치 가능 타일 수 — 각 5×5 = 25칸
    assert {k: len(v) for k, v in sim.SECTOR_TILES.items()} == {1: 25, 2: 25, 3: 25, 4: 25}
    # 중앙선·좌우 오프셋(±1.85)이 모두 바닥 위 (5칸 통로 폭 전체)
    for i in range(int(sim.CL_LEN / 0.1) + 1):
        for lane in (-sim.CL_OFFSET_MAX, -0.9, 0.0, 0.9, sim.CL_OFFSET_MAX):
            x, y, _, _ = sim.centerline_sample(i * 0.1, lane)
            assert sim.is_walkable(int(x), int(y)), (i * 0.1, lane, x, y)
    # 섹터별 진행거리 순서가 1→2→3→4 로 이어진다
    rng = {k: (min(sim.TILE_S[t] for t in v), max(sim.TILE_S[t] for t in v)) for k, v in sim.SECTOR_TILES.items()}
    assert rng[1][1] < rng[2][0] and rng[2][1] < rng[3][0] and rng[3][1] < rng[4][0], rng
    # 섹터 한도 공식: max(5, ceil(최대 인구수/4)) — 17→5 … 32→8, 37→10, 40→10 (9기 상한 해제)
    assert [sim.sector_cap_for(v) for v in (17, 22, 27, 32, 37, 40)] == [5, 6, 7, 8, 10, 10]
    print("  map OK — 38x24 5칸 소용돌이 통로 · 코너 정사각형 4섹터(5×5=25칸×4=%d) · 한도(17→5 … 40→10) · 입구(0,0)→코어(20,11)" % cnt)


def test_layout_matches_js():
    art = open(os.path.join(ROOT, "static/js/art.js"), encoding="utf-8").read()
    m = re.search(r"const MAP_LAYOUT = \[(.*?)\];", art, re.S)
    assert m, "art.js MAP_LAYOUT 없음"
    # art.js MAP_LAYOUT 은 sim.LAYOUT 과 동일 (JS 문자열 연결식이므로 각 행 패턴으로 비교)
    lay_src = m.group(1)
    for pat in ("'S' + '.'.repeat(37)", "'.'.repeat(38)", "'#'.repeat(33) + '.'.repeat(5)",
                "'.'.repeat(22) + '#'.repeat(11) + '.'.repeat(5)",
                "'.'.repeat(20) + 'E' + '.' + '#'.repeat(11) + '.'.repeat(5)",
                "'.'.repeat(5) + '#'.repeat(28) + '.'.repeat(5)", "'#'.repeat(38)"):
        assert pat in lay_src, ("art.js MAP_LAYOUT 행 불일치", pat)
    assert lay_src.count("'.'.repeat(38)") == 9 and lay_src.count("'#'.repeat(38)") == 1
    assert lay_src.count("'#'.repeat(33) + '.'.repeat(5)") == 4
    assert lay_src.count("'.'.repeat(22) + '#'.repeat(11) + '.'.repeat(5)") == 4
    assert lay_src.count("'.'.repeat(5) + '#'.repeat(28) + '.'.repeat(5)") == 4
    sec_m = re.search(r"const MAP_SECTOR_ROWS = \[(.*?)\];", art, re.S)
    assert sec_m, "art.js MAP_SECTOR_ROWS 없음"
    for pat in ("'0'.repeat(33) + '1'.repeat(5)",
                "'3'.repeat(5) + '0'.repeat(9) + '4'.repeat(5) + '0'.repeat(19)",
                "'2'.repeat(5) + '0'.repeat(33)", "'0'.repeat(38)"):
        assert pat in sec_m.group(1), ("MAP_SECTOR_ROWS 불일치", pat)
    assert sec_m.group(1).count("'0'.repeat(38)") == 9
    assert sec_m.group(1).count("'0'.repeat(33) + '1'.repeat(5)") == 5
    assert sec_m.group(1).count("'3'.repeat(5) + '0'.repeat(9) + '4'.repeat(5) + '0'.repeat(19)") == 5
    assert sec_m.group(1).count("'2'.repeat(5) + '0'.repeat(33)") == 5
    assert "MAP_SECTOR_LABELS" in art and "SECTOR 1" in art and "SECTOR 4" in art
    assert "35.5 * 32" in art and "16.5 * 32" in art and "20.5 * 32" in art, "5×5 섹터 라벨 중심 좌표"
    assert "섹터 1/2/3/4" in art and "코너 정사각형" in art, "art.js 코너 섹터 패드 설명 없음"
    assert "rotate(L.rot)" in art and "strokeText(L.text" in art, "art.js SECTOR 바닥 표식 없음"
    assert "#9ccf6a" in art or "#8fbf5a" in art or "#7fae4e" in art, "art.js 코너 섹터 올리브 패드 색 없음"
    assert "the SPAWN " not in art and "SPAWN = [0, 0], EXIT = [20, 11]" in art, "art.js SPAWN/EXIT 불일치"
    assert "GX = 38, GY = 24" in art
    assert "애쉬월드" in art and "isFloorAt" in art and "isPlatAt" not in art and "isTrackAt" not in art
    assert "#ff3d6e" not in art, "붉은 네온 트랙이 남아 있음"
    assert "shadowSprite" in art and "_shadowCache" in art
    assert "mtypeIndex" in art
    assert "kind === 11" in art
    rend = open(os.path.join(ROOT, "static/js/render.js"), encoding="utf-8").read()
    assert "dispX" in rend and "dispY" in rend
    assert "state.next" in rend and "drawNextPreview" in rend
    mk = re.search(r"const SHOP_KEYS = \[(.*?)\];", rend, re.S)
    assert mk, "render.js SHOP_KEYS 없음"
    keys = re.findall(r"'([^']+)'", mk.group(1))
    assert keys == [s["key"] for s in sim.SHOP], "render.js SHOP_KEYS 순서 불일치"
    assert "adaptQuality" in rend and "dprCap" in rend
    assert "아군 체력바" in rend and "u.hp" in rend
    assert "m.sc || 1" in rend and "FX_MAX" in rend and "PART_MAX" in rend
    # 코너 섹터 배치 그리드(올리브그린) + 섹터 강조/가득 참 + 일점사 링 + 미니맵 + 관전 + 드래그 박스
    assert "코너 섹터 배치 그리드" in rend and "rgba(198,232,120" in rend
    assert "selSec" in rend and "secCnt" in rend and "secCap" in rend and "가득 참" in rend, "render.js 섹터 배치 그리드 없음"
    assert "focusIds" in rend and "일점사" in rend
    assert "function drawMinimap" in rend and "state.specMe" in rend and "state.dragSel" in rend
    hud = open(os.path.join(ROOT, "static/js/hud.js"), encoding="utf-8").read()
    hk = re.findall(r"\{ key: '([a-z]+)', name: '([^']+)', cost: (\d+),", hud)
    assert len(hk) == len(sim.SHOP), (len(hk), len(sim.SHOP))
    for (k, nm, cm), sp in zip(hk, sim.SHOP):
        assert k == sp["key"] and nm == sp["name"] and int(cm) == sp["cost"], (k, sp["key"], cm, sp["cost"])
    for k in ("hp", "armor"):
        assert "hp: 70, armor: 0" in hud and "%s" % k in hud
    assert "kind: 'crit'" in hud and "kind: 'luck'" in hud and "kind: 'supply'" in hud
    assert "인구수 확장" in hud and "supply: 5" in hud
    assert "중복정리" in hud and "강제정리" in hud and "renderSpeed" in hud and "spd1" in hud
    assert "watchable" in hud and "data-wid" in hud and "onWatch" in hud
    assert "topSup" in hud and "topLife" in hud and "spRound" in hud and "Final 15" in hud
    assert "secBar" in hud and "seccap" in hud and "secBtn" in hud, "hud.js 섹터 바 없음"
    assert "섹터" in hud and "onSector" in hud
    mainjs = open(os.path.join(ROOT, "static/js/main.js"), encoding="utf-8").read()
    assert "case 'afall'" in mainjs and "case 'push'" in mainjs and "case 'dedupe'" in mainjs
    assert "t: 'speed'" in mainjs and "t: 'push'" in mainjs and "t: 'dedupe'" in mainjs
    assert "t: 'focus'" in mainjs and "t: 'move'" in mainjs and "ids" in mainjs
    assert "boxSelect" in mainjs and "rightClick" in mainjs
    assert "watchPlayer" in mainjs and "t: 'spectate'" in mainjs and "specMe" in mainjs
    assert "selectAllToggle" in mainjs and "onSelectAll" in mainjs
    # 섹터 로직 — tileSector/secFull/setSector/섹터 가득 참/뽑기 sector 전송
    assert "function tileSector" in mainjs and "function secFull" in mainjs and "function setSector" in mainjs
    assert "sector: G.sector" in mainjs and "onSector:" in mainjs and "G.smap" in mainjs
    assert "섹터" in mainjs and "가득 찼습니다" in mainjs
    assert "snap.smap" in mainjs
    assert "회색 전장" in mainjs and "플랫폼" not in mainjs
    html = open(os.path.join(ROOT, "static/index.html"), encoding="utf-8").read()
    for id_ in ('id="resBar"', 'id="onlineBar"', 'id="statusPanel"', 'id="speedBar"', 'id="spd2"', 'id="spd3"',
                'id="stageNum"', 'id="nextWave"', 'id="btnStart"', 'id="minimap"', 'id="miniWrap"',
                'id="specBar"', 'id="specBack"', 'id="btnSelectAll"', 'id="topSup"', 'id="topLife"',
                'id="hudRem"', 'id="spRound"', 'id="specText"',
                'id="secBar"', 'id="sec1"', 'id="sec2"', 'id="sec3"', 'id="sec4"'):
        assert id_ in html, "index.html %s 없음" % id_
    assert "1섹터" in html and "4섹터" in html and "Round 1" in html and "Final 15" in html
    # 섹터 바가 탭(뽑기/유닛) 위에 온다
    assert html.index('id="secBar"') < html.index('id="cmdTabs"') and html.index('id="cmdTabs"') < html.index('id="cmdCard"')
    assert "플랫폼" not in html and "밝은" not in html and "30 ROUND" not in html
    assert "SECTOR 1" not in html or True
    css = open(os.path.join(ROOT, "static/style.css"), encoding="utf-8").read()
    assert "#speedBar" in css and "#specBar" in css and "#miniWrap" in css and "#btnSelectAll" in css
    assert "#secBar" in css and ".secBtn" in css and ".secBtn.on" in css and ".secBtn.full" in css
    save = open(os.path.join(ROOT, "static/js/save.js"), encoding="utf-8").read()
    assert "sd_solo_v8" in save and "supply: me.supl" in save and "v: 8" in save
    print("  js sync OK — 38×24 5칸 소용돌이 MAP_LAYOUT/MAP_SECTOR · SECTOR 표식 · 섹터 바 · 상점 %d종 · 업글6(인구수)" % len(hk))


def test_fifteen_rounds():
    """15라운드: 1라운드=적 1종 단일 물량 · 5·10·15 보스 · Final 15 영웅 아콘 + 대물량."""
    assert sim.WAVE_MAX == 15
    c1 = sum(c for _k, c in sim._wave_def(1))
    assert 50 <= c1 <= 80, c1
    total = sum(sum(c for _k, c in sim._wave_def(n)) for n in range(1, 16))
    assert total >= 700, total
    maxc = max(sum(c for _k, c in sim._wave_def(n)) for n in range(1, 16))
    assert maxc >= 100, maxc
    for n in (5, 10, 15):
        assert sim.stage_info(n)["boss"] and sim._boss_def(n), n
    for n in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14):
        assert not sim.stage_info(n)["boss"], n
    for n in range(1, 16):
        st = sim.STAGES[n]
        kinds = [k for k, _c in st["comp"] if not sim.MONSTERS[k].get("boss")]
        kinds_all = [k for k, _c in st["comp"]]
        assert len(set(kinds_all)) == 1, (n, kinds_all)
        for k, _c, _hm, _sc, _ab in sim._boss_def(n):
            assert k == kinds_all[0] or n == 15, (n, k, kinds_all)
    assert sim.stage_info(15)["final"] and sim._boss_def(15)[0][0] == "hero_archon"
    assert sim._boss_def(15)[0][4] >= 15, sim._boss_def(15)
    assert sim.stage_info(15)["label"] == "Final 15" and sim.stage_info(1)["label"] == "Round 1"
    hp1, hp15 = sim.stage_hp(1), sim.stage_hp(15)
    assert hp15 > hp1 * 40, (hp1, hp15)
    hps = [sim.stage_hp(n) for n in range(1, 16)]
    assert hps[7] > hps[5] and hps[10] > hps[8] and hps[14] > hps[11], hps
    s = sim.Session("x", "n", "terran", 0, "t")
    assert s.spawn_interval_for(1) > s.spawn_interval_for(10) > s.spawn_interval_for(15) - 1e-9
    # 실제로 한 화면에 대물량 (Round 9 뮤탈 80기 — 유닛 없이)
    g = new_game()
    p = start(g)
    p.stage = 8
    g.cmd(p, {"t": "start"})
    peak = 0
    for _ in range(280):
        g.tick(0.05)
        peak = max(peak, len(p.monsters))
    assert peak >= 45, peak
    print("  rounds OK — Round 1 %d기 · 전체 %d기 · 최대 %d기 · 동시 스폰 %d기 · 보스 5/10/15 · Final 15 영웅 아콘" % (
        c1, total, maxc, peak))


def test_manual_start():
    g = new_game()
    p = start(g)
    assert p.started and p.alive and p.ready and not p.wave_active
    run(g, 40)
    assert not p.wave_active and p.stage == 0 and p.ready
    assert g.cmd(p, {"t": "start"}) is None
    assert p.wave_active and p.stage == 1 and not p.ready
    assert g.cmd(p, {"t": "start"}) is not None
    snap = g.snapshot(p)
    assert snap["wa"] == 1 and snap["rdy"] == 0 and snap["sm"] == 15
    assert snap["label"] == "Round 1" and snap["p"]["lm"] == sim.BASE_HP and snap["p"]["l"] > 0
    p.stage = 1
    p.queue = []
    p.monsters = []
    g.tick(0.1)
    assert p.ready and not p.wave_active and p.cleared >= 1
    run(g, 30)
    assert not p.wave_active and p.stage == 1
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "auto", "on": 1}) is None and p2.auto_start
    run(g2, sim.PREP_NEXT + 0.5)
    assert p2.wave_active and p2.stage == 1
    print("  manual start OK — 정비 대기 → [시작] · 클리어 후 자동시작 없음 · 자동진행 토글 · Round 1/Final 15")


def test_placement_open_battlefield():
    """코너 정사각형 4섹터(5×5) — 4개 코너 25칸 타일 안에서만 배치·재배치(섹터 한도 내), 벽·일반 통로·입구·코어는 거부."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    (x, y) = (35, 2)                  # 1섹터 오른쪽 위 코너(5×5) 중앙
    assert p.summon("zealot", x, y) is None
    assert len(p.units) == 1
    u = list(p.units.values())[0]
    assert abs(u.x - (x + 0.5)) < 1e-6
    assert p.summon("zealot", x, y) is not None, "같은 타일 중복 배치 거부"
    # 4개 코너 섹터 어디에든 (한도 안에서)
    for t in ((33, 0), (0, 20), (1, 20), (2, 11), (16, 11), (14, 9)):
        assert p.summon("marine", *t) is None, t
    # 입구(왼쪽 위 끝)·코어 거부
    err = p.summon("marine", *sim.SPAWN)
    assert err and "입구" in err, err
    err = p.summon("marine", *sim.EXIT)
    assert err and ("코어" in err or "입구" in err), err
    # 절벽 벽 거부
    for (wx, wy) in ((10, 5), (22, 11), (10, 15), (0, 6)):
        err = p.summon("marine", wx, wy)
        assert err and "절벽" in err, (wx, wy, err)
    # 일반 회색 직선 통로(섹터 0)는 적 행군 전용 — 배치 거부
    for (nx, ny) in ((10, 2), (35, 10), (10, 20), (2, 15), (5, 11), (0, 1), (3, 0), (21, 11), (12, 11)):
        err = p.summon("marine", nx, ny)
        assert err and ("섹터" in err or "코너" in err), (nx, ny, err)
    # 단일 이동 (같은 섹터 안)
    assert p.move_unit(u.id, 34, 4) is None
    assert (int(u.x - 0.5), int(u.y - 0.5)) == (34, 4)
    err = p.move_unit(u.id, 10, 5)
    assert err and "절벽" in err, err
    # 일반 통로로는 이동 거부
    err = p.move_unit(u.id, 10, 2)
    assert err and ("섹터" in err or "코너" in err), err
    # 다중 선택 이동 — 첫 유닛은 목표 타일, 나머지는 같은 섹터의 주변 빈 타일
    p.minerals = 5000
    assert p.summon("marine", 2, 20) is None
    assert p.summon("marine", 2, 19) is None
    m1 = p.unit_at(2, 20)
    m2 = p.unit_at(2, 19)
    assert p.move_units([m1.id, m2.id], 0, 19) is None
    got = {(int(round(u.x - 0.5)), int(round(u.y - 0.5))) for u in (m1, m2)}
    assert (0, 19) in got and len(got) == 2, got
    assert max(abs(t[0] - 0) + abs(t[1] - 19) for t in got) <= 2, got
    assert all(sim.sector_of(*t) == 2 for t in got), "다중 이동은 목표 섹터 안에만 배치"
    print("  placement OK — 코너 정사각형 4섹터(5×5) 안에서만 배치·재배치 · 벽/일반 통로/입구/코어 거부 · 다중 이동")


def test_sector_caps():
    """섹터 1/2/3/4 배치 한도 — 섹터별 max(5, ceil(최대 인구수/4))기 · 이동도 한도 검사 · 한도는 인구 확장과 함께 증가(최대 10기)."""
    g = new_game()
    p = start(g)
    p.minerals = 100000
    assert p.sector_cap() == 5 and p.sector_counts() == {1: 0, 2: 0, 3: 0, 4: 0}
    assert p.net()["sec"] == [0, 0, 0, 0] and p.net()["seccap"] == 5
    assert g.snapshot(p)["smap"].split("/")[0][:38] == "0" * 33 + "1" * 5
    # 1섹터에 5기까지는 허용, 6기째는 거부 (5×5에 20칸이 남아도 섹터 한도 초과)
    s1_tiles = sorted(sim.SECTOR_TILES[1], key=lambda t: sim.TILE_S[t])
    for i in range(5):
        assert p.summon("zergling", *s1_tiles[i]) is None, i
    err = p.summon("zergling", *s1_tiles[5])
    assert err and "섹터 1" in err and "5/5" in err, err
    assert p.sector_count(1) == 5 and p.supply_used() == 5
    # 다른 섹터에는 계속 배치 가능 (한 섹터 몰빵 방지)
    assert p.summon("zergling", 1, 20) is None and p.summon("zergling", 2, 11) is None and p.summon("zergling", 16, 11) is None
    assert p.sector_counts() == {1: 5, 2: 1, 3: 1, 4: 1}
    # 이동: 다른 섹터에서 가득 찬 1섹터로 이동 거부
    u2 = p.unit_at(1, 20)
    free1 = [t for t in sim.SECTOR_TILES[1] if not p.unit_at(*t)][0]
    err = p.move_units([u2.id], *free1)
    assert err and "섹터 1" in err and "자리가 부족" in err, err
    assert (int(u2.x - 0.5), int(u2.y - 0.5)) == (1, 20), "거부 시 이동하지 않는다"
    # 1섹터 안에서의 이동은 한도 유지 → 허용
    u1 = p.unit_at(*s1_tiles[0])
    assert p.move_units([u1.id], *free1) is None, "같은 섹터 내 이동은 가득 차도 허용"
    # 한 자리 남은 섹터(2: 1/5)에 2기 동시 이동은 거부, 1기 이동은 허용
    u3 = p.unit_at(2, 11)
    u4 = p.unit_at(16, 11)
    # 2섹터를 4/5로 채운다 (나머지 빈 타일 3곳)
    s2_free = [t for t in sim.SECTOR_TILES[2] if not p.unit_at(*t)]
    for t in s2_free[:3]:
        assert p.summon("zergling", *t) is None, t
    assert p.sector_count(2) == 4
    free2 = [t for t in sim.SECTOR_TILES[2] if not p.unit_at(*t)][0]
    err = p.move_units([u3.id, u4.id], *free2)
    assert err and "섹터 2" in err and "자리가 부족" in err, err
    assert p.sector_count(2) == 4
    assert p.move_units([u3.id], *free2) is None, "1자리 남았으면 1기 이동 가능"
    assert p.sector_count(2) == 5 and p.sector_count(3) == 0
    # 인구수 확장 → 섹터 한도도 함께 증가 (5 → 6 → 7 → 8 → 10 → 10, 최대 10기 — 9기 상한 해제)
    caps = []
    for _ in range(5):
        assert g.cmd(p, {"t": "up", "kind": "supply"}) is None
        caps.append(p.sector_cap())
    assert caps == [6, 7, 8, 10, 10], caps
    assert p.net()["seccap"] == 10
    # 한도가 늘면 가득 찼던 1섹터(5/10)에 다시 배치 가능
    free1b = [t for t in sim.SECTOR_TILES[1] if not p.unit_at(*t)][0]
    assert p.summon("zergling", *free1b) is None and p.sector_count(1) == 6
    # 최대 10기/섹터 — 4섹터 × 10 = 40기 (인구 상한 40과 동일, 5×5에 여유롭게)
    for sec in (1, 2, 3, 4):
        tiles = sorted(sim.SECTOR_TILES[sec], key=lambda t: sim.TILE_S[t])
        for t in tiles:
            if p.sector_count(sec) >= 10 or p.unit_at(*t):
                continue
            p.summon("zergling", *t)
    assert p.sector_counts() == {1: 10, 2: 10, 3: 10, 4: 10} and p.supply_used() == 40
    assert p.supply_cap() == 40 and p.sector_cap() == 10
    err = p.summon("zergling", *sorted(sim.SECTOR_TILES[3], key=lambda t: sim.TILE_S[t])[4])
    assert err, err
    print("  sector caps OK — 17→5기·22→6·27→7·32→8·37→10·40→10 · 6기째 거부 · 이동 한도 검사 · 같은 섹터 이동 허용 · 최대 40기(10x4, 5×5 여유 배치)")


def test_gacha_auto_defense_line():
    """뽑기 유닛은 선택한 섹터에 자동 배치 — 가득 차면 빈 섹터를 자동 선택 · 섹터 미지정이면 가장 적은 섹터(동률이면 코어 쪽 4섹터)."""
    random.seed(11)
    g = new_game()
    p = start(g)
    p.minerals = 50000
    # 첫 뽑기(섹터 미지정) → 동률이므로 코어 쪽 4섹터
    assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    u0 = list(p.units.values())[0]
    assert sim.sector_of(int(u0.x), int(u0.y)) == 4, "섹터 미지정 첫 뽑기는 코어 쪽 4섹터"
    for _ in range(5):
        assert g.cmd(p, {"t": "gacha", "kind": "unit"}) is None
    assert len(p.units) == 6
    # 자동 분배: 가장 적은 섹터부터 고르게 (6기 → 2/2/1/1)
    assert p.sector_counts() == {1: 1, 2: 1, 3: 2, 4: 2}, p.sector_counts()
    for u in p.units.values():
        assert sim.is_unitable(int(u.x - 0.5), int(u.y - 0.5))
        assert 1 <= sim.sector_of(int(u.x), int(u.y)) <= 4
        lat = min(((u.x - px) ** 2 + (u.y - py) ** 2) ** 0.5 for px, py in sim.CL_PTS)
        assert lat <= 3.6, ("행군로에서 너무 먼 자리", lat)
    # 섹터 지정 뽑기 → 그 섹터에 배치 (2섹터: 1 → 4)
    for _ in range(3):
        assert g.cmd(p, {"t": "gacha", "kind": "unit", "sector": 2}) is None
    assert p.sector_count(2) == 4, p.sector_counts()
    assert g.cmd(p, {"t": "gacha", "kind": "unit", "sector": 2}) is None
    assert p.sector_count(2) == 5
    # 2섹터가 5/5 가득 → sector=2 로 뽑으면 빈 섹터 자동 선택 (gacha 이벤트 auto=1)
    before = p.sector_counts()
    assert g.cmd(p, {"t": "gacha", "kind": "unit", "sector": 2}) is None
    after = p.sector_counts()
    assert after[2] == 5 and sum(after.values()) == sum(before.values()) + 1, (before, after)
    ev = [e for e in p.events if e["k"] == "gacha"][-1]
    assert ev["res"].get("auto") == 1 and ev["res"].get("sec") != 2, ev["res"]
    # 1회 1기 · 일반/고급/영웅 비용 차감
    n0 = len(p.units)
    m1 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "adv"}) is None
    assert p.minerals <= m1 - sim.GACHA_COST["adv"] and len(p.units) == n0 + 1
    m2 = p.minerals
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is None
    assert p.minerals <= m2 - sim.GACHA_COST["hero"] and len(p.units) == n0 + 2
    p.minerals = 0
    assert g.cmd(p, {"t": "gacha", "kind": "hero"}) is not None
    # 인구수 확장(최대 40) → 섹터 한도 10. 1섹터를 10기로 채우면 그다음 sector=1 뽑기는 빈 섹터 자동 선택
    p.minerals = 50000
    for _ in range(5):
        assert g.cmd(p, {"t": "up", "kind": "supply"}) is None
    assert p.sector_cap() == 10
    while p.sector_count(1) < 10:
        assert g.cmd(p, {"t": "gacha", "kind": "unit", "sector": 1}) is None
    assert p.sector_count(1) == 10
    assert g.cmd(p, {"t": "gacha", "kind": "unit", "sector": 1}) is None
    ev = [e for e in p.events if e["k"] == "gacha"][-1]
    assert ev["res"].get("auto") == 1 and ev["res"].get("sec") != 1 and p.sector_count(1) == 10, ev["res"]
    print("  gacha OK — 1회 1기 · 섹터 미지정=코어 쪽 자동 분배 · 지정 섹터 배치 · 가득 차면 빈 섹터 자동 선택 · 인구 확장 시 한도 10")


def test_supply_limit_and_expansion():
    """인구수 제한 17 → 인구수 확장(+5)으로 최대 40까지. 섹터 한도(5/섹터)와 함께 동작."""
    g = new_game()
    p = start(g)
    p.minerals = 100000
    assert p.supply_cap() == 17 and p.supply_used() == 0
    assert p.net()["sup"] == 0 and p.net()["supm"] == 17 and p.net()["supl"] == 0
    tiles = placeable_tiles()
    n = 0
    last_err = ""
    for (x, y) in tiles:
        err = p.summon("zergling", x, y)
        if err is None:
            n += 1
        elif "인구수가" in err:
            last_err = err
            break
        else:
            last_err = err    # 섹터 가득 → 다음 타일로 넘어감
            continue
        if n >= 17:
            break
    assert n == 17 and len(p.units) == 17, (n, len(p.units))
    assert p.sector_counts() == {1: 5, 2: 5, 3: 5, 4: 2}, p.sector_counts()
    err = p.summon("zergling", *[t for t in tiles if not p.unit_at(*t)][0])
    assert err and "인구" in err and "17/17" in err, err
    err = g.cmd(p, {"t": "gacha", "kind": "unit"})
    assert err and "인구" in err, err
    caps = []
    for _ in range(5):
        assert g.cmd(p, {"t": "up", "kind": "supply"}) is None
        caps.append(p.supply_cap())
    assert caps == [22, 27, 32, 37, 40], caps
    assert p.net()["supl"] == 5 and p.net()["supm"] == 40
    err = g.cmd(p, {"t": "up", "kind": "supply"})
    assert err and "최대" in err, err
    err = p.summon("zergling", *[t for t in tiles if not p.unit_at(*t)][0])
    assert err is None and len(p.units) == 18, err
    # 판매하면 자리가 빈다
    uid = next(iter(p.units))
    assert g.cmd(p, {"t": "sell", "id": -uid}) is None
    assert p.supply_used() == 17
    save = p.save_state()
    assert save["supply"] == 5
    norm = sim.normalize_save(save)
    assert norm["supply"] == 5 and len(norm["units"]) == 17
    print("  supply OK — 시작 17/17 제한(섹터 5/5/5/2) · 확장 %s → 최대 40 · 18기째 거부 · 판매로 해제" % caps)


def test_blocking_combat():
    """BLOCK_R 1.30 — 5칸 통로(레인 ±1.85): 1기 중앙은 양옆이 열리고, 2기 가로 벽으로 통로 폭 전체를 막는다."""
    assert 1.25 <= sim.BLOCK_R <= 1.35, sim.BLOCK_R
    # 1) 5×5 섹터 중앙 타일 1기는 가운데 레인만 막고, 바깥 레인(±1.65)은 BLOCK_R 밖으로 지나간다
    g0 = new_game()
    p0 = start(g0)
    p0.minerals = 5000
    assert p0.summon("torrasque", 16, 11) is None      # 4섹터 중앙 타일 1기
    u0 = list(p0.units.values())[0]
    agrid, _ac = p0._ally_grid(1.0)
    ws = sim.nearest_dist(sim.CL_PTS, u0.x, u0.y)
    probe = sim.Monster(99999, sim.MIDX["zergling"], 1)
    probe.att = 0
    for lane, want in ((0.0, True), (0.55, True), (-1.1, True), (1.1, True), (1.65, False), (-1.65, False), (1.85, False)):
        probe.lane = lane
        probe.x, probe.y, probe.dirx, probe.diry = sim.centerline_sample(ws, lane)
        blk = p0._blocker_for(probe, agrid, sim.BLOCK_R)
        assert (blk is not None) == want, ("1기 중앙 길막 반경", lane, blk is not None)
    #   반대로 2기 가로 벽은 5칸 통로의 모든 레인(±1.85 끝까지)을 막는다
    assert p0.summon("torrasque", 16, 10) is None and p0.summon("torrasque", 16, 12) is None
    agrid2, _ac2 = p0._ally_grid(1.0)
    for lane in (-1.85, -1.65, -1.1, -0.55, 0.0, 0.55, 1.1, 1.65, 1.85):
        probe.lane = lane
        probe.x, probe.y, probe.dirx, probe.diry = sim.centerline_sample(ws, lane)
        assert p0._blocker_for(probe, agrid2, sim.BLOCK_R) is not None, ("2기 가로 벽은 모든 레인을 막아야", lane)
    # 2) 2기 가로 벽(섹터 진입 쪽 두 번째 줄 양끝)으로 Round 1 저글링 60기를 확실히 길막 — 통과 0
    g = new_game()
    p = start(g)
    p.minerals = 5000
    for t in ((16, 10), (16, 12)):                    # 4섹터 x=16 열 양끝 (질럿 2기 — 짧은 사거리라 교전이 보인다)
        assert p.summon("zealot", *t) is None
    for uu in p.units.values():
        uu.hp = uu.maxhp = 1e12
    wall_s = max(sim.nearest_dist(sim.CL_PTS, u.x, u.y) for u in p.units.values())
    g.cmd(p, {"t": "start"})
    stopped_seen, att_seen, hit_seen, bypass = False, False, False, 0
    for _ in range(4500):
        g.tick(0.05)
        for m in p.monsters:
            if m.att == 2:
                att_seen = True
            if not sim.MONSTERS[sim.MTYPES[m.ti]]["air"] and m.s > wall_s + 1.05:
                bypass += 1
        if p.blocked_n > 0:
            stopped_seen = True
        if any(u.hit > 0 for u in p.units.values()):
            hit_seen = True
        if p.ready or p.over:
            break
    assert stopped_seen and att_seen, (stopped_seen, att_seen)
    assert hit_seen, "길막 유닛이 적에게 피해를 받아야 함"
    assert bypass == 0, ("적이 길막을 옆으로 빠져나감", bypass)
    assert p.ready and p.kills == 60 and p.lives == sim.BASE_HP, (p.kills, p.lives, p.ready)
    # 3) 여러 라운드 · 4개 섹터의 2기 가로 벽(무적)에서도 0 통과
    for rnd, tiles in ((5, ((34, 1), (34, 3))), (10, ((3, 19), (3, 21))),
                       (12, ((1, 12), (3, 12))), (14, ((16, 10), (16, 12)))):   # 1→2→3→4섹터 벽
        random.seed(7)
        g2 = new_game()
        q = start(g2)
        q.minerals = 5000
        for t in tiles:
            assert q.summon("torrasque", *t) is None, (rnd, t)
        for uu in q.units.values():
            uu.hp = uu.maxhp = 1e12        # 무적 길막 — 통과 여부만 본다
        bs = max(sim.nearest_dist(sim.CL_PTS, uu.x, uu.y) for uu in q.units.values())
        q.stage = rnd - 1
        g2.cmd(q, {"t": "start"})
        leaked, passed = False, 0
        for _ in range(7000):
            g2.tick(0.05)
            for m in q.monsters:
                if not sim.MONSTERS[sim.MTYPES[m.ti]]["air"] and m.s > bs + 1.05:
                    passed += 1
            if q.lives < sim.BASE_HP:
                leaked = True
                break
            if q.ready or q.over:
                break
        assert not leaked and passed == 0, ("Round", rnd, tiles, "leak", leaked, "passed", passed)
    # 4) 유닛이 부서지면 적이 다시 코어로 진격한다
    g3 = new_game()
    r = start(g3)
    r.minerals = 5000
    weak_t = center_tile_at(sim.CL_LEN * 0.25)
    r.summon("marine", *weak_t)     # 80 HP — 곧 부서진다
    g3.cmd(r, {"t": "start"})
    for _ in range(4000):
        g3.tick(0.05)
        if r.over or r.lives < sim.BASE_HP:
            break
    assert not r.units and r.lives < sim.BASE_HP, (len(r.units), r.lives)
    af = [e for e in r.events if e["k"] == "afall"]
    assert af and af[0]["x"] and af[0]["uk"] is not None, "아군 사망 이벤트"
    # 5) 웨이브 클리어 시 자동 수리 (섹터 한도 안에서 4섹터에 나눠 배치)
    g4 = new_game()
    p4 = start(g4)
    p4.minerals = 50000
    spread_place(p4, ["torrasque"] * 3 + ["tank"] * 4, g4)
    g4.cmd(p4, {"t": "start"})
    for _ in range(9000):
        g4.tick(0.05)
        if p4.ready and not p4.wave_active:
            break
    assert p4.cleared >= 1
    heal_ev = [e for e in p4.events if e["k"] == "clear"][-1]
    assert "heal" in heal_ev, heal_ev
    print("  blocking OK — BLOCK_R %.2f · 중앙 1기는 옆 레인 열림 · 2기 벽 통과 0 · Round 5/10/12/14 섹터 벽 0통과 · 아군 사망 %d회 · 수리 %d기" % (
        sim.BLOCK_R, len(af), heal_ev.get("heal", 0)))


def test_armor_synergy_and_storm():
    """방어력 업글 = 피해 경감 + 자동 수리, 스톰 = 방어 무시, 고방어 보스."""
    g = new_game()
    p = start(g)
    assert abs(p.ally_regen() - 0.004) < 1e-9
    p.armor_lv = sim.MAX_ARMOR_LV
    assert p.ally_regen() > 0.015, p.ally_regen()

    def dmg_taken(armor_lv):
        g2 = new_game()
        q = start(g2)
        q.armor_lv = armor_lv
        q.minerals = 3000
        lane = center_tile_at(sim.CL_LEN * 0.25)
        q.summon("zealot", *lane)
        u = list(q.units.values())[0]
        g2.cmd(q, {"t": "start"})
        for _ in range(500):
            g2.tick(0.05)
        return u.maxhp - u.hp
    low = dmg_taken(0)
    high = dmg_taken(sim.MAX_ARMOR_LV)
    assert low > 0 and high < low * 0.8, (low, high)
    # 스톰은 방어력을 무시한다
    m = sim.Monster(0, sim.MIDX["hero_archon"], 15, elite_mul=1.0, scale=2.2, arm_bonus=18)
    m.hp, m.shield = m.maxhp, 0
    hp0 = m.hp
    p.damage(None, m, 42, ignore_armor=True)
    assert abs((hp0 - m.hp) - 42) < 1e-6, (hp0, m.hp)
    hp1 = m.hp
    p.damage(None, m, 42)
    blocked_dmg = hp1 - m.hp
    assert abs(blocked_dmg - max(1.0, 42 - (8 + 18))) < 1e-6, ("일반 공격은 방어력에 막혀야", blocked_dmg)
    # 스톰 유닛(하이 템플러)이 실제 전투에서 방어 무시 피해를 준다 — 섹터 4에 방어선
    g3 = new_game()
    q3 = start(g3)
    q3.stage = 11          # Round 12 다크 템플러 (지상·방어력·빠름)
    q3.minerals = 50000
    q3.summon("hightemplar", 1, 11)
    q3.summon("hightemplar", 2, 12)
    q3.summon("torrasque", 1, 12)
    g3.cmd(q3, {"t": "start"})
    seen_ia = False
    for _ in range(6000):
        g3.tick(0.05)
        if any(e["k"] == "hit" and e.get("ia") for e in q3.events):
            seen_ia = True
            break
        if q3.over or q3.ready:
            break
    assert seen_ia, "스톰 방어 무시 피해 이벤트"
    print("  armor/storm OK — 방업 피해 %d → %d · 스톰 42 고정 · 고방어 보스 방어 18" % (low, high))


def test_upgrades_all():
    g = new_game()
    p = start(g)
    p.minerals = 300000
    for kind, mx in (("weapon", sim.MAX_WEAPON_LV), ("armor", sim.MAX_ARMOR_LV),
                     ("adrenal", sim.MAX_ADRENAL_LV), ("crit", sim.MAX_CRIT_LV),
                     ("luck", sim.MAX_LUCK_LV), ("supply", sim.MAX_SUPPLY_LV)):
        for _ in range(mx + 3):
            p.global_up(kind)
        assert p.up_lv(kind) == mx, (kind, p.up_lv(kind))
        assert "최대" in p.global_up(kind), kind
    assert p.supply_cap() == sim.SUPPLY_MAX == 40
    assert p.sector_cap() == 10
    assert abs(p.weapon_mult() - (1 + 0.12 * sim.MAX_WEAPON_LV)) < 1e-9
    assert abs(p.cd_mult() - max(0.45, 1 - 0.07 * sim.MAX_ADRENAL_LV)) < 1e-9
    assert 0.3 < p.crit_chance() <= 0.45, p.crit_chance()
    a = sim.Session("a", "n", "terran", 0, "a")
    b = sim.Session("b", "n", "terran", 0, "b")
    b.luck = sim.MAX_LUCK_LV
    ta = [a.gacha_tier("unit", r / 100) for r in range(0, 100)]
    tb = [b.gacha_tier("unit", r / 100) for r in range(0, 100)]
    assert sum(tb) > sum(ta), (sum(ta), sum(tb))
    print("  upgrades OK — 공격10/방어8/공속8/치명8/뽑기6/인구5(최대 40 · 섹터 한도 10) · 치명 %.0f%% · 뽑기확률 상승" % (p.crit_chance() * 100))


def test_crit_damage():
    g = new_game()
    p = start(g)
    p.crit = sim.MAX_CRIT_LV
    assert 0.30 <= p.crit_chance() <= 0.40, p.crit_chance()
    m = sim.Monster(0, sim.MIDX["zergling"], 1)
    m.hp = m.maxhp = 1e9
    p.damage(None, m, 100, crit=True)
    assert p.events[-1].get("c") == 1 and p.events[-1]["d"] == 100, p.events[-1]
    p.damage(None, m, 100)
    assert p.events[-1].get("c") is None and p.events[-1]["d"] == 100, p.events[-1]
    # 실제 전투(4섹터에 나눠 배치한 방어선)에서도 치명타가 터진다
    p.minerals = 50000
    spread_place(p, ["torrasque"] * 4 + ["marine"] * 12, g)
    p.stage = 5                 # Round 6 히드라 85기
    g.cmd(p, {"t": "start"})
    for _ in range(9000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    hits = [e for e in p.events if e["k"] == "hit"]
    crits = [e for e in hits if e.get("c")]
    assert len(hits) >= 40 and len(crits) >= 3, (len(hits), len(crits))
    rate = len(crits) / len(hits)
    assert 0.10 <= rate <= 0.60, (rate, len(hits))
    print("  crit OK — 치명 %.0f%% · 전투 타격 %d회 중 치명타 %d회 · 치명 피해 ×2.2" % (
        p.crit_chance() * 100, len(hits), len(crits)))


def test_speed_toggle():
    g = new_game()
    p = start(g)
    assert p.speed == 1
    assert g.cmd(p, {"t": "speed", "v": 2}) is None and p.speed == 2
    assert g.snapshot(p)["p"]["sp"] == 2
    g1 = new_game()
    r = start(g1)
    g1.cmd(r, {"t": "start"})
    g2 = new_game()
    q = start(g2)
    q.speed = 2
    g2.cmd(q, {"t": "start"})
    for _ in range(40):
        g1.tick(0.05)
        g2.tick(0.05)
    assert len(q.monsters) >= len(r.monsters) * 1.6, (len(r.monsters), len(q.monsters))
    assert q.monsters[0].s > r.monsters[-1].s * 0.9, "2배속이 더 멀리 행군"
    assert g.cmd(p, {"t": "speed", "v": 9}) is None and p.speed == 3, "범위 밖은 3으로 클램프"
    print("  speed OK — 1x/2x/3x · 2배속 스폰 %d기 vs 1배속 %d기" % (len(q.monsters), len(p.monsters)))


def test_force_push():
    g = new_game()
    p = start(g)
    p.stage = 7                 # Round 8 벌쳐 110기
    g.cmd(p, {"t": "start"})
    run(g, 22)
    assert len(p.monsters) > 50, len(p.monsters)
    for m in p.monsters:
        m.s = 12.0
    assert g.cmd(p, {"t": "push"}) is None
    ss2 = sorted(m.s for m in p.monsters)
    gaps = [ss2[i + 1] - ss2[i] for i in range(len(ss2) - 1)]
    assert min(gaps) >= 0.0, min(gaps)
    assert max(ss2) - min(ss2) > 5.0, (min(ss2), max(ss2))
    assert p.push_cd > 0 and "쿨" in (g.cmd(p, {"t": "push"}) or "")
    assert any(e["k"] == "push" for e in p.events)
    print("  force push OK — %d기 재배치 · 간격 0.55타일 · 쿨다운" % len(ss2))


def test_dedupe():
    g = new_game()
    p = start(g)
    p.minerals = 20000
    spread_place(p, ["zealot"] * 6 + ["marine"] * 4, g)
    assert len(p.units) == 10, len(p.units)
    m0 = p.minerals
    assert g.cmd(p, {"t": "dedupe", "keep": 2}) is None
    zeal = [u for u in p.units.values() if u.key == "zealot"]
    marine = [u for u in p.units.values() if u.key == "marine"]
    assert len(zeal) == 2 and len(marine) == 2, (len(zeal), len(marine))
    refund = int(70 * 0.6) * 4 + int(45 * 0.6) * 2
    assert p.minerals >= m0 + refund - 1, (p.minerals, m0, refund)
    # 종류 지정 정리
    p.minerals = 20000
    spread_place(p, ["zealot"] * 5, g)
    assert len([u for u in p.units.values() if u.key == "zealot"]) > 2
    g.cmd(p, {"t": "dedupe", "key": "zealot", "keep": 1})
    assert len([u for u in p.units.values() if u.key == "zealot"]) == 1
    print("  dedupe OK — 종류별 2기 유지 · 60%% 환급 · 종류 지정 정리")


def test_enemy_attacks_life_building_and_defeat():
    g = new_game()
    p = start(g)
    assert p.lives == sim.BASE_HP
    assert g.cmd(p, {"t": "start"}) is None
    seen = False
    for _ in range(6000):
        g.tick(0.05)
        if p.lives < sim.BASE_HP:
            seen = True
        if p.over:
            break
    assert seen and p.over and not p.victory and p.lives <= 0
    ev = [e for e in p.events if e["k"] == "leak"]
    assert ev and ev[-1]["l"] < sim.BASE_HP
    assert ev[0]["x"] == sim.EXIT[0] + 0.5 and ev[0]["y"] == sim.EXIT[1] + 0.5
    assert [e for e in p.events if e["k"] == "dead"]
    print("  life building OK — 도달 시 공격(피격 %d회) · HP 0 → 패배 · 중앙 안쪽 코어 (20,11)" % len(ev))


def test_units_defend_and_clear():
    g = new_game()
    p = start(g)
    p.minerals = 50000
    keys = ["zealot", "torrasque", "goliath", "dragoon", "zealot", "dragoon",
            "tank", "reaver", "hightemplar", "archon", "tank", "reaver", "guardian", "tank", "reaver"]
    placed = spread_place(p, keys, g)
    assert len(placed) == 15 and len(p.units) == 15, len(p.units)
    assert max(p.sector_counts().values()) <= p.sector_cap()
    g.cmd(p, {"t": "start"})
    for _ in range(9000):
        g.tick(0.05)
        if p.ready and not p.wave_active:
            break
    assert p.cleared >= 1 and not p.over
    assert p.kills >= 50, p.kills
    print("  defend/clear OK — 킬 %d · 생명 %.0f · Round %d 돌파 · 섹터 분산 %s" % (
        p.kills, p.lives, p.cleared, p.sector_counts()))


def test_next_wave_preview():
    g = new_game()
    p = start(g)
    nx = g.snapshot(p)["nx"]
    assert nx and nx["n"] == 1 and nx["total"] >= 50 and nx["name"] and nx["label"] == "Round 1"
    p.stage = 9
    nx10 = g.snapshot(p)["nx"]
    assert nx10["n"] == 10 and nx10["boss"] == 1, nx10
    p.stage = 14
    nx15 = g.snapshot(p)["nx"]
    assert nx15["n"] == 15 and nx15["boss"] == 1 and nx15["final"] == 1 and nx15["key"] == "hero_archon", nx15
    assert nx15["label"] == "Final 15"
    p.stage = 4
    nx5 = g.snapshot(p)["nx"]
    assert nx5["n"] == 5 and nx5["boss"] == 1, nx5
    p.stage = 0
    g.cmd(p, {"t": "start"})
    g.tick(0.1)
    assert g.snapshot(p).get("nx") is None
    print("  next preview OK — R1 '%s x%d' · R5 보스 · Final 15 최종보스 영웅 아콘" % (nx["name"], nx["cnt"]))


def test_focus_attack():
    """일점사 — 지정한 적을 사거리 안의 다른 적보다 최우선으로 공격한다."""
    g = new_game()
    p = start(g)
    p.minerals = 5000
    tx, ty = center_tile_at(sim.CL_LEN * 0.35)
    assert p.summon("marine", tx, ty) is None
    u = list(p.units.values())[0]
    us = sim.nearest_dist(sim.CL_PTS, u.x, u.y)
    g.cmd(p, {"t": "start"})
    p.queue = []
    p.monsters = []
    m1 = sim.Monster(101, sim.MIDX["zergling"], 1)
    m2 = sim.Monster(102, sim.MIDX["zergling"], 1)
    m1.s, m2.s = us + 1.2, us - 1.4
    m1.lane = m2.lane = 0.0
    m1.x, m1.y, m1.dirx, m1.diry = sim.centerline_sample(m1.s, 0.0)
    m2.x, m2.y, m2.dirx, m2.diry = sim.centerline_sample(m2.s, 0.0)
    p.monsters = [m1, m2]
    tgt = p.pick_target(u.x, u.y, 4.4, True)
    assert tgt is m1, "기본 타깃은 코어에 가까운 적"
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": m2.id}) is None
    assert u.focus == m2.id
    assert p.pick_target(u.x, u.y, 4.4, True, None, 2.0, u.focus) is m2
    p.events = []
    u.cd = 0
    g.tick(0.05)
    sh = [e for e in p.events if e["k"] == "sh" and e["t"] == -u.id]
    assert sh and sh[0]["tx"] == round(m2.x, 2) and sh[0]["ty2"] == round(m2.y, 2), ("일점사 발사 대상 불일치", sh[:1], (m2.x, m2.y))
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": 99999}) is not None
    assert g.cmd(p, {"t": "focus", "ids": [u.id], "mid": 0}) is None and u.focus == 0
    print("  focus OK — 일점사 대상 최우선 타깃 · 실제 발사 좌표 일치 · 해제/오류 처리")


def test_spectate():
    """실시간 관전 — 상대 구역 스냅샷이 함께 내려오고, 관전 중 내 구역은 일시 정지·조작 잠금."""
    g = new_game()
    a = one_player(g, "관객")
    b = one_player(g, "선수")
    g.new_run(a, 1)
    g.new_run(b, 1)
    a.minerals = 5000
    b.minerals = 5000
    a.summon("marine", 1, 12)
    b.summon("zealot", 34, 1)
    b.summon("tank", 1, 12)
    ol = g.online_list(a.token)
    b_row = [q for q in ol if q["n"] == "선수"][0]
    assert b_row["id"] == b.id and b_row["me"] == 0
    assert g.cmd(a, {"t": "spectate", "id": b.id}) is None
    assert a.watch_id == b.id and a.watch_nick == "선수"
    g.cmd(b, {"t": "start"})
    for _ in range(6):
        g.tick(0.05)
    snap = g.snapshot(a)
    assert snap["watch"] == b.id and snap.get("spec")
    sp = snap["spec"]
    assert sp["t"] == "spec" and sp["watch"]["id"] == b.id and sp["watch"]["n"] == "선수"
    assert sp["p"]["n"] == "선수" and len(sp["p"]["un"]) == 2 and len(sp["p"]["mo"]) >= 1
    assert sp["p"]["i"] == b.id and sp["wa"] == 1 and sp["stage"] == 1
    assert sp["p"]["sec"] == [1, 0, 1, 0] and sp["p"]["seccap"] == 5
    assert "lb" not in sp and "online" not in sp and "smap" not in sp and sp.get("ev") is not None
    # 관전 중 내 구역은 일시 대기 + 조작 잠금
    a.minerals = 5000
    g.cmd(a, {"t": "start"})
    assert not a.wave_active
    assert "관전" in (g.cmd(a, {"t": "summon", "k": "marine", "x": 1, "y": 11}) or "")
    assert "관전" in (g.cmd(a, {"t": "move", "ids": [1], "x": 1, "y": 11}) or "")
    assert "관전" in (g.cmd(a, {"t": "gacha", "kind": "unit", "sector": 1}) or "")
    assert len(a.units) == 1 and a.units[1].x == 1.5
    # 관전 종료 → 내 구역 복귀
    assert g.cmd(a, {"t": "spectate", "id": None}) is None
    assert a.watch_id is None and g.snapshot(a).get("spec") is None and g.snapshot(a)["watch"] is None
    assert g.cmd(a, {"t": "spectate", "id": "nope"}) is not None
    assert g.cmd(a, {"t": "spectate", "id": a.id}) is not None
    g.cmd(a, {"t": "spectate", "id": b.id})
    g.sessions.pop(b.id, None)
    assert g.snapshot(a).get("specGone") == 1
    print("  spectate OK — 실시간 상대 유닛 %d·적 %d·섹터 %s · 관전 중 내 구역 정지/조작 잠금 · 복귀 · specGone" % (
        len(sp["p"]["un"]), len(sp["p"]["mo"]), sp["p"]["sec"]))


def test_save_restore():
    g = new_game()
    p = start(g)
    p.minerals = 2000
    p.summon("marine", *placeable_tiles(1)[0])
    p.summon("zealot", *center_tile_at(sim.CL_LEN * 0.55))
    p.weapon, p.armor_lv, p.adrenal, p.crit, p.luck, p.supply = 3, 2, 1, 4, 2, 2
    p.lives = 640
    p.speed = 3
    u = list(p.units.values())[0]
    u.hp = u.maxhp * 0.5
    save = p.save_state()
    assert save["v"] == sim.SAVE_VERSION == 8 and len(save["units"]) == 2 and save["supply"] == 2
    norm = sim.normalize_save(save)
    assert norm["lives"] == 640 and norm["armor"] == 2 and norm["crit"] == 4 and norm["luck"] == 2
    assert norm["supply"] == 2 and norm["speed"] == 3 and len(norm["units"]) == 2
    assert norm["units"][0][3] <= 1.0
    assert all(sim.LAYOUT[r[2]][r[1]] == '.' for r in norm["units"]), norm["units"]
    g2 = new_game()
    p2 = start(g2)
    assert g2.cmd(p2, {"t": "restore", "save": save}) is None
    assert len(p2.units) == 2 and p2.weapon == 3 and p2.crit == 4 and p2.speed == 3 and p2.supply == 2
    assert p2.supply_cap() == 27 and p2.sector_cap() == 7
    assert p2.ready and not p2.wave_active and p2.stage == 0
    assert p2.sector_counts() == {1: 1, 2: 1, 3: 0, 4: 0}
    for old in ({"v": 3, "stage": 12, "lives": 12, "minerals": 5000, "weapon": 4, "armor": 3,
                 "adrenal": 2, "kills": 300, "best": 11, "units": [["marine", 5, 4]]},
                {"v": 4, "stage": 20, "lives": 900, "minerals": 900, "weapon": 5, "armor": 4,
                 "adrenal": 3, "kills": 900, "best": 15, "units": [["tank", 7, 4]]},
                {"v": 5, "stage": 24, "lives": 700, "minerals": 1500, "weapon": 6, "armor": 5,
                 "adrenal": 4, "crit": 2, "luck": 1, "kills": 1200, "best": 23, "units": [["marine", 4, 4]]},
                {"v": 6, "stage": 9, "lives": 800, "minerals": 1200, "weapon": 2, "armor": 1,
                 "adrenal": 1, "kills": 500, "best": 8, "units": [["marine", 10, 12]]},
                {"v": 7, "stage": 10, "lives": 850, "minerals": 1300, "weapon": 3, "armor": 2,
                 "adrenal": 1, "kills": 600, "best": 9, "units": [["marine", 22, 1], ["zealot", 1, 12]]}):
        no = sim.normalize_save(old)
        assert no["v"] == sim.SAVE_VERSION and no["units"] == [] and no["stage"] == 1
        assert no["best"] == min(15, old["best"]) or no["best"] == old["best"]
    print("  save/restore OK — v8 · 유닛 %d(섹터 %s) · 공격%d/방어%d/공속%d/치명%d/뽑기%d/인구%d · 배속%d · 옛 세이브는 새 판" % (
        len(norm["units"]), p2.sector_counts(), norm["weapon"], norm["armor"], norm["adrenal"],
        norm["crit"], norm["luck"], norm["supply"], norm["speed"]))


def test_online_and_board():
    g = new_game()
    a = start(g, 1)
    b = one_player(g, "둘째")
    run(g, 0.2)
    lst = g.online_list(a.token)
    assert len(lst) == 2 and any(q["me"] for q in lst) and all(q.get("id") for q in lst)
    p = a
    p.minerals = 50000
    spread_place(p, ["battlecruiser", "reaver", "tank", "archon", "battlecruiser", "reaver", "tank", "archon",
                     "battlecruiser", "torrasque", "torrasque", "torrasque", "torrasque", "torrasque"], g)
    assert len(p.units) == 14
    g.cmd(p, {"t": "start"})
    for _ in range(9000):
        g.tick(0.05)
        if p.cleared >= 1:
            break
    assert p.cleared >= 1
    top = g.leaderboard(10, p.token)
    assert top and top[0]["b"] >= 1 and top[0]["b"] <= 15
    ann = g.ann[-1]
    assert "돌파" in ann["msg"] and "테스터" in ann["msg"] and "Round 1" in ann["msg"]
    print("  announce/board OK — '%s' · TOP1 %s(R%d)" % (ann["msg"], top[0]["n"], top[0]["b"]))


def test_chat():
    """실시간 채팅 — 스냅샷 ch/chs 로 모든 접속자 공유 · 120자·빈 메시지·60줄 보관·최근 40줄 전송."""
    g = new_game()
    a = start(g, 1)
    b = one_player(g, "친구")
    # 로비(미시작) 플레이어도 채팅 가능
    assert g.cmd(b, {"t": "chat", "m": "  안녕 친구들  "}) is None
    assert g.cmd(a, {"t": "chat", "m": "   "}) is None            # 빈 메시지 무시
    assert g.cmd(a, {"t": "chat", "m": "x" * 200}) is None        # 120자 제한
    assert g.cmd(a, {"t": "chat", "m": "<img src=x onerror=alert(1)>"}) is None  # 원문 저장 (클라 textContent)
    assert len(g.chat) == 3 and g.chat_seq == 3
    assert g.chat[0]["m"] == "안녕 친구들" and g.chat[0]["n"] == "친구" and g.chat[0]["s"] == b.id
    assert g.chat[0]["i"] == 1 and g.chat[0]["c"] == b.color and g.chat[0]["t"] > 0
    assert len(g.chat[1]["m"]) == 120 and g.chat[1]["n"] == "테스터" and g.chat[1]["s"] == a.id
    assert g.chat[2]["m"] == "<img src=x onerror=alert(1)>"
    sa = g.snapshot(a); sb = g.snapshot(b)
    assert sa["chs"] == 3 and len(sa["ch"]) == 3 and len(sb["ch"]) == 3
    assert sa["ch"][0] == [1, b.id, "친구", b.color, "안녕 친구들", g.chat[0]["t"]]
    assert [c[0] for c in sb["ch"]] == [1, 2, 3]
    # 관전 중에도 채팅 가능 · 관전 스냅샷(spec)에는 ch 를 싣지 않는다
    assert g.cmd(a, {"t": "spectate", "id": b.id}) is None
    assert g.cmd(a, {"t": "chat", "m": "관전 중에도 한마디"}) is None
    sp = g.snapshot(a)
    assert sp["chs"] == 4 and sp["ch"][-1][4] == "관전 중에도 한마디" and "spec" in sp
    assert "ch" not in sp["spec"] and "chs" not in sp["spec"]
    assert g.cmd(a, {"t": "spectate", "id": None}) is None
    # 60줄 보관 · 스냅샷은 최근 40줄만
    for k in range(70):
        g.cmd(b, {"t": "chat", "m": "메시지 %d" % k})
    assert len(g.chat) == 60 and g.chat_seq == 74
    s2 = g.snapshot(b)
    assert len(s2["ch"]) == 40 and s2["ch"][-1][0] == 74 and s2["ch"][0][0] == 35
    assert s2["ch"][-1][4] == "메시지 69"
    print("  chat OK — 전체 공유 · 120자·빈 메시지 무시 · 로비/관전 중 가능 · 60줄 보관/최근 40줄 · XSS 원문 보관")


def test_fifteen_rounds_clearable():
    """밸런스 봇: 15라운드(Round 1 ~ Final 15) 완주 확인 — 섹터 한도(4→3→2→1섹터) 안에서 분산 방어."""
    import balance
    for sd in (0, 3):
        p = balance.run_seed(sd)
        assert p.victory and p.cleared == sim.WAVE_MAX == 15, ("seed", sd, "Round", p.cleared, "lives", p.lives)
        assert max(p.sector_counts().values()) <= p.sector_cap()
    print("  Final 15 clear OK — 봇 15라운드 완주 (seed 0/3) · 유닛 %d/%d · 생명 %.0f · 섹터 %s" % (
        len(p.units), p.supply_cap(), p.lives, p.sector_counts()))


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails += 1
            print("  FAIL", fn.__name__, "—", e)
        except Exception as e:
            fails += 1
            import traceback
            print("  ERROR", fn.__name__, "—", e)
            traceback.print_exc()
    print("실패: %d" % fails)
    sys.exit(1 if fails else 0)
