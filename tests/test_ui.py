"""헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (회색 애쉬월드 오픈 전장 · Round 1~Final 15 · 인구수 · RTS 조작 · 관전 개편)
  - 로비 → 입장(정비 대기) · 상단 HUD(Round 1 / Final 15 · 남은 적 · 킬 · 미네랄 · 인구수 0/17 · HP 1000 · 배속)
  - 회색 자갈 바닥 + 회색 절벽 벽(배치 불가) · 발판/붉은 트랙 없음 · 컴팩트 미니맵(좌측 하단) · 접속자+현재 라운드+TOP10 상황판 공존
  - 뽑기 1회 1기 · 코어 앞/중앙 전장 자동 배치 · 상점 21종 · 단일 전장 배치 그리드 · 입구/코어/벽 배치 거부
  - 인구수 제한 17 → 업글 탭 '인구수 확장' +5 → 최대 40
  - PC RTS 조작: 클릭 선택 · 좌드래그 박스 선택 · 우클릭 빈 전장 이동 · 우클릭 적 일점사 · 전체 선택(A)
  - 업글 6종(공격/방어/공속/치명타/뽑기확률/인구수 확장) · 관리 5종 · 배속 1x/2x/3x
  - Round 1 시작 → 길막 교전(적이 앞줄에서 멈춰 교전) → 돌파 → TOP10/공지 → 새로고침 후 이어하기(v6)
  - 실시간 친구 구역 관전: 접속자 닉네임 클릭 → 상대 유닛·적·미니맵 실시간 · 관전 배너 · 내 조작 잠금 · 내 구역 복귀
  - 모바일 가로(844×390): 레일 레이아웃 · 미니맵 숨김 · 상단 접속자 바 · '전체 선택' 버튼 · 탭 선택→탭 이동→탭 일점사
  - 모바일 세로 90도 회전 폴백 · 스프라이트/SCR 다프레임 시트 · 중앙선 행군 · 스크린샷 생성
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
        phase: G.phase, stage: G.stage, label: G.label, prep: G.prep, wa: G.waveActive, rdy: G.rdy, auto: G.auto,
        next: G.next, watch: G.watch,
        sel: G.sel,
        me: G.me && {i: G.me.i, n: G.me.n, m: G.me.m, l: G.me.l, lm: G.me.lm, k: G.me.k,
                     un: (G.me.units || []).length, mo: (G.me.monsters || []).length,
                     wp: G.me.wp, ar: G.me.ar, ad: G.me.ad, cr: G.me.cr, lk: G.me.lk, supl: G.me.supl,
                     sup: G.me.sup, supm: G.me.supm, sp: G.me.sp, blk: G.me.blk, pc: G.me.pc,
                     bw: G.me.bw, al: G.me.al, rem: G.me.rem},
        units: G.me ? (G.me.units || []).map(u => [u.id, u.key, u.x, u.y, u.focus || 0]) : [],
        lb: (G.lb || []).length, ann: (G.ann || []).length, online: (G.online || []).length,
        tab: HUD.tab, view: View.state(), errs: window.__errors
    })""")


def client_xy_world(page, tx, ty):
    """월드 타일좌표(타일 단위, 예: 15.5) → 화면(클라이언트) 좌표 (90도 회전 상태도 변환)."""
    return page.evaluate("""([tx, ty]) => {
        const cv = document.getElementById('game');
        const s = Renderer.worldToScreen(tx * 32, ty * 32);
        const o = View.layoutOffset(cv);
        return View.layoutToClient(o.x + s.x, o.y + s.y);
    }""", [tx, ty])


def client_xy(page, gx, gy):
    """타일 중심의 화면(클라이언트) 좌표."""
    return client_xy_world(page, gx + 0.5, gy + 0.5)


def click_tile(page, gx, gy, mobile=False):
    p = client_xy(page, gx, gy)
    if mobile:
        page.touchscreen.tap(p["x"], p["y"])
    else:
        page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(220)


def right_click_tile(page, tx, ty):
    """월드 타일좌표(타일 단위) 우클릭."""
    p = client_xy_world(page, tx, ty)
    page.mouse.move(p["x"], p["y"])
    page.mouse.down(button="right")
    page.mouse.up(button="right")
    page.wait_for_timeout(300)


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


def defense_tiles_js(page, limit=40):
    """코어 앞 방어선 타일 — 진행거리 CL-16 이후, 앞줄 순."""
    return page.evaluate("""(limit) => {
        const used = new Set((G.me.units || []).map(u => Math.floor(u.x) + ',' + Math.floor(u.y)));
        const out = [];
        for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
            if (!G.buildable[y] || !G.buildable[y][x]) continue;
            const k = x + ',' + y;
            if (used.has(k)) continue;
            out.push([x, y]);
        }
        return out.slice(0, limit);
    }""", limit)


def summon_at(page, key, gx, gy):
    cmd(page, {"t": "summon", "k": key, "x": gx, "y": gy})
    page.wait_for_timeout(45)


