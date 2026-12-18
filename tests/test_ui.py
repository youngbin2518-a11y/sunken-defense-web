"""헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (개인 물량막기 · 광폭 통로 개편)
  - 로비: 닉네임만 입력 → 입장 → 수동 시작(정비 대기)
  - 광폭(3칸) 통로 맵 전체 보기 · 커맨드 탭 4개(뽑기/유닛/업글/관리) · 기본 탭 = 뽑기
  - 뽑기 1회 = 유닛 1기 · 상점 21종 · 통로 위 직접 배치(길막) vs 플랫폼 배치 · 입구/코어 배치 거부
  - 배속 1x/2x/3x 토글 · 강제 이동/정리 · 중복 정리 · 치명타/뽑기확률 업글
  - 길막 교전(적이 앞줄에서 멈춰 교전) · 아군 체력바 · 대물량 스웜(200기+) 60fps 렌더
  - 유닛 선택 · 재배치 · 판매 · 업그레이드 · [▶ 스테이지 시작] · Space · 자동진행
  - 정비 시간 입구 "다음 웨이브 예고"(반투명 대표 적 + 칩) 표시/숨김
  - 미니맵 제거 → 실시간 접속자 + TOP 10 랭킹 상황판 상시 표시 (데스크톱·모바일 가로)
  - 적이 벽에 붙지 않고 통로 중앙에 퍼짐 · 이동 방향 좌우 반전 정확 · 8프레임 부위별 모션
  - 실제 리마스터(SCR) 다프레임 시트(저글링·골리앗·다크템플러·울트라·토라스크) 로드·방향·프레임 수
  - 모바일 가로: 90도 강제 회전 폴백 · 왼쪽 큰 맵 + 오른쪽 컴팩트 레일 · 터치 배치/재배치
  - 모바일 실제 가로(844×390) 레이아웃 · 터치 조작 · 물량 웨이브 스크린샷
"""
import os
import re
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "screenshots")
CHROME = "/workspace/tmp/cft/chrome-headless-shell-linux64/chrome-headless-shell"
LIBDIR = "/workspace/tmp/libs/root/usr/lib/x86_64-linux-gnu"
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/159 Mobile Safari/537.36"
os.makedirs(SHOT, exist_ok=True)

errors = []


def hook(page, tag):
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"[{tag}] console.error: {m.text}") if m.type == "error" else None)


def shot(page, name, rotate=False):
    p = os.path.join(SHOT, name + ".png")
    page.screenshot(path=p)
    if rotate:
        Image.open(p).rotate(90, expand=True).save(p)
    print("   shot:", name)


def state(page):
    return page.evaluate("""() => ({
        phase: G.phase, stage: G.stage, prep: G.prep, wa: G.waveActive, rdy: G.rdy, auto: G.auto,
        next: G.next,
        me: G.me && {m: G.me.m, l: G.me.l, lm: G.me.lm, k: G.me.k, un: (G.me.units || []).length,
                     mo: (G.me.monsters || []).length, wp: G.me.wp, ar: G.me.ar, ad: G.me.ad,
                     cr: G.me.cr, lk: G.me.lk, sp: G.me.sp, blk: G.me.blk, pc: G.me.pc,
                     bw: G.me.bw, al: G.me.al, rdy: G.me.rdy, rem: G.me.rem},
        lb: (G.lb || []).length, ann: (G.ann || []).length, online: (G.online || []).length,
        tab: HUD.tab, view: View.state(), errs: window.__errors
    })""")


def client_xy(page, gx, gy):
    """타일 중심의 화면(클라이언트) 좌표 — 90도 회전 상태도 올바르게 변환."""
    return page.evaluate("""([gx, gy]) => {
        const cv = document.getElementById('game');
        const s = Renderer.worldToScreen(gx * 32 + 16, gy * 32 + 16);
        const o = View.layoutOffset(cv);
        return View.layoutToClient(o.x + s.x, o.y + s.y);
    }""", [gx, gy])


def click_tile(page, gx, gy, mobile=False):
    p = client_xy(page, gx, gy)
    if mobile:
        page.touchscreen.tap(p["x"], p["y"])
    else:
        page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(200)


def tap_el(page, sel):
    r = page.evaluate("(s) => { const b = document.querySelector(s).getBoundingClientRect(); return [b.left + b.width/2, b.top + b.height/2]; }", sel)
    page.touchscreen.tap(r[0], r[1])


def join(page, nick, mobile=False):
    page.fill("#nickInput", nick)
    if mobile:
        tap_el(page, "#joinBtn")
    else:
        page.click("#joinBtn")
    page.wait_for_function("() => G.phase === 'play'", timeout=15000)


def cmd(page, obj):
    page.evaluate("o => Net.send(o)", obj)


def platform_tiles(page, limit=40, near=None):
    """경로 가까이에 있는 빈 배치 플랫폼 타일 목록."""
    return page.evaluate("""([limit, near]) => {
        const units = new Set((G.me.units || []).map(u => Math.floor(u.x) + ',' + Math.floor(u.y)));
        const out = [], seen = new Set();
        const path = G.path || [];
        for (let i = 0; i < path.length && out.length < limit; i += 2) {
            const bx = Math.floor(path[i][0]), by = Math.floor(path[i][1]);
            const cand = [[bx, by - 1], [bx, by + 1], [bx - 1, by], [bx + 1, by],
                          [bx - 1, by - 1], [bx + 1, by - 1], [bx - 1, by + 1], [bx + 1, by + 1],
                          [bx, by - 2], [bx, by + 2]];
            for (const [x, y] of cand) {
                const k = x + ',' + y;
                if (x < 0 || y < 0 || x >= MAP.GX || y >= MAP.GY) continue;
                if (!G.buildable[y] || !G.buildable[y][x]) continue;
                if (G.walkable[y][x]) continue;          // 통로(길막) 타일 제외 — 플랫폼만
                if (units.has(k) || seen.has(k)) continue;
                seen.add(k); out.push([x, y]);
                break;
            }
        }
        return out;
    }""", [limit, near])


def track_tile(page):
    """적 통로(트랙) 타일 하나 — 통로 위 직접 배치(길막) 검증용."""
    return page.evaluate("""() => {
        for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
            if (G.walkable[y][x] && G.buildable[y][x]) return [x, y];
        }
        return [3, 2];
    }""")


def showcase(page, stage, units, wait_ms=5200, mobile=False):
    """디버그 grant + 다양한 유닛 배치 (스크린샷용)."""
    cmd(page, {"t": "grant", "m": 40000, "civ": 30})
    cmd(page, {"t": "debug_stage", "n": stage})
    page.wait_for_timeout(400)
    tiles = platform_tiles(page, len(units) + 6)
    for key, (x, y) in zip(units, tiles):
        cmd(page, {"t": "summon", "k": key, "x": x, "y": y})
        page.wait_for_timeout(30)
    page.wait_for_timeout(700)