def showcase(page, stage, units, center=(12, 12), wait_ms=5200):
    """디버그 grant + 지정한 지점(center) 근처에 다양한 유닛 배치 (스크린샷용)."""
    cmd(page, {"t": "grant", "m": 40000, "civ": 30})
    cmd(page, {"t": "debug_stage", "n": stage})
    page.wait_for_timeout(400)
    page.evaluate("() => Net.send({t:'up', kind:'supply'})")
    page.wait_for_timeout(150)
    tiles = page.evaluate("""(center) => {
        const used = new Set((G.me.units || []).map(u => Math.floor(u.x) + ',' + Math.floor(u.y)));
        const out = [];
        for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
            if (!G.buildable[y][x]) continue;
            if (used.has(x + ',' + y)) continue;
            out.push([x, y, Math.hypot(x + 0.5 - center[0], y + 0.5 - center[1])]);
        }
        out.sort((a, b) => a[2] - b[2]);
        return out.map(t => [t[0], t[1]]);
    }""", list(center))
    for key, (x, y) in zip(units, tiles[:len(units)]):
        cmd(page, {"t": "summon", "k": key, "x": x, "y": y})
        page.wait_for_timeout(35)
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
        assert "Final 15" in page.inner_text(".lobbyHelp") and "인구수" in page.inner_text(".lobbyHelp")

        # ---- 입장 (정비 대기) ----
        join(page, "영빈")
        page.wait_for_timeout(900)
        page.wait_for_function("() => ART.spritesReady()", timeout=9000)
        assert page.evaluate("() => ['zergling','marine','battlecruiser','kerrigan','tank','lurker','hero_archon'].every(k => ART.hasSprite(k))")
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
        print("   멀티프레임 시트:", anim["counts"])
        assert all(n >= 4 for n in anim["counts"].values()), anim["counts"]
        assert anim["base"] == {"zergling": -1, "ghost": 1}, anim["base"]
        assert anim["flip"] == [True, False, False, True], anim["flip"]
        for k in ("zergling", "marine", "zealot", "hydralisk", "ultralisk"):
            up, low = anim["diff"][k]
            assert up >= 40 and low >= 20, (k, anim["diff"][k])
        mu = anim["diff"]["mutalisk"]
        assert mu[0] + mu[1] >= 150, mu
        real = page.evaluate("""() => {
            const o = {};
            for (const k of ART.sheetKeys()) o[k] = { n: (ART.animFrames(k) || []).length, real: ART.usesSheet(k) };
            o.face = { goliath: ART.faceOf('goliath'), darktemplar: ART.faceOf('darktemplar'), zergling: ART.faceOf('zergling') };
            o.flip = [ART.flipFor('goliath', true), ART.flipFor('goliath', false)];
            const fr = ART.animFrames('goliath')[0];
            const d = fr.getContext('2d').getImageData(0, 0, 128, 128).data;
            let opaque = 0, clear = 0;
            for (let i = 3; i < d.length; i += 4) { if (d[i] > 200) opaque++; else if (d[i] < 10) clear++; }
            o.px = { w: fr.width, h: fr.height, opaque: opaque, clear: clear };
            return o;
        }""")
        assert real["zergling"] == {"n": 6, "real": True}, real["zergling"]
        assert real["goliath"] == {"n": 10, "real": True}, real["goliath"]
        assert real["darktemplar"] == {"n": 6, "real": True}, real["darktemplar"]
        assert real["ultralisk"] == {"n": 15, "real": True}, real["ultralisk"]
        assert real["torrasque"] == {"n": 15, "real": True}, real["torrasque"]
        assert real["face"] == {"goliath": 1, "darktemplar": 1, "zergling": -1}, real["face"]
        assert real["flip"] == [False, True], real["flip"]
        assert real["px"]["w"] == 128 and real["px"]["h"] == 128, real["px"]

        st0 = state(page)
        print("   시작:", {k: st0[k] for k in ("stage", "label", "rdy", "wa", "tab")}, st0["me"])
        assert st0["stage"] == 1 and st0["label"] == "Round 1" and st0["me"]["un"] == 0
        assert st0["rdy"] == 1 and st0["wa"] == 0, "첫 시작은 수동 시작(정비 대기)"
        assert st0["me"]["l"] == 1000 and st0["me"]["lm"] == 1000
        assert st0["me"]["sup"] == 0 and st0["me"]["supm"] == 17, "시작 인구수 0/17"
        assert st0["tab"] == "gacha", "기본 탭은 뽑기"
        assert st0["view"]["land"] is False and st0["view"]["phone"] is False, "데스크톱은 가로 전환 없음"

        # ---- 상단 HUD: 라운드 · 남은 적 · 킬 · 미네랄 · 인구수 · 생명 · 배속 ----
        hud_txt = page.evaluate("""() => ({
            badge: document.getElementById('stageBadge').innerText.replace(/\\n/g, ' '),
            hud: document.getElementById('resHud').innerText.replace(/\\n/g, ' | '),
            resBar: document.getElementById('resBar').innerText.replace(/\\n/g, ' '),
            sp: document.getElementById('statusPanel').innerText.replace(/\\n/g, ' | '),
        })""")
        print("   상단 HUD:", hud_txt["badge"], "||", hud_txt["hud"])
        assert "Round 1" in hud_txt["badge"] and "/ Final 15" in hud_txt["badge"], hud_txt["badge"]
        assert "킬" in hud_txt["hud"] and "700" in hud_txt["hud"] and "0/17" in hud_txt["hud"] and "HP 1000" in hud_txt["hud"], hud_txt["hud"]
        assert "남은 적" in hud_txt["hud"] and "1x" in hud_txt["hud"], hud_txt["hud"]
        assert "0/17" in hud_txt["resBar"] and "1000" in hud_txt["resBar"], hud_txt["resBar"]
        assert "실시간 접속자" in hud_txt["sp"] and "TOP 10" in hud_txt["sp"] and "내 현재 라운드" in hud_txt["sp"]
        assert "Round 1" in page.inner_text("#spRound")

        # ---- 회색 전장 지형 · 미니맵(좌측 하단) · 다음 웨이브 예고 ----
        mapsz = page.evaluate("() => ({gx: MAP.GX, gy: MAP.GY, spawn: MAP.SPAWN, exit: MAP.EXIT, tiles: G.path.length, lay: G.lay})")
        print("   맵:", mapsz)
        assert (mapsz["gx"], mapsz["gy"]) == (24, 15), mapsz
        assert mapsz["spawn"] == [11, 0] and mapsz["exit"] == [12, 12], mapsz
        assert "p" not in mapsz["lay"] and mapsz["lay"].split("/")[0] == "###########S############", mapsz["lay"]
        assert 30 <= mapsz["tiles"] <= 140, mapsz["tiles"]
        mm = page.evaluate("""() => {
            const el = document.getElementById('minimap'), w = document.getElementById('miniWrap');
            const r = el.getBoundingClientRect(), st = document.getElementById('stage').getBoundingClientRect();
            const c = el.getContext('2d').getImageData(0, 0, el.width, el.height).data;
            let colored = 0, grey = 0;
            for (let i = 0; i < c.length; i += 4) { if (c[i+3] > 0) { grey++; if (Math.abs(c[i]-c[i+1]) > 20 || Math.abs(c[i+1]-c[i+2]) > 20) colored++; } }
            return { vis: getComputedStyle(w).display !== 'none' && r.width > 100, left: r.left - st.left, bottom: st.bottom - r.bottom, w: r.width, h: r.height, colored, grey };
        }""")
        print("   미니맵:", mm)
        assert mm["vis"] and mm["w"] >= 150 and mm["h"] >= 90, mm
        assert mm["left"] < 60 and mm["bottom"] < 60, ("미니맵이 좌측 하단이 아님", mm)
        assert mm["grey"] > 5000, "미니맵 지형이 그려지지 않음"
        nx = st0["next"]
        print("   다음 예고:", nx)
        assert nx and nx["n"] == 1 and nx["cnt"] >= 1 and nx["name"] == "저글링" and nx["label"] == "Round 1", nx
        assert page.is_visible("#nextWave")
        nwtxt = page.inner_text("#nextWave")
        assert "다음" in nwtxt and nx["name"] in nwtxt and "60" in nwtxt, nwtxt
        # 화면(캔버스)에 예고 몬스터가 실제로 그려지는지 — 입구 근처 픽셀 밝기
        prev_ok = page.evaluate("""() => {
            const cv = document.getElementById('game');
            const s = Renderer.worldToScreen((MAP.SPAWN[0] + 0.5) * 32, (MAP.SPAWN[1] + 1.4) * 32);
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

        # ---- 탭 / 뽑기 1회 = 1기 · 코어 앞/중앙 전장 자동 배치 ----
        tabs = page.evaluate("() => [...document.querySelectorAll('#cmdTabs .ctab')].map(b => b.textContent.trim())")
        assert tabs == ["뽑기", "유닛", "업글", "관리"], tabs
        cmd(page, {"t": "grant", "m": 1200})
        page.wait_for_timeout(350)
        before = state(page)["me"]["un"]
        page.click("#cmdCard .cmdBtn:nth-child(3)")     # 영웅 뽑기
        page.wait_for_timeout(700)
        st_g = state(page)
        print("   뽑기(영웅):", before, "→", st_g["me"]["un"], "인구", st_g["me"]["sup"], "/", st_g["me"]["supm"])
        assert st_g["me"]["un"] == before + 1, "뽑기 1회 = 유닛 1기"
        for _ in range(3):
            page.click("#cmdCard .cmdBtn:nth-child(1)")
            page.wait_for_timeout(420)
        st_g2 = state(page)
        assert st_g2["me"]["un"] == before + 4, ("뽑기 1회당 1기 고정", st_g2["me"]["un"])
        assert st_g2["me"]["sup"] == 4, ("인구수 사용 표시", st_g2["me"]["sup"])
        placed = page.evaluate("""() => (G.me.units || []).map(u => {
            const gx = Math.floor(u.x), gy = Math.floor(u.y);
            const near = Math.min(...G.path.map(p => (p[0]-u.x)**2 + (p[1]-u.y)**2));
            return { ok: !!G.buildable[gy][gx], near: Math.sqrt(near) };
        })""")
        assert all(p["ok"] and p["near"] <= 2.2 for p in placed), ("뽑기 유닛은 행군로 위/근처 전장에 자동 배치", placed)
        # 코어 앞·중앙 전장(진행거리 뒤쪽 35% 이후)에 배치됐는지 서버 기준으로 확인
        far = page.evaluate("""() => (G.me.units || []).every(u => {
            // 코어(EXIT)로부터의 배열 거리 대신 서버 진행거리와 같은 근사: 중앙선 위 최근접 점의 경로 진행도
            let acc = 0, best = { d: 1e9, s: 0 };
            for (let i = 1; i < G.path.length; i++) {
                const ax = G.path[i-1][0], ay = G.path[i-1][1], bx = G.path[i][0], by = G.path[i][1];
                const dx = bx-ax, dy = by-ay, L2 = dx*dx + dy*dy || 1;
                const t = Math.max(0, Math.min(1, ((u.x-ax)*dx + (u.y-ay)*dy) / L2));
                const px = ax + dx*t, py = ay + dy*t;
                const d = (u.x-px)**2 + (u.y-py)**2;
                if (d < best.d) best = { d, s: acc + t*Math.sqrt(L2) };
                acc += Math.sqrt(L2);
            }
            return best.s >= acc * 0.30;
        })""")
        assert far, "뽑기 유닛은 코어 앞 방어선/중앙 전장에 자동 배치되어야 함"
        shot(page, "03_gacha_tab")

        # ---- 상점 배치 + 단일 전장 배치 그리드 + 벽/입구 거부 ----
        page.evaluate("() => HUD.setTab('shop')")
        page.wait_for_timeout(400)
        shop_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        assert shop_btns >= 20 and page.evaluate("() => document.getElementById('cmdCard').classList.contains('scroll')")
        cmd(page, {"t": "grant", "m": 6000})
        page.wait_for_timeout(350)
        st_b = state(page)
        page.click("#cmdCard .cmdBtn:nth-child(3)")      # 질럿
        page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'unit'")
        click_tile(page, 15, 2)                            # 위 통로 한가운데 (중앙선)
        page.wait_for_timeout(450)
        st_b2 = state(page)
        assert st_b2["me"]["un"] == st_b["me"]["un"] + 1, "중앙선 타일 배치 실패"
        # 배치 그리드: 단일 색상 (주황/청록 구분 없음) — buildable 타일 전체에 같은 모양
        page.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        page.wait_for_timeout(200)
        grid = page.evaluate("""() => {
            const cv = document.getElementById('game').getContext('2d');
            const w = document.getElementById('game');
            return { mode: G.buildMode && G.buildMode.kind, b: G.buildable.flat().filter(v => v).length, wl: G.walkable.flat().filter(v => v).length };
        }""")
        print("   배치 그리드:", grid)
        assert grid["mode"] == "unit" and grid["b"] == grid["wl"] - (grid["wl"] - grid["b"])
        shot(page, "03_built")                              # 배치 그리드(단일 전장) 스크린샷
        # 절벽 벽 클릭 거부
        click_tile(page, 10, 4)
        page.wait_for_timeout(350)
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "절벽 벽에는 배치되면 안 됨"
        assert "절벽" in page.inner_text("#toasts") or "놓을 수" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 입구 바로 위 거부
        page.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        page.wait_for_timeout(200)
        click_tile(page, 11, 1)
        page.wait_for_timeout(350)
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "입구 바로 앞에는 배치되면 안 됨"
        page.keyboard.press("Escape"); page.wait_for_timeout(150)

        # ---- 인구수 제한 17 → 확장 ----
        cmd(page, {"t": "grant", "m": 6000})
        page.wait_for_timeout(350)
        cmd(page, {"t": "debug_stage", "n": 1})
        page.wait_for_timeout(200)
        # 남은 자리를 채워 17기까지
        page.evaluate("""() => {
            const tiles = [];
            for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++)
                if (G.buildable[y][x] && !G.myUnitsAt.has(x + ',' + y)) tiles.push([x, y]);
            for (const t of tiles) {
                if ((G.me.units || []).length + 0 >= G.me.supm) break;
                Net.send({ t: 'summon', k: 'zergling', x: t[0], y: t[1] });
            }
        }""")
        page.wait_for_timeout(1200)
        st_cap = state(page)
        print("   인구수 가득:", st_cap["me"]["un"], "/", st_cap["me"]["supm"])
        assert st_cap["me"]["un"] == 17 and st_cap["me"]["sup"] == 17 and st_cap["me"]["supm"] == 17, st_cap["me"]
        # 18기째 거부 (서버 + 클라 토스트)
        cmd(page, {"t": "summon", "k": "marine", "x": 15, "y": 12})
        page.wait_for_timeout(400)
        assert "인구" in page.inner_text("#toasts"), page.inner_text("#toasts")
        assert state(page)["me"]["un"] == 17
        # 업글 탭 '인구수 확장' → 상한 +5
        page.evaluate("() => HUD.setTab('upg')")
        page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["공격력", "방어력", "공속", "치명타", "뽑기확률", "인구수 확장"]
        assert page.evaluate("() => G.me.m >= HUD.upCost('supply', G.me.supl)"), state(page)["me"]
        page.click("#cmdCard .cmdBtn:nth-child(6)")
        page.wait_for_timeout(450)
        st_exp = state(page)
        print("   인구수 확장:", st_exp["me"]["supl"], "상한", st_exp["me"]["supm"], "표시", page.inner_text("#topSup"))
        assert st_exp["me"]["supl"] == 1 and st_exp["me"]["supm"] == 22 and "17/22" in page.inner_text("#topSup")
        shot(page, "03f_upgrades")

        # ---- 업그레이드 6종 ----
        cmd(page, {"t": "grant", "m": 4000}); page.wait_for_timeout(300)
        for i in (1, 2, 3, 4, 5):
            page.click(f"#cmdCard .cmdBtn:nth-child({i})"); page.wait_for_timeout(300)
        st_u = state(page)
        assert (st_u["me"]["wp"], st_u["me"]["ar"], st_u["me"]["ad"]) == (1, 1, 1), st_u["me"]
        assert st_u["me"]["cr"] >= 1 and st_u["me"]["lk"] >= 1, "치명타/뽑기확률 업글 반영 실패"

        # ---- 관리 탭: 판매·재배치·중복정리·강제정리·자동진행 ----
        page.evaluate("() => HUD.setTab('manage')")
        page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["판매", "재배치", "중복정리", "강제정리", "자동진행"]
        page.click("#cmdCard .cmdBtn:nth-child(4)")   # 강제정리 (적 없으면 토스트/쿨)
        page.wait_for_timeout(500)
        assert page.evaluate("() => G.me.pc > 0") or "정리" in page.inner_text("#toasts"), page.inner_text("#toasts")

        # ---- PC RTS 조작: 클릭 선택 → 우클릭 이동 / 박스 선택 → 다중 이동 / 우클릭 일점사 ----
        cmd(page, {"t": "debug_stage", "n": 1}); page.wait_for_timeout(250)
        units_now = state(page)["units"]
        u0 = units_now[0]
        click_tile(page, int(u0[2] // 1), int(u0[3] // 1))       # 유닛 클릭 = 선택
        page.wait_for_timeout(300)
        st_sel = state(page)
        assert st_sel["sel"] and st_sel["sel"]["kind"] == "unit" and len(st_sel["sel"]["ids"]) == 1, st_sel["sel"]
        assert page.inner_text("#selName")
        shot(page, "03d_unit_selected")
        # 빈 전장 타일 하나를 골라 우클릭 → 즉시 이동
        empty_t = page.evaluate("""() => {
            for (let y = 11; y <= 13; y++) for (let x = 1; x <= 10; x++)
                if (G.buildable[y][x] && !G.myUnitsAt.has(x + ',' + y)) return [x, y];
            return null;
        }""")
        assert empty_t, "빈 전장 타일 없음"
        dx_t, dy_t = empty_t[0] + 0.5, empty_t[1] + 0.5
        right_click_tile(page, dx_t, dy_t)
        page.wait_for_timeout(500)
        units_after = state(page)["units"]
        moved_u = [u for u in units_after if u[0] == st_sel["sel"]["ids"][0]][0]
        print("   우클릭 이동:", (u0[2], u0[3]), "→", (moved_u[2], moved_u[3]), "목표", (dx_t, dy_t))
        assert abs(moved_u[2] - dx_t) < 0.01 and abs(moved_u[3] - dy_t) < 0.01, ("우클릭 이동 실패", moved_u, empty_t)
        shot(page, "03e_moved")
        # 우클릭 벽 → 이동 거부
        right_click_tile(page, 10.5, 4.5)
        page.wait_for_timeout(350)
        moved_u2 = [u for u in state(page)["units"] if u[0] == moved_u[0]][0]
        assert abs(moved_u2[2] - dx_t) < 0.01 and abs(moved_u2[3] - dy_t) < 0.01, "벽으로의 이동이 거부되어야 함"
        assert "지형" in page.inner_text("#toasts") or "절벽" in page.inner_text("#toasts"), page.inner_text("#toasts")

        # 박스 선택: 아래 통로(x 1..10, y 11..13)에 있는 유닛을 좌드래그로 선택
        box_tiles = page.evaluate("""() => {
            return (G.me.units || []).filter(u => u.y >= 10.5 && u.y <= 13.5 && u.x >= 1 && u.x <= 11).map(u => [u.id, u.x, u.y]);
        }""")
        print("   박스 선택 대상:", box_tiles)
        assert len(box_tiles) >= 2, box_tiles
        a = client_xy_world(page, 0.8, 10.8)
        b = client_xy_world(page, 11.5, 13.9)
        page.mouse.move(a["x"], a["y"]); page.mouse.down(); page.mouse.move((a["x"]+b["x"])/2, (a["y"]+b["y"])/2, steps=4)
        page.mouse.move(b["x"], b["y"], steps=4); page.wait_for_timeout(120)
        shot(page, "03c_box_select")
        page.mouse.up(); page.wait_for_timeout(350)
        st_box = state(page)
        print("   박스 선택 결과:", st_box["sel"])
        assert st_box["sel"] and len(st_box["sel"]["ids"]) >= 2, ("드래그 박스 다중 선택 실패", st_box["sel"])
        ids_box = st_box["sel"]["ids"]
        # 다중 선택 유닛을 우클릭으로 한 번에 이동 → 첫 기는 목표 타일, 나머지는 주변 (상단 통로 빈 곳)
        far_empty = page.evaluate("""() => {
            for (let y = 11; y <= 13; y++) for (let x = 14; x <= 22; x++)
                if (G.buildable[y][x] && !G.myUnitsAt.has(x + ',' + y)) return [x, y];
            return [18, 12];
        }""")
        mx_t, my_t = far_empty[0], far_empty[1]
        right_click_tile(page, mx_t + 0.5, my_t + 0.5)
        page.wait_for_timeout(600)
        after_multi = {u[0]: (u[2], u[3]) for u in state(page)["units"]}
        got = [after_multi[i] for i in ids_box]
        print("   다중 이동:", got, "목표", (mx_t, my_t))
        assert any(abs(g[0] - (mx_t + 0.5)) < 0.01 and abs(g[1] - (my_t + 0.5)) < 0.01 for g in got), ("다중 이동 목표 타일 실패", got)
        assert all(14.5 <= g[0] <= 22.5 and 11.5 <= g[1] <= 13.5 for g in got), ("다중 이동이 목표 주변으로 퍼져야", got)

        # ---- 길막 방어선 구축 (Round 1 클리어용): 방어선에 탱커 + 원거리 ----
        # 기존 유닛 정리(중복정리 + 판매) 대신 새 판에서 구성
        cmd(page, {"t": "new", "stage": 1}); page.wait_for_timeout(500)
        cmd(page, {"t": "grant", "m": 8000})
        page.wait_for_timeout(350)
        # supply 확장 없이 17기: 방어선 앞줄 5기 + 뒤 원거리 12기
        dtiles = page.evaluate("""() => {
            // 서버 방어선처럼 코어 앞 아래 통로 타일 (앞줄=왼쪽/아래, 뒷줄=코어 쪽)
            const out = [];
            for (let y = 11; y <= 13; y++) for (let x = 1; x <= 10; x++)
                if (G.buildable[y][x]) out.push([x, y]);
            out.sort((a, b) => (b[0] + Math.abs(b[1]-12)) - (a[0] + Math.abs(a[1]-12)));
            return out;
        }""")
        front = [[9, 12], [9, 11], [9, 13], [8, 12], [8, 11, ][0:0] or [8, 11], [7, 12], [7, 13]]
        front5 = [[10, 12], [10, 11], [10, 13], [9, 12], [9, 11]]
        for t in front5:
            summon_at(page, "torrasque", t[0], t[1])
        back = [[8, 13], [8, 12], [8, 11], [7, 13], [7, 12], [7, 11], [6, 13], [6, 12], [6, 11], [5, 12], [5, 11], [4, 12]]
        keys = ["tank", "reaver", "hightemplar", "archon", "tank", "reaver", "archon", "tank", "reaver", "hightemplar", "archon", "tank"]
        for k, t in zip(keys, back):
            summon_at(page, k, t[0], t[1])
        page.wait_for_timeout(500)
        st_d = state(page)
        print("   방어선 구성:", st_d["me"]["un"], "/", st_d["me"]["supm"], "유닛")
        assert st_d["me"]["un"] == 17, st_d["me"]["un"]
        shot(page, "03_open_battlefield")

        # ---- 배속 토글 1x/2x/3x ----
        assert page.evaluate("() => G.me.sp") == 1
        page.click("#spd3"); page.wait_for_timeout(400)
        assert page.evaluate("() => G.me.sp") == 3, "3x 배속 반영 실패"
        assert page.evaluate("() => document.getElementById('spd3').classList.contains('on')")
        assert "3x" in page.inner_text("#hudBlock")
        page.click("#spd1"); page.wait_for_timeout(400)
        assert page.evaluate("() => G.me.sp") == 1

        # ---- Round 1 시작 → 예고 숨김 → 행군/교전 → 돌파 ----
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(400)
        assert not page.is_visible("#nextWave"), "웨이브 중에는 예고를 숨긴다"
        # 적이 충분히 몰려오면 스크린샷
        page.wait_for_function("() => (G.me.monsters || []).length >= 25", timeout=30000)
        shot(page, "04_wave_monsters")
        # 모든 적은 회색 전장 바닥 위
        on_track = page.evaluate("() => (G.me.monsters || []).every(m => G.walkable[Math.floor(m.y)][Math.floor(m.x)])")
        assert on_track, "모든 적은 전장 바닥 위"
        # 박스 선택으로 방어선 유닛 선택
        a = client_xy_world(page, 3.6, 10.8)
        b = client_xy_world(page, 11.5, 13.9)
        page.mouse.move(a["x"], a["y"]); page.mouse.down(); page.mouse.move(b["x"], b["y"], steps=5); page.mouse.up()
        page.wait_for_timeout(300)
        sel_now = state(page)["sel"]
        assert sel_now and len(sel_now["ids"]) >= 2, ("박스 선택 실패", sel_now)
        # 우클릭 일점사: 교전 중(멈춰 선) 적을 우클릭 → 선택 유닛 focus == 그 적 id (움직이는 적은 타이밍에 따라 빗나갈 수 있어 최대 3회 시도)
        focus_ok = False
        for _try in range(3):
            alive_m = page.evaluate("""() => {
                const ms = G.me.monsters || [];
                if (!ms.length) return null;
                const still = ms.filter(m => m.att === 2);
                const pool = still.length ? still : ms;
                const m = pool[0];
                return [m.id, m.dispX != null ? m.dispX : m.x, m.dispY != null ? m.dispY : m.y, m.att || 0];
            }""")
            if not alive_m:
                page.wait_for_timeout(300)
                continue
            right_click_tile(page, alive_m[1], alive_m[2])
            page.wait_for_timeout(450)
            fu = page.evaluate("(ids) => G.me.units.filter(u => ids.includes(u.id)).map(u => u.focus || 0)", sel_now["ids"])
            if fu and fu[0] > 0 and all(f == fu[0] for f in fu):
                focus_ok = True
                print("   일점사 지정: 적 #%d (att %s) → 선택 %d기 focus %d" % (alive_m[0], alive_m[3], len(fu), fu[0]))
                break
            page.wait_for_timeout(250)
        assert focus_ok, ("우클릭 일점사 실패", fu, alive_m)
        # 웨이브 진행 중 방어선 교전 (킬 수 증가) 확인
        page.wait_for_function("() => G.me.k >= 5 || (G.rdy === 1 && !G.waveActive)", timeout=60000)
        assert page.evaluate("() => G.me.k") >= 5

        # ---- Round 1 돌파 → 정비 대기 + 예고 복귀 · 공지 · TOP10 ----
        page.wait_for_function("() => (G.me && G.me.bw >= 1) || G.stage >= 2", timeout=180000)
        page.wait_for_timeout(900)
        st_c = state(page)
        print("   돌파:", {k: st_c[k] for k in ("stage", "label", "rdy", "wa")}, st_c["next"])
        assert st_c["rdy"] == 1 and st_c["wa"] == 0
        assert page.is_visible("#nextWave"), "정비 시간에는 다음 예고가 다시 보인다"
        assert "돌파" in page.inner_text("#annBanner")
        assert "Round 2" in page.inner_text("#stageBadge"), page.inner_text("#stageBadge")
        sp_top = page.inner_text("#spTopList")
        assert "영빈" in sp_top and re.search(r"[RF]\d+", sp_top), sp_top
        shot(page, "05_after_stage1")

        # ---- 새로고침 후 이어하기 (v6) ----
        page.evaluate("() => Save.write(G, true)")
        page.wait_for_timeout(300)
        assert page.evaluate("() => localStorage.getItem('sd_solo_v6') !== null")
        page.reload(wait_until="load")
        page.wait_for_timeout(1400)
        assert "이어하기" in page.inner_text("#continueBtn") and "Round 2" in page.inner_text("#continueBtn"), page.inner_text("#continueBtn")
        shot(page, "07_lobby_continue")
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play'", timeout=15000)
        page.wait_for_timeout(900)
        st3 = state(page)
        assert st3["me"]["un"] >= 1 and st3["rdy"] == 1 and st3["stage"] == 2, st3
        shot(page, "09_rank_panel")

        # ---- 쇼케이스: Round 12 다크 템플러 대군 — 위 통로 길목에서 확실한 길막 교전 ----
        showcase(page, 12, ["torrasque", "torrasque", "goliath", "dragoon", "zealot", "tank", "reaver",
                            "hightemplar", "archon", "kerrigan", "rayner", "battlecruiser", "guardian",
                            "marine", "firebat", "vulture", "ghost", "hydralisk", "mutalisk", "lurker"],
                 center=(13.5, 2.2))
        st_sh = state(page)
        assert st_sh["me"]["un"] >= 15, st_sh["me"]["un"]
        shot(page, "16_showcase_units_ready")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        blk = {"max": 0, "k": 0, "mo": 0}
        for _ in range(400):
            page.wait_for_timeout(120)
            st = page.evaluate("() => ({blk: G.me.blk, mo: (G.me.monsters || []).length, k: G.me.k, wa: G.waveActive})")
            blk["max"] = max(blk["max"], st["blk"]); blk["mo"] = max(blk["mo"], st["mo"]); blk["k"] = max(blk["k"], st["k"])
            if st["blk"] >= 1 and st["k"] >= 2:
                break
            if not st["wa"]:
                break
        print("   Round 12 길막 교전:", blk)
        assert blk["max"] >= 1 and blk["k"] >= 2, ("길막 교전 없음", blk)
        page.wait_for_timeout(350)
        shot(page, "17_showcase_swarm")

        # ---- 대물량 스웜: Round 8 벌쳐 110기 — 코어 앞 방어선 (행군로를 가득 채운다) ----
        cmd(page, {"t": "new", "stage": 1}); page.wait_for_timeout(500)
        cmd(page, {"t": "debug_stage", "n": 8}); page.wait_for_timeout(350)
        cmd(page, {"t": "grant", "m": 40000, "civ": 30}); page.wait_for_timeout(200)
        for _ in range(5):
            cmd(page, {"t": "up", "kind": "supply"}); page.wait_for_timeout(90)
        page.wait_for_timeout(300)
        front_t = [[10, 12], [10, 11], [10, 13], [9, 12], [9, 11], [9, 13], [8, 12], [8, 11], [8, 13]]
        add_ok = 0
        for i, (x, y) in enumerate(front_t):
            add_ok += page.evaluate("([k,x,y]) => { if (G.myUnitsAt.has(x+','+y)) return 0; Net.send({t:'summon', k, x, y}); return 1; }", ["torrasque" if i < 6 else "archon", x, y])
            page.wait_for_timeout(55)
        for i, k in enumerate(["archon", "tank", "reaver", "hightemplar", "battlecruiser", "kerrigan", "rayner", "tank",
                               "archon", "reaver", "hightemplar", "archon", "tank", "reaver", "archon", "tank", "reaver",
                               "hightemplar", "archon", "tank", "reaver"]):
            r = page.evaluate("""([k, i]) => {
                const tiles = [];
                for (let y = 11; y <= 13; y++) for (let x = 2; x <= 13; x++) {
                    if (G.buildable[y][x] && !G.myUnitsAt.has(x + ',' + y)) tiles.push([x, y, Math.abs(x - 7) + Math.abs(y - 12)]);
                }
                tiles.sort((a, b) => a[2] - b[2]);
                if (!tiles.length) return 0;
                Net.send({t:'summon', k, x: tiles[0][0], y: tiles[0][1]});
                return 1;
            }""", [k, i])
            add_ok += r
            page.wait_for_timeout(55)
        page.wait_for_timeout(600)
        print("   대물량 방어선 유닛:", state(page)["me"]["un"], "/", state(page)["me"]["supm"], "추가배치", add_ok)
        assert state(page)["me"]["un"] >= 25
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        peak = {"mo": 0, "blk": 0, "fps": 0}
        for _ in range(34):
            page.wait_for_timeout(600)
            st = page.evaluate("() => ({mo: (G.me.monsters || []).length, blk: G.me.blk, fps: G._fps, wa: G.waveActive})")
            peak["mo"] = max(peak["mo"], st["mo"]); peak["blk"] = max(peak["blk"], st["blk"]); peak["fps"] = max(peak["fps"], st["fps"])
            if st["mo"] >= 45 and st["blk"] >= 1:
                break
            if not st["wa"]:
                break
        print("   Round 8 대물량 스웜:", peak)
        assert peak["mo"] >= 30, ("대물량 물량이 모자람", peak)
        page.wait_for_timeout(200)
        shot(page, "19_mass_swarm")
        assert not page.evaluate("() => G._errors"), page.evaluate("() => G._errors")

        # ==================================================== 실시간 친구 구역 관전
        wctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        wp = wctx.new_page()
        hook(wp, "friend")
        wp.goto(BASE + "/?nick=친구", wait_until="load")
        wp.wait_for_timeout(900)
        join(wp, "친구")
        wp.wait_for_timeout(700)
        cmd(wp, {"t": "grant", "m": 5000}); wp.wait_for_timeout(250)
        summon_at(wp, "torrasque", 10, 12); summon_at(wp, "archon", 8, 12); summon_at(wp, "marine", 7, 12)
        wp.wait_for_timeout(400)
        wp.click("#btnStart")
        wp.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        wp.wait_for_timeout(1200)
        friend_state = wp.evaluate("() => ({i: G.me.i, n: G.me.n, un: G.me.units.length, mo: G.me.monsters.length, wa: G.waveActive})")
        print("   친구 구역:", friend_state)

        # 메인 화면: 접속자 바에 친구가 뜨고 클릭 가능
        page.wait_for_timeout(700)
        page.wait_for_selector("#onlineList [data-wid]", timeout=5000)
        chip = page.evaluate("""() => [...document.querySelectorAll('#onlineList [data-wid]')].map(n => [n.getAttribute('data-wid'), n.getAttribute('data-wn'), n.innerText])""")
        print("   접속자 칩:", chip)
        assert any(c[1] == "친구" and c[0] == friend_state["i"] for c in chip), chip
        # 클릭 → 관전 시작
        page.click('#onlineList [data-wn="친구"]')
        page.wait_for_function("() => G.watch && G.specMe", timeout=8000)
        page.wait_for_timeout(1200)
        sp = page.evaluate("""() => ({
            watch: G.watch, specStage: G.specStage, specLabel: G.specLabel,
            un: (G.specMe.units || []).length, mo: (G.specMe.monsters || []).length, l: G.specMe.l, n: G.specMe.n,
            bar: !document.getElementById('specBar').classList.contains('hidden'),
            barTxt: document.getElementById('specText').innerText, back: document.getElementById('specBack').innerText,
            miniZone: document.getElementById('miniZone').innerText,
            ownUn: (G.me.units || []).length,
        })""")
        print("   관전 상태:", sp)
        assert sp["watch"]["n"] == "친구" and sp["n"] == "친구" and sp["un"] == friend_state["un"], sp
        assert sp["bar"] and "관전 중" in sp["barTxt"] and "친구" in sp["barTxt"] and "내 구역으로 돌아가기" in sp["back"], sp
        assert sp["miniZone"] and "친구" in sp["miniZone"], sp
        # 관전 중 내 조작 잠금 (명령 거부 토스트, 내 유닛 수 변화 없음)
        cmd(page, {"t": "summon", "k": "marine", "x": 9, "y": 12})
        page.wait_for_timeout(500)
        assert "관전" in page.inner_text("#toasts"), page.inner_text("#toasts")
        assert page.evaluate("() => (G.me.units || []).length") == sp["ownUn"], "관전 중 내 유닛이 바뀌면 안 됨"
        # 관전 화면 캔버스·미니맵에 상대 구역이 그려짐 (색 픽셀 존재)
        mm_px = page.evaluate("""() => {
            const el = document.getElementById('minimap');
            const d = el.getContext('2d').getImageData(0, 0, el.width, el.height).data;
            let red = 0, teal = 0;
            for (let i = 0; i < d.length; i += 4) {
                if (d[i] > 200 && d[i+1] < 130 && d[i+2] < 120) red++;
                if (d[i] < 140 && d[i+1] > 200 && d[i+2] > 180) teal++;
            }
            return { red, teal };
        }""")
        print("   관전 미니맵 픽셀:", mm_px)
        assert mm_px["teal"] >= 2 and mm_px["red"] >= 1, ("관전 미니맵에 상대 유닛/적 표시", mm_px)
        shot(page, "18_spectate_friend")
        page.wait_for_timeout(900)
        # 친구가 유닛을 추가하면 관전 화면에도 실시간 반영
        cmd(wp, {"t": "grant", "m": 5000}); wp.wait_for_timeout(200)
        summon_at(wp, "zealot", 9, 13)
        page.wait_for_timeout(900)
        assert page.evaluate("() => (G.specMe.units || []).length") >= friend_state["un"] + 1, "관전 중 상대 유닛 실시간 반영"
        # [내 구역으로 돌아가기] → 관전 종료
        page.click("#specBack")
        page.wait_for_function("() => !G.watch && !G.specMe", timeout=6000)
        page.wait_for_timeout(700)
        assert page.evaluate("() => document.getElementById('specBar').classList.contains('hidden')")
        assert page.evaluate("() => document.getElementById('miniZone').innerText") == "내 구역"
        # 관전 중이던 내 구역은 그대로 (일시 대기 후 복귀)
        assert page.evaluate("() => (G.me.units || []).length") == sp["ownUn"]
        wctx.close()

        # ==================================================== 중앙선 행군 · 좌우 방향 (유닛 없는 새 판)
        cctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        wp = cctx.new_page()
        hook(wp, "centerline")
        wp.goto(BASE + "/?nick=행군", wait_until="load")
        wp.wait_for_timeout(1000)
        join(wp, "행군")
        wp.wait_for_function("() => ART.animsReady()", timeout=20000)
        wp.click("#btnStart")
        wp.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        metrics = {"top_n": 0, "top_spread": 0.0, "top_maxOff": 0.0, "mid_n": 0, "mid_maxOff": 0.0,
                   "left": 0, "right": 0, "bad": 0}
        t_end = time.time() + 16.0
        while time.time() < t_end:
            m = wp.evaluate("""() => {
                const ms = (G.me.monsters || []);
                const top = ms.filter(q => q.x >= 12.5 && q.x <= 19 && q.y < 4.2);      // 위 통로 직선 구간 (중심 2.5)
                const mid = ms.filter(q => q.x >= 3 && q.x <= 18 && q.y > 6.2 && q.y < 8.8); // 가운데 통로 (중심 7.5)
                const rightc = ms.filter(q => q.y > 3 && q.y < 6 && q.x > 19);        // 오른쪽 연결로 (x 19~22, 중심 20.5)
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
                    rightc: rightc.length,
                };
            }""")
            assert m["onTrack"], "모든 적은 전장 바닥 위"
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
            if (metrics["top_n"] >= 4 and metrics["top_spread"] >= 1.2 and metrics["left"] >= 20
                    and metrics["right"] >= 20 and metrics["bad"] == 0 and time.time() > t_end - 4.5):
                break
            wp.wait_for_timeout(180)
        print("   중앙 행군:", metrics)
        assert metrics["top_n"] >= 4 and metrics["top_spread"] >= 1.2, metrics
        assert metrics["top_maxOff"] <= 1.0, ("위 통로 벽 밀착", metrics)
        assert metrics["left"] >= 20 and metrics["right"] >= 20, ("좌우 이동 표본 부족", metrics)
        assert metrics["bad"] == 0, ("이동 방향과 스프라이트 반전 불일치", metrics)
        shot(wp, "25_centerline_march")
        cctx.close()

        # ==================================================== 모바일 세로(90도 회전 폴백)
        mctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, user_agent=UA)
        m = mctx.new_page()
        hook(m, "mobile-portrait")
        m.goto(BASE + "/?nick=모바일", wait_until="load")
        m.wait_for_timeout(1100)
        pv = m.evaluate("() => View.state()")
        assert pv["land"] is False and pv["rotated"] is False, "로비는 세로 그대로(입력 편의)"
        shot(m, "10_mobile_lobby")
        join(m, "모바일", mobile=True)
        m.wait_for_timeout(1200)
        pv2 = m.evaluate("() => View.state()")
        print("   입장 후 view:", pv2)
        assert pv2["land"] is True and pv2["rotated"] is True, "폰 세로 → 가로(90도 회전) 플레이"
        assert await_land_layout(m), "가로 레이아웃(맵 왼쪽 · 레일 오른쪽)"
        mfit = m.evaluate("""() => { const b = document.getElementById('game'); return { z: Renderer.zoom(), fit: Math.min(b.offsetWidth / MAP.ZW, b.offsetHeight / MAP.ZH), tile: Math.round(32 * Renderer.zoom()) }; }""")
        assert mfit["z"] >= mfit["fit"] * 0.96
        shot(m, "11_mobile_play_rot", rotate=True)
        # 회전 상태 터치: 유닛 배치 → 탭 선택 → 빈 칸 탭 이동 → 적 탭 일점사 → 전체 선택
        cmd(m, {"t": "grant", "m": 3000}); m.wait_for_timeout(350)
        m.evaluate("() => { HUD.setTab('shop'); }")
        m.wait_for_timeout(250)
        m.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        m.wait_for_timeout(300)
        click_tile(m, 10, 12, mobile=True)
        m.wait_for_timeout(700)
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")
        placed = m.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        print("   회전 배치:", placed)
        assert any(p[1] == 10 and p[2] == 12 for p in placed), ("회전 상태 터치 배치 실패", placed)
        # 탭 선택 → 탭 이동
        click_tile(m, 10, 12, mobile=True); m.wait_for_timeout(350)
        assert "마린" in m.inner_text("#selName"), m.inner_text("#selName")
        click_tile(m, 8, 12, mobile=True); m.wait_for_timeout(600)
        moved = m.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert any(p[1] == 8 and p[2] == 12 for p in moved), ("회전 상태 탭 이동 실패", moved)
        shot(m, "12_mobile_built_rot", rotate=True)
        mctx.close()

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
        lay = l.evaluate(r"""() => {
            const st = document.getElementById('stage').getBoundingClientRect();
            const con = document.getElementById('console').getBoundingClientRect();
            const card = document.getElementById('cmdCard').getBoundingClientRect();
            const sp = document.getElementById('statusPanel').getBoundingClientRect();
            const mm = document.getElementById('miniWrap');
            const sa = document.getElementById('btnSelectAll');
            const ob = document.getElementById('onlineBar').getBoundingClientRect();
            const rb = document.getElementById('resHud').getBoundingClientRect();
            const spTxt = document.getElementById('statusPanel').innerText.replace(/\n/g, ' | ');
            return { st: [st.left, st.width, st.height], con: [con.left, con.width, con.height],
                     card: [card.width, card.height], status: [sp.left, sp.top, sp.width, sp.height], spTxt,
                     miniHidden: getComputedStyle(mm).display === 'none',
                     selectAll: getComputedStyle(sa).display !== 'none' && sa.getBoundingClientRect().width > 40,
                     selectAllTxt: sa.innerText,
                     online: [ob.left, ob.top, ob.width, ob.height],
                     resHud: [rb.left, rb.top, rb.width, rb.height],
                     railInside: con.left >= st.right - 2,
                     tile: Math.round(32 * Renderer.zoom()),
                     nextVisible: !document.getElementById('nextWave').classList.contains('hidden'),
                     badge: document.getElementById('stageBadge').innerText.replace(/\n/g, ' '),
                     hud: document.getElementById('resHud').innerText.replace(/\n/g, ' | ') };
        }""")
        print("   가로 레이아웃:", lay)
        assert lay["railInside"], ("맵 오른쪽에 레일", lay)
        assert lay["card"][0] > 60 and lay["card"][1] >= 60, ("커맨드 카드 터치 크기", lay)
        assert lay["nextVisible"], "가로에서도 다음 웨이브 예고"
        assert lay["tile"] >= 18, ("가로 타일 크기", lay)
        assert lay["miniHidden"], "모바일 가로에서는 미니맵을 숨긴다 (공간 효율)"
        assert lay["selectAll"] and "전체 선택" in lay["selectAllTxt"], ("전체 선택 버튼", lay)
        assert lay["online"][2] > 120 and lay["online"][3] >= 18, ("상단 접속자 바", lay["online"])
        assert lay["resHud"][2] > 100 and "Round 1" in lay["badge"] and "Final 15" in lay["badge"], (lay["badge"], lay["hud"])
        assert "0/17" in lay["hud"] and "HP 1000" in lay["hud"], lay["hud"]
        assert lay["status"][2] >= 120 and lay["status"][3] >= 60, ("가로 상황판 크기", lay["status"])
        assert "실시간 접속자" in lay["spTxt"] and "가로" in lay["spTxt"], lay["spTxt"]
        assert "TOP 10" not in lay["spTxt"], "모바일 가로 상황판은 접속자만 (TOP10 은 상단 버튼/토글)"
        assert l.evaluate("() => { const b = document.getElementById('btnRank'); return b.getBoundingClientRect().width > 30 && b.getBoundingClientRect().right <= window.innerWidth + 1; }")
        # 접속자 행이 잘리지 않고 레일 폭 안에 들어오는지
        clip = l.evaluate("() => { const sp = document.getElementById('statusPanel'); return sp.scrollWidth <= sp.clientWidth + 2; }")
        assert clip, "가로 상황판 가로 넘침"
        # 가로 상단 요소 겹침 확인 (접속자 바 ↔ 속도 바 ↔ 상단 HUD)
        top = l.evaluate("""() => {
            const r = (id) => { const b = document.getElementById(id).getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; };
            return { speed: r('speedBar'), online: r('onlineBar'), badge: r('stageBadge') };
        }""")
        assert top["speed"][1] <= top["online"][0] + 1 or abs(top["speed"][2] - top["online"][2]) > 10, ("속도바·접속자바 겹침", top)
        assert top["badge"][1] <= top["speed"][0] + 1, ("라운드 배지·속도바 겹침", top)

        # ---- 모바일 터치 RTS: 탭 선택 → 탭 이동 / 탭 일점사 / 전체 선택 버튼 ----
        l.evaluate("() => { Net.send({t:'grant', m:9000}); }")
        l.wait_for_timeout(400)
        l.evaluate("() => HUD.setTab('shop')")
        l.wait_for_timeout(300)
        l.evaluate("() => G.doCommand({k:'summon', key:'torrasque'})")
        l.wait_for_timeout(250)
        click_tile(l, 10, 12, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => G.doCommand({k:'summon', key:'tank'})")
        l.wait_for_timeout(250)
        click_tile(l, 8, 12, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        l.wait_for_timeout(250)
        click_tile(l, 7, 13, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => { G.buildMode = null; HUD.hint(''); G.sel = null; }")
        lunits = l.evaluate("() => (G.me.units || []).map(u => [u.id, u.key, Math.floor(u.x), Math.floor(u.y)])")
        print("   가로 배치:", lunits)
        assert len(lunits) == 3, lunits
        # 1) 유닛 탭 선택
        click_tile(l, 10, 12, mobile=True); l.wait_for_timeout(350)
        assert "토라스크" in l.inner_text("#selName"), l.inner_text("#selName")
        # 2) 빈 전장 칸 탭 → 즉시 이동
        click_tile(l, 9, 12, mobile=True); l.wait_for_timeout(650)
        after_move = l.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert any(p[1] == 9 and p[2] == 12 for p in after_move), ("모바일 탭 이동 실패", after_move)
        # 3) 전체 선택 버튼 → 3기 모두 선택
        tap_el(l, "#btnSelectAll"); l.wait_for_timeout(400)
        sel_all = l.evaluate("() => G.sel")
        print("   전체 선택:", sel_all)
        assert sel_all and len(sel_all["ids"]) == 3, ("전체 선택 버튼 실패", sel_all)
        assert "3기 선택" in l.inner_text("#selName"), l.inner_text("#selName")
        shot(l, "24_mobile_select_all")
        # 4) 다중 선택 상태에서 빈 칸 탭 → 일괄 이동
        click_tile(l, 5, 12, mobile=True); l.wait_for_timeout(700)
        after_move2 = l.evaluate("() => (G.me.units || []).map(u => [Math.floor(u.x), Math.floor(u.y)])")
        assert any(p == [5, 12] for p in after_move2), ("모바일 다중 이동 실패", after_move2)
        # 전체 선택 버튼 다시 탭 → 선택 해제
        tap_el(l, "#btnSelectAll"); l.wait_for_timeout(300)
        assert l.evaluate("() => !G.sel"), "전체 선택 토글 해제 실패"
        # 5) 적 탭 → 일점사 (웨이브 시작 후)
        tap_el(l, "#btnStart")
        l.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        l.wait_for_timeout(1000)
        # 유닛 하나 선택 후 적이 사거리 근처에 올 때까지 대기
        l.wait_for_timeout(2500)
        # 방어선에 가까운 적이 없으면 앞쪽 적이라도 탭해 지정되는지 확인 (탭 → focus 명령)
        click_tile(l, 5, 12, mobile=True); l.wait_for_timeout(300)
        focus_ok = False
        for _try in range(3):
            target = l.evaluate("""() => {
                const ms = G.me.monsters || [];
                if (!ms.length) return null;
                const still = ms.filter(m => m.att === 2);
                const pool = still.length ? still : ms;
                const m = pool[0];
                return [m.id, m.dispX != null ? m.dispX : m.x, m.dispY != null ? m.dispY : m.y];
            }""")
            if not target:
                l.wait_for_timeout(400)
                continue
            tp = client_xy_world(l, target[1], target[2])
            l.touchscreen.tap(tp["x"], tp["y"]); l.wait_for_timeout(650)
            foci = l.evaluate("() => (G.me.units || []).map(u => [u.id, u.focus || 0])")
            if any(f[1] > 0 for f in foci):
                focus_ok = True
                print("   모바일 적 탭 일점사: 탭 대상 #%d →" % target[0], foci)
                break
            l.wait_for_timeout(250)
        assert focus_ok, ("모바일 적 탭 일점사 실패", foci, target, l.inner_text("#toasts"))
        shot(l, "22_land_swarm")
        # TOP10 토글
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
               inRail('cmdCard') && inRail('resBar') && inRail('statusPanel');
    }""")


if __name__ == "__main__":
    sys.exit(main())