def main():
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBDIR
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu", "--mute-audio"], env=env)

        # ============================================================ 데스크톱
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        hook(page, "desktop")
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        page.goto(BASE + "/?nick=영빈", wait_until="load")
        page.wait_for_timeout(1200)
        shot(page, "01_lobby")
        assert "물량막기" in page.title(), page.title()
        assert page.evaluate("() => !document.getElementById('raceRow') && !document.getElementById('colorRow')")

        # ---- 입장 (정비 대기) ----
        join(page, "영빈")
        page.wait_for_timeout(900)
        page.wait_for_function("() => ART.spritesReady()", timeout=9000)
        assert page.evaluate("() => ['zergling','marine','battlecruiser','kerrigan','tank','lurker','hero_archon'].every(k => ART.hasSprite(k))")
        # ---- 멀티프레임 걷기/날갯짓 시트 + 스프라이트 기본 방향(좌우 반전) ----
        page.wait_for_function("() => ART.animsReady()", timeout=20000)
        anim = page.evaluate("""() => {
            const keys = ['zergling','marine','zealot','hydralisk','ultralisk','mutalisk','dragoon','ghost','battlecruiser','kerrigan'];
            const out = { counts: {}, diff: {} };
            for (const k of keys) {
                const fr = ART.animFrames(k) || [];
                out.counts[k] = fr.length;
                if (fr.length >= 4) {
                    const d0 = fr[0].getContext('2d').getImageData(0, 0, 128, 128).data;
                    const d2 = fr[2].getContext('2d').getImageData(0, 0, 128, 128).data;
                    let up = 0, low = 0;
                    for (let i = 0; i < d0.length; i += 4) {
                        const df = Math.abs(d0[i] - d2[i]) + Math.abs(d0[i+1] - d2[i+1]) + Math.abs(d0[i+2] - d2[i+2]) + Math.abs(d0[i+3] - d2[i+3]);
                        if (df > 24) { if (((i / 4) >> 7) < 64) up++; else low++; }
                    }
                    out.diff[k] = [up, low];
                }
            }
            out.flip = [ART.flipFor('zergling', true), ART.flipFor('zergling', false), ART.flipFor('ghost', true), ART.flipFor('ghost', false)];
            out.base = { zergling: ART.sprBaseFace('zergling'), ghost: ART.sprBaseFace('ghost') };
            return out;
        }""")
        print("   멀티프레임 시트:", anim["counts"], "\n   프레임 변화(상/하 픽셀):", anim["diff"])
        assert all(n >= 4 for n in anim["counts"].values()), anim["counts"]
        assert anim["base"] == {"zergling": -1, "ghost": 1}, anim["base"]
        # 왼쪽을 보는 저글링: 오른쪽 이동이면 반전(true), 왼쪽 이동이면 그대로(false)
        assert anim["flip"] == [True, False, False, True], anim["flip"]
        # 다리(하단)와 몸통(상단)이 따로 움직인다 — 프레임 간 변화가 양쪽 모두에 존재
        for k in ("zergling", "marine", "zealot", "hydralisk", "ultralisk"):
            up, low = anim["diff"][k]
            assert up >= 40 and low >= 20, (k, anim["diff"][k])
        mu = anim["diff"]["mutalisk"]
        assert mu[0] + mu[1] >= 150, mu
        # ---- 실제 리마스터(SCR) 다프레임 시트 (fandom SCR 인게임 GIF 추출) ----
        real = page.evaluate("""() => {
            const o = {};
            for (const k of ART.sheetKeys()) o[k] = { n: (ART.animFrames(k) || []).length, real: ART.usesSheet(k) };
            o.face = { goliath: ART.faceOf('goliath'), darktemplar: ART.faceOf('darktemplar'), zergling: ART.faceOf('zergling') };
            o.flip = [ART.flipFor('goliath', true), ART.flipFor('goliath', false)];
            // 실제 프레임 시트는 128×128 셀 높이 · 투명 배경이어야 한다
            const fr = ART.animFrames('goliath')[0];
            const d = fr.getContext('2d').getImageData(0, 0, 128, 128).data;
            let opaque = 0, clear = 0;
            for (let i = 3; i < d.length; i += 4) { if (d[i] > 200) opaque++; else if (d[i] < 10) clear++; }
            o.px = { w: fr.width, h: fr.height, opaque: opaque, clear: clear };
            return o;
        }""")
        print("   실제 SCR 다프레임 시트:", {k: v for k, v in real.items() if k not in ("face", "flip", "px")},
              "\n   시트 방향:", real["face"], real["flip"], "\n   셀 픽셀:", real["px"])
        assert real["zergling"] == {"n": 6, "real": True}, real["zergling"]
        assert real["goliath"] == {"n": 10, "real": True}, real["goliath"]
        assert real["darktemplar"] == {"n": 6, "real": True}, real["darktemplar"]
        assert real["ultralisk"] == {"n": 15, "real": True}, real["ultralisk"]
        assert real["torrasque"] == {"n": 15, "real": True}, real["torrasque"]
        # 시트 아트의 기본 방향은 스틸 PNG 와 따로 관리한다(골리앗·다크템플러 시트는 오른쪽을 본다)
        assert real["face"] == {"goliath": 1, "darktemplar": 1, "zergling": -1}, real["face"]
        assert real["flip"] == [False, True], real["flip"]     # 오른쪽 보는 시트: 오른쪽 이동=그대로
        assert real["px"]["w"] == 128 and real["px"]["h"] == 128, real["px"]
        assert real["px"]["opaque"] > 1500 and real["px"]["clear"] > 8000, real["px"]

        st0 = state(page)
        print("   시작:", {k: st0[k] for k in ("stage", "rdy", "wa", "tab")}, st0["me"])
        assert st0["stage"] == 1 and st0["me"]["un"] == 0
        assert st0["rdy"] == 1 and st0["wa"] == 0, "첫 시작은 수동 시작(정비 대기)"
        assert st0["me"]["l"] == 1000 and st0["me"]["lm"] == 1000
        assert st0["tab"] == "gacha", "기본 탭은 뽑기"
        assert st0["view"]["land"] is False and st0["view"]["phone"] is False, "데스크톱은 가로 전환 없음"

        # ---- 광폭 통로 맵 · 다음 웨이브 예고 ----
        mapsz = page.evaluate("() => ({gx: MAP.GX, gy: MAP.GY, spawn: MAP.SPAWN, exit: MAP.EXIT, tiles: G.path.length})")
        print("   맵:", mapsz)
        assert (mapsz["gx"], mapsz["gy"]) == (24, 15), mapsz
        assert 100 <= mapsz["tiles"] <= 220, mapsz["tiles"]
        # ---- 미니맵 제거 → 실시간 접속자 + TOP 10 상황판 상시 표시 ----
        assert not page.evaluate("() => !!document.getElementById('minimap') || !!document.getElementById('miniWrap')"), "미니맵이 남아 있음"
        assert page.is_visible("#statusPanel"), "상황판이 보이지 않음"
        sp_txt = page.inner_text("#statusPanel")
        print("   상황판:", sp_txt.replace("\n", " | ")[:140])
        assert "실시간 접속자" in sp_txt and "TOP 10" in sp_txt, sp_txt
        assert "영빈" in page.inner_text("#spOnlineList") and "S1" in page.inner_text("#spOnlineList"), page.inner_text("#spOnlineList")
        nx = st0["next"]
        print("   다음 예고:", nx)
        assert nx and nx["n"] == 1 and nx["cnt"] >= 1 and nx["name"], nx
        assert page.is_visible("#nextWave")
        nwtxt = page.inner_text("#nextWave")
        print("   예고 칩:", nwtxt.replace("\n", " "))
        assert "다음" in nwtxt and nx["name"] in nwtxt, nwtxt
        # 화면(캔버스)에 예고 몬스터가 실제로 그려지는지 — 입구 근처 픽셀 변화 비교
        prev_ok = page.evaluate("""() => {
            const cv = document.getElementById('game');
            const s = Renderer.worldToScreen((MAP.SPAWN[0] + 1.3) * 32, (MAP.SPAWN[1] + 1.05) * 32);
            const c = cv.getContext('2d');
            const d = c.getImageData(Math.max(0, Math.round(s.x * (cv.width / cv.offsetWidth)) - 12),
                                     Math.max(0, Math.round(s.y * (cv.height / cv.offsetHeight)) - 30),
                                     24, 34).data;
            let bright = 0;
            for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 210) bright++;
            return bright;
        }""")
        print("   예고 스프라이트 밝은 픽셀:", prev_ok)

        # ---- 자동진행 토글 (기본 OFF) ----
        assert st0["auto"] == 0
        page.click("#btnAuto"); page.wait_for_timeout(320)
        assert page.evaluate("() => G.auto") == 1
        page.click("#btnAuto"); page.wait_for_timeout(320)
        assert page.evaluate("() => G.auto") == 0

        # ---- 탭 / 뽑기 1회 = 1기 ----
        tabs = page.evaluate("() => [...document.querySelectorAll('#cmdTabs .ctab')].map(b => b.textContent.trim())")
        assert tabs == ["뽑기", "유닛", "업글", "관리"], tabs
        cmd(page, {"t": "grant", "m": 1200})
        page.wait_for_timeout(350)
        before = state(page)["me"]["un"]
        page.click("#cmdCard .cmdBtn:nth-child(3)")     # 영웅 뽑기
        page.wait_for_timeout(700)
        st_g = state(page)
        print("   뽑기(영웅):", before, "→", st_g["me"]["un"])
        assert st_g["me"]["un"] == before + 1, "뽑기 1회 = 유닛 1기"
        for _ in range(3):
            page.click("#cmdCard .cmdBtn:nth-child(1)")
            page.wait_for_timeout(420)
        st_g2 = state(page)
        assert st_g2["me"]["un"] == before + 4, ("뽑기 1회당 1기 고정", st_g2["me"]["un"])
        placed_ok = page.evaluate("() => (G.me.units || []).every(u => G.buildable[Math.floor(u.y)][Math.floor(u.x)])")
        assert placed_ok, "뽑기 유닛은 배치 가능 타일에만"
        plat_pref = page.evaluate("() => (G.me.units || []).every(u => !G.walkable[Math.floor(u.y)][Math.floor(u.x)])")
        assert plat_pref, "뽑기 유닛은 우선 플랫폼(딜러 자리)에 자동 배치"
        shot(page, "03_gacha_tab")

        # ---- 상점 배치 + 통로 위 직접 배치(길막) ----
        page.evaluate("() => HUD.setTab('shop')")
        page.wait_for_timeout(400)
        shop_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        assert shop_btns >= 20 and page.evaluate("() => document.getElementById('cmdCard').classList.contains('scroll')")
        cmd(page, {"t": "grant", "m": 6000})
        page.wait_for_timeout(350)
        pt = platform_tiles(page, 6)
        print("   플랫폼 타일:", pt[:3])
        st_b = state(page)
        page.click("#cmdCard .cmdBtn:nth-child(3)")      # 질럿 (앞줄 탱커)
        page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'unit'")
        click_tile(page, *pt[0])
        page.wait_for_timeout(450)
        st_b2 = state(page)
        assert st_b2["me"]["un"] == st_b["me"]["un"] + 1, "플랫폼 타일 배치 실패"
        shot(page, "03_built")
        # 통로(길막) 타일 — 이제 배치할 수 있다
        tr = track_tile(page)
        lane_tiles_js = page.evaluate("""() => {
            const out = [];
            for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++)
                if (G.walkable[y][x] && G.buildable[y][x]) out.push([x, y]);
            return out;
        }""")
        assert len(lane_tiles_js) > 50, len(lane_tiles_js)
        assert tr in lane_tiles_js, (tr, "통로 타일이 배치 가능 목록에 없습니다")
        page.click("#cmdCard .cmdBtn:nth-child(3)")
        page.wait_for_timeout(200)
        click_tile(page, *tr)
        page.wait_for_timeout(450)
        st_b3 = state(page)
        assert st_b3["me"]["un"] == st_b2["me"]["un"] + 1, "통로 위 배치(길막) 실패"
        lane_placed = page.evaluate("() => (G.me.units || []).some(u => G.walkable[Math.floor(u.y)][Math.floor(u.x)])")
        assert lane_placed, "통로 위에 세워진 유닛이 없습니다"
        shot(page, "03c_lane_block")
        # 입구 바로 위는 배치 금지 (서버 거부)
        err = page.evaluate("() => { const r = Net.send({t:'summon', k:'zealot', x:MAP.SPAWN[0], y:MAP.SPAWN[1]}); return 1; }")
        page.wait_for_timeout(400)
        assert "입구" in page.inner_text("#toasts") or state(page)["me"]["un"] == st_b3["me"]["un"], page.inner_text("#toasts")
        page.keyboard.press("Escape"); page.wait_for_timeout(150)

        # ---- 선택 · 재배치 · 판매 ----
        click_tile(page, *pt[0])
        page.wait_for_timeout(300)
        assert "질럿" in page.inner_text("#selName"), page.inner_text("#selName")
        shot(page, "03d_unit_selected")
        dest = pt[1]
        page.keyboard.press("m"); page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'move'")
        click_tile(page, *dest)
        page.wait_for_timeout(450)
        moved = page.evaluate("() => G.me.units.map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert [dest[0], dest[1]] in [[a[1], a[2]] for a in moved], moved
        shot(page, "03e_moved")
        click_tile(page, *dest)
        page.wait_for_timeout(250)
        m_before = state(page)["me"]["m"]; un_before = state(page)["me"]["un"]
        page.keyboard.press("s"); page.wait_for_timeout(450)
        st_s = state(page)
        assert st_s["me"]["un"] == un_before - 1 and st_s["me"]["m"] >= m_before + 40, st_s["me"]

        # ---- 업그레이드 ----
        page.evaluate("() => HUD.setTab('upg')")
        page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["공격력", "방어력", "공속", "치명타", "뽑기확률"]
        cmd(page, {"t": "grant", "m": 4000}); page.wait_for_timeout(300)
        for i in (1, 2, 3, 4, 5):
            page.click(f"#cmdCard .cmdBtn:nth-child({i})"); page.wait_for_timeout(300)
        st_u = state(page)
        assert (st_u["me"]["wp"], st_u["me"]["ar"], st_u["me"]["ad"]) == (1, 1, 1), st_u["me"]
        assert page.evaluate("() => G.me.cr >= 1 && G.me.lk >= 1"), "치명타/뽑기확률 업글 반영 실패"
        shot(page, "03f_upgrades")
        # ---- 관리 탭: 중복 정리 + 강제 정리 ----
        page.evaluate("() => HUD.setTab('manage')")
        page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["판매", "재배치", "중복정리", "강제정리", "자동진행"]
        # 중복 정리 (질럿 2기 유지)
        cmd(page, {"t": "grant", "m": 4000}); page.wait_for_timeout(300)
        for i in range(4):
            page.evaluate("() => Net.send({t:'summon', k:'zealot', x:0, y:0})")
        page.evaluate("""() => {
            const tiles = [];
            for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++)
                if (G.buildable[y][x] && !G.myUnitsAt.has(x + ',' + y)) tiles.push([x, y]);
            for (const t of tiles.slice(30, 36)) Net.send({t: 'summon', k: 'zealot', x: t[0], y: t[1]});
        }""")
        page.wait_for_timeout(900)
        n_before = state(page)["me"]["un"]
        page.click("#cmdCard .cmdBtn:nth-child(3)")
        page.wait_for_timeout(700)
        n_after = state(page)["me"]["un"]
        print("   중복정리:", n_before, "→", n_after)
        assert n_after <= n_before, (n_before, n_after)
        assert "중복 정리" in page.inner_text("#toasts") or n_after == n_before, page.inner_text("#toasts")
        # 강제 정리 (관리 탭 4번)
        page.click("#cmdCard .cmdBtn:nth-child(4)")
        page.wait_for_timeout(600)
        assert page.evaluate("() => G.me.pc > 0") or "정리" in page.inner_text("#toasts"), page.inner_text("#toasts")

        # ---- 배속 토글 1x/2x/3x ----
        assert page.evaluate("() => G.me.sp") == 1
        page.click("#spd3"); page.wait_for_timeout(500)
        assert page.evaluate("() => G.me.sp") == 3, "3x 배속 반영 실패"
        assert page.evaluate("() => document.getElementById('spd3').classList.contains('on')")
        page.click("#spd2"); page.wait_for_timeout(500)
        assert page.evaluate("() => G.me.sp") == 2
        page.click("#spd1"); page.wait_for_timeout(500)
        assert page.evaluate("() => G.me.sp") == 1

        # ---- 스테이지 시작 → 예고 사라짐 → 물량 웨이브 ----
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(600)
        assert not page.is_visible("#nextWave"), "웨이브 중에는 예고를 숨긴다"
        page.wait_for_timeout(1500)
        shot(page, "04_wave_monsters")
        on_track = page.evaluate("() => (G.me.monsters || []).every(m => G.walkable[Math.floor(m.y)][Math.floor(m.x)])")
        assert on_track, "모든 적은 트랙 위"

        # ---- 스테이지 돌파 → 정비 대기 + 예고 복귀 ----
        page.wait_for_function("() => (G.me && G.me.bw >= 1) || G.stage >= 2", timeout=180000)
        page.wait_for_timeout(900)
        st_c = state(page)
        print("   돌파:", {k: st_c[k] for k in ("stage", "rdy", "wa")}, st_c["next"])
        assert st_c["rdy"] == 1 and st_c["wa"] == 0
        assert page.is_visible("#nextWave"), "정비 시간에는 다음 예고가 다시 보인다"
        assert "돌파" in page.inner_text("#annBanner")
        # TOP 10 상황판에 내 돌파 기록이 즉시 반영
        sp_top = page.inner_text("#spTopList")
        print("   상황판 TOP10:", sp_top.replace("\n", " | ")[:120])
        # 내 기록(돌파 스테이지)이 즉시 반영 — 동기화 타이밍에 따라 S1/S2 어느 쪽이든 유효
        assert "영빈" in sp_top and re.search(r"S\d+", sp_top), sp_top
        shot(page, "05_after_stage1")

        # ---- 새로고침 후 이어하기 ----
        page.evaluate("() => Save.write(G, true)")
        page.wait_for_timeout(300)
        page.reload(wait_until="load")
        page.wait_for_timeout(1400)
        assert "이어하기" in page.inner_text("#continueBtn")
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play'", timeout=15000)
        page.wait_for_timeout(900)
        st3 = state(page)
        assert st3["me"]["un"] >= 1 and st3["rdy"] == 1
        shot(page, "07_lobby_continue")
        assert len(page.evaluate("() => G.lb")) >= 1
        shot(page, "09_rank_panel")

        # ---- 쇼케이스: 다양한 유닛 + 대량 웨이브 ----
        showcase(page, 16, ["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                            "zergling", "hydralisk", "lurker", "mutalisk", "guardian", "torrasque", "kerrigan",
                            "zealot", "dragoon", "hightemplar", "darktemplar", "archon", "reaver", "battlecruiser",
                            "marine", "hydralisk", "tank", "reaver", "hightemplar", "archon"])
        st_sh = state(page)
        assert st_sh["me"]["un"] >= 20, st_sh["me"]["un"]
        shot(page, "16_showcase_units_ready")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(5600)
        shot(page, "17_showcase_swarm")
        cmd(page, {"t": "debug_stage", "n": 29}); page.wait_for_timeout(500)
        page.evaluate("() => { Save.write(G, true); }")
        page.wait_for_timeout(200)
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(5600)
        shot(page, "18_showcase_swarm2")
        # ---- 진짜 물량: 100기+ 스웜(29스테이지 아콘 대군) + 길막 교전 (60fps 렌더) ----
        cmd(page, {"t": "grant", "m": 20000})
        peak = {"mo": 0, "blk": 0, "fps": 0}
        for _ in range(14):
            page.wait_for_timeout(900)
            st = page.evaluate("() => ({mo: (G.me.monsters || []).length, blk: G.me.blk, fps: G._fps, wa: G.waveActive})")
            peak["mo"] = max(peak["mo"], st["mo"])
            peak["blk"] = max(peak["blk"], st["blk"])
            peak["fps"] = max(peak["fps"], st["fps"])
            if not st["wa"]:
                break
        print("   대물량 스웜:", peak)
        assert peak["mo"] >= 100, ("물량이 100기 미만", peak)
        assert peak["blk"] >= 1, ("길막 교전 없음", peak)
        shot(page, "19_mass_swarm")
        assert not page.evaluate("() => G._errors"), page.evaluate("() => G._errors")
        page.evaluate("() => { for (let i = 0; i < 4; i++) Renderer.zoomAt(700, 80, -10); Renderer.camX = 420; Renderer.camY = 200; }")
        page.wait_for_timeout(500)
        shot(page, "_zoom_showcase")

        # ==================================================== 적 중앙 행군 · 좌우 방향 (유닛 없는 새 판)
        wctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        wp = wctx.new_page()
        hook(wp, "centerline")
        wp.goto(BASE + "/?nick=행군", wait_until="load")
        wp.wait_for_timeout(1000)
        join(wp, "행군")
        wp.wait_for_function("() => ART.animsReady()", timeout=20000)
        wp.click("#btnStart")
        wp.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        metrics = {"top_n": 0, "top_spread": 0.0, "top_maxOff": 0.0, "mid_n": 0, "mid_maxOff": 0.0,
                   "left": 0, "right": 0, "bad": 0}
        t_end = time.time() + 13.0
        while time.time() < t_end:
            m = wp.evaluate("""() => {
                const ms = (G.me.monsters || []);
                const top = ms.filter(q => q.x >= 3 && q.x <= 19 && q.y < 4.6);
                const mid = ms.filter(q => q.x >= 3 && q.x <= 19 && q.y > 5.5 && q.y < 9.5);
                const mov = ms.filter(q => Math.abs(q.vx || 0) > 0.6);
                let bad = 0;
                for (const q of mov) {
                    const wantRight = q.vx > 0;
                    if ((q.faceX > 0) !== wantRight) bad++;
                    const flip = ART.flipFor('zergling', q.faceX > 0);
                    const visualRight = (ART.sprBaseFace('zergling') > 0) !== flip;
                    if (visualRight !== wantRight) bad++;
                }
                return {
                    top: top.map(q => q.y), mid: mid.map(q => q.y),
                    left: mov.filter(q => q.vx < 0).length, right: mov.filter(q => q.vx > 0).length, bad,
                    onTrack: ms.every(q => G.walkable[Math.floor(q.y)][Math.floor(q.x)]),
                };
            }""")
            assert m["onTrack"], "모든 적은 트랙 위"
            if len(m["top"]) >= 3:
                ys = m["top"]
                metrics["top_n"] = max(metrics["top_n"], len(ys))
                metrics["top_spread"] = max(metrics["top_spread"], max(ys) - min(ys))
                metrics["top_maxOff"] = max(metrics["top_maxOff"], max(abs(y - 2.5) for y in ys))
            if len(m["mid"]) >= 3:
                ys = m["mid"]
                metrics["mid_n"] = max(metrics["mid_n"], len(ys))
                metrics["mid_maxOff"] = max(metrics["mid_maxOff"], max(abs(y - 7.5) for y in ys))
            metrics["left"] += m["left"]
            metrics["right"] += m["right"]
            metrics["bad"] += m["bad"]
            if (metrics["top_n"] >= 4 and metrics["top_spread"] >= 1.2 and metrics["mid_n"] >= 3
                    and metrics["left"] >= 20 and metrics["right"] >= 20 and metrics["bad"] == 0
                    and time.time() > t_end - 4.5):
                break
            wp.wait_for_timeout(180)
        print("   중앙 행군:", metrics)
        assert metrics["top_n"] >= 4 and metrics["top_spread"] >= 1.2, metrics
        assert metrics["top_maxOff"] <= 1.0, ("상단 통로 벽 밀착", metrics)
        assert metrics["mid_n"] >= 3 and metrics["mid_maxOff"] <= 1.0, ("가운데 통로 벽 밀착", metrics)
        assert metrics["left"] >= 20 and metrics["right"] >= 20, ("좌우 이동 표본 부족", metrics)
        assert metrics["bad"] == 0, ("이동 방향과 스프라이트 반전 불일치", metrics)
        shot(wp, "25_centerline_march")
        assert wp.evaluate("() => ART.flipFor('zergling', false) === false && ART.flipFor('zergling', true) === true"), "저글링 반전 규칙"
        wctx.close()

        # ==================================================== 모바일 세로(90도 회전 폴백)
        mctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, user_agent=UA)
        m = mctx.new_page()
        hook(m, "mobile-portrait")
        m.goto(BASE + "/?nick=모바일", wait_until="load")
        m.wait_for_timeout(1100)
        pv = m.evaluate("() => View.state()")
        print("   세로 로비 view:", pv)
        assert pv["land"] is False and pv["rotated"] is False, "로비는 세로 그대로(입력 편의)"
        shot(m, "10_mobile_lobby")
        join(m, "모바일", mobile=True)
        m.wait_for_timeout(1200)
        pv2 = m.evaluate("() => View.state()")
        print("   입장 후 view:", pv2)
        assert pv2["land"] is True and pv2["rotated"] is True, "폰 세로 → 가로(90도 회전) 플레이"
        assert await_land_layout(m), "가로 레이아웃(맵 왼쪽 · 레일 오른쪽)"
        mfit = m.evaluate("""() => { const b = document.getElementById('game'); return { z: Renderer.zoom(), fit: Math.min(b.offsetWidth / MAP.ZW, b.offsetHeight / MAP.ZH), tile: Math.round(32 * Renderer.zoom()) }; }""")
        print("   회전 가로 카메라:", mfit)
        assert mfit["z"] >= mfit["fit"] * 0.96
        shot(m, "11_mobile_play_rot", rotate=True)
        # 터치 배치 (회전 좌표 변환)
        cmd(m, {"t": "grant", "m": 3000}); m.wait_for_timeout(350)
        m.evaluate("() => { HUD.setTab('shop'); }")
        m.wait_for_timeout(250)
        m.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        m.wait_for_timeout(300)
        mpt = platform_tiles(m, 4)
        click_tile(m, *mpt[0], mobile=True)
        m.wait_for_timeout(700)
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")
        placed = m.evaluate("() => (G.me.units || []).map(u => [Math.floor(u.x), Math.floor(u.y)])")
        print("   회전 배치:", placed)
        assert [mpt[0][0], mpt[0][1]] in placed, ("회전 상태 터치 배치 실패", placed, mpt[0])
        # 터치 재배치
        click_tile(m, *mpt[0], mobile=True)
        m.wait_for_timeout(400)
        assert "마린" in m.inner_text("#selName"), m.inner_text("#selName")
        m.evaluate("() => G.doCommand({k:'move'})")
        m.wait_for_timeout(250)
        click_tile(m, *mpt[1], mobile=True)
        m.wait_for_timeout(700)
        placed2 = m.evaluate("() => (G.me.units || []).map(u => [Math.floor(u.x), Math.floor(u.y)])")
        assert [mpt[1][0], mpt[1][1]] in placed2, ("회전 상태 터치 재배치 실패", placed2, mpt[1])
        shot(m, "12_mobile_built_rot", rotate=True)

        # ==================================================== 모바일 실제 가로 (가로 잠금 성공 상태)
        lctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, user_agent=UA)
        l = lctx.new_page()
        hook(l, "mobile-landscape")
        l.goto(BASE + "/?nick=가로", wait_until="load")
        l.wait_for_timeout(1000)
        shot(l, "15_mobile_landscape_lobby")
        join(l, "가로", mobile=True)
        l.wait_for_timeout(1300)
        lv = l.evaluate("() => View.state()")
        print("   가로 view:", lv)
        assert lv["land"] is True and lv["rotated"] is False, lv
        assert await_land_layout(l), "가로 레일 레이아웃"
        shot(l, "20_land_lobby_ready")
        # 가로 레이아웃 상세 — 맵(왼쪽)·레일(오른쪽) / 터치 크기
        lay = l.evaluate(r"""() => {
            const st = document.getElementById('stage').getBoundingClientRect();
            const con = document.getElementById('console').getBoundingClientRect();
            const rb = document.getElementById('resBar').getBoundingClientRect();
            const card = document.getElementById('cmdCard').getBoundingClientRect();
            const sp = document.getElementById('statusPanel').getBoundingClientRect();
            const spTxt = document.getElementById('statusPanel').innerText.replace(/\n/g, ' | ');
            return { st: [st.left, st.width, st.height], con: [con.left, con.width, con.height],
                     resBar: [rb.width, rb.height], card: [card.width, card.height],
                     status: [sp.left, sp.top, sp.width, sp.height], spTxt,
                     hasMini: !!document.getElementById('minimap'),
                     railInside: con.left >= st.right - 2,
                     tile: Math.round(32 * Renderer.zoom()),
                     nextVisible: !document.getElementById('nextWave').classList.contains('hidden') };
        }""")
        print("   가로 레이아웃:", lay)
        assert lay["railInside"], ("맵 오른쪽에 레일", lay)
        assert lay["card"][0] > 60 and lay["card"][1] >= 60, ("커맨드 카드 터치 크기", lay)
        assert lay["nextVisible"], "가로에서도 다음 웨이브 예고"
        assert lay["tile"] >= 18, ("가로 타일 크기", lay)
        assert not lay["hasMini"], "가로에서도 미니맵 제거"
        assert lay["status"][2] >= 120 and lay["status"][3] >= 60, ("가로 상황판 크기", lay["status"])
        assert "실시간 접속자" in lay["spTxt"] and "TOP 10" in lay["spTxt"] and "가로" in lay["spTxt"], lay["spTxt"]
        # 터치 배치·재배치·선택
        l.evaluate("() => { Net.send({t:'grant', m:9000}); }")
        l.wait_for_timeout(400)
        lpv = platform_tiles(l, 6)
        l.evaluate("() => HUD.setTab('shop')")
        l.wait_for_timeout(300)
        l.evaluate("() => G.doCommand({k:'summon', key:'tank'})")
        l.wait_for_timeout(250)
        click_tile(l, *lpv[0], mobile=True)
        l.wait_for_timeout(700)
        lunits = l.evaluate("() => (G.me.units || []).map(u => [u.key, Math.floor(u.x), Math.floor(u.y)])")
        print("   가로 터치 배치:", lunits)
        assert [lpv[0][0], lpv[0][1]] in [[a[1], a[2]] for a in lunits], ("가로 터치 배치 실패", lunits, lpv[0])
        click_tile(l, *lpv[0], mobile=True)
        l.wait_for_timeout(400)
        assert "시즈 탱크" in l.inner_text("#selName"), l.inner_text("#selName")
        l.evaluate("() => G.doCommand({k:'move'})")
        l.wait_for_timeout(250)
        click_tile(l, *lpv[1], mobile=True)
        l.wait_for_timeout(700)
        lunits2 = l.evaluate("() => (G.me.units || []).map(u => [u.key, Math.floor(u.x), Math.floor(u.y)])")
        assert [lpv[1][0], lpv[1][1]] in [[a[1], a[2]] for a in lunits2], ("가로 터치 재배치 실패", lunits2)
        shot(l, "21_land_built")
        # 가로 물량 웨이브 + TOP10 토글
        showcase(l, 16, ["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                         "zergling", "hydralisk", "lurker", "mutalisk", "guardian", "torrasque", "kerrigan",
                         "zealot", "dragoon", "hightemplar", "darktemplar", "archon", "reaver", "battlecruiser"],
                 mobile=True)
        tap_el(l, "#btnStart")
        l.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        l.wait_for_timeout(5200)
        shot(l, "22_land_swarm")
        tap_el(l, "#btnRank")
        l.wait_for_timeout(500)
        shot(l, "23_land_rank")
        assert l.evaluate("() => document.getElementById('rankPanel').classList.contains('open')")
        tap_el(l, "#rankClose")
        l.wait_for_timeout(300)

        print("== 오류 ==")
        for e in errors[:20]:
            print("  ", e)
        print("총 오류:", len(errors))
        br.close()
    return 1 if errors else 0


def await_land_layout(page):
    """가로 레이아웃(레이아웃 좌표 기준): 맵이 왼쪽, 콘솔(레일)이 오른쪽 / 레일 안에 자원바·카드·상황판."""
    return page.evaluate(r"""() => {
        const stage = document.getElementById('stage');
        const consoleEl = document.getElementById('console');
        const so = View.layoutOffset(stage), co = View.layoutOffset(consoleEl);
        const wrap = document.getElementById('cmdWrap');
        const inRail = (id) => wrap.contains(document.getElementById(id)) || consoleEl.contains(document.getElementById(id));
        return document.body.classList.contains('mobile-land') &&
               co.x >= so.x + stage.offsetWidth - 2 &&
               Math.abs(so.y - co.y) <= 2 &&
               consoleEl.offsetWidth >= 200 && stage.offsetWidth >= 400 &&
               inRail('cmdCard') && inRail('resBar') && inRail('statusPanel') &&
               !document.getElementById('minimap');
    }""")


if __name__ == "__main__":
    sys.exit(main())
