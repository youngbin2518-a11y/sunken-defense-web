"""헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (사각 소용돌이 4섹터 오픈 전장 · Round 1~Final 15 · 인구수 · 섹터별 배치 한도 · RTS 조작 · 관전)
  - 로비 → 입장(정비 대기) · 상단 HUD(Round 1 / Final 15 · 남은 적 · 킬 · 미네랄 · 인구수 0/17 · HP 1000 · 배속)
  - 사각 소용돌이 5칸 통로와 5×5 코너 정사각형 섹터(25칸)에만 배치: 1섹터 오른쪽 위 → 2섹터 왼쪽 아래 → 3섹터 왼쪽 안쪽 → 4섹터 코어 앞
  - 회색 자갈 바닥 + 회색 절벽 벽 · 4개 코너 어두운 올리브그린 정사각형 패드(1~4 · SECTOR 1~4, 5×5) · 큰 미니맵(PC 우측 하단) · 접속자+라운드+TOP10 상황판
  - [1섹터][2섹터][3섹터][4섹터] 선택 바(커맨드 카드 위) · 섹터별 현재/최대(0/5) 표시 · 선택 섹터로 뽑기 자동 배치 · 가득 차면 자동 선택
  - 섹터별 배치 한도: 섹터 5/5 가득 시 6기째 소환 거부 · 다른 섹터로 이동 거부 · 같은 섹터 내 이동 허용 · 인구 확장 시 한도 증가(최대 10기)
  - PC RTS: 클릭 선택 · 좌드래그 박스 선택 · 우클릭 빈 전장 이동 · 우클릭 적 일점사
  - 업글 6종(공격/방어/공속/치명타/뽑기확률/인구수 확장) · 관리 5종 · 배속 1x/2x/3x
  - Round 1 시작 → 섹터 방어선 교전 → 돌파 → TOP10/공지 → 새로고침 후 이어하기(v7)
  - 실시간 친구 구역 관전: 접속자 닉네임 클릭 → 상대 유닛·적·섹터·미니맵 실시간 · 관전 배너 · 내 조작 잠금 · 복귀
  - 스타1 감성 루프 BGM(Web Audio) — 입장 시 시작 · 🎵 별도 토글 · 🔊 전체 음소거 연동 · 볼륨 ≤ 0.16
  - 실시간 채팅 — PC 하단 콘솔 패널(최근 메시지+입력칸+전송) · Enter 전송 · 입력 중 단축키 가드 · XSS 방지(textContent) · 두 클라이언트 송수신+알림음 · 최대 50줄 유지
  - 모바일 가로 채팅 — 상단 💬 토글(새 메시지 배지)로 드로어 열기/닫기 · 전장 비가림 · 전송
  - 모바일 가로(844×390): 레일 레이아웃 · 미니맵 숨김 · 상단 접속자 바 · 섹터 바 · '전체 선택' 버튼 · 탭 선택→탭 이동→탭 일점사
  - 모바일 세로 90도 회전 폴백 · 스프라이트/SCR 다프레임 시트 · 중앙선 행군(4섹터) · 스크린샷 생성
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
SECTOR_ANCHOR = {1: (35, 2), 2: (2, 20), 3: (2, 11), 4: (16, 11)}   # 각 5×5 코너 섹터의 방어 지점(앵커)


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
        next: G.next, watch: G.watch, sector: G.sector,
        sel: G.sel,
        me: G.me && {i: G.me.i, n: G.me.n, m: G.me.m, l: G.me.l, lm: G.me.lm, k: G.me.k,
                     un: (G.me.units || []).length, mo: (G.me.monsters || []).length,
                     wp: G.me.wp, ar: G.me.ar, ad: G.me.ad, cr: G.me.cr, lk: G.me.lk, supl: G.me.supl,
                     sup: G.me.sup, supm: G.me.supm, sp: G.me.sp, blk: G.me.blk, pc: G.me.pc,
                     bw: G.me.bw, al: G.me.al, rem: G.me.rem,
                     sec: G.me.sec || [0, 0, 0, 0], seccap: G.me.seccap || 5},
        units: G.me ? (G.me.units || []).map(u => [u.id, u.key, u.x, u.y, u.focus || 0,
                       G.smap ? G.smap[Math.floor(u.y)][Math.floor(u.x)] : 0]) : [],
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
    return client_xy_world(page, gx + 0.5, gy + 0.5)


def click_tile(page, gx, gy, mobile=False):
    p = client_xy(page, gx, gy)
    if mobile:
        page.touchscreen.tap(p["x"], p["y"])
    else:
        page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(220)


def right_click_tile(page, tx, ty):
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


def fit_metrics(page):
    """fitView 검증 — 전체 맵이 캔버스 안, 상단 HUD(배지·자원·접속자·속도) 아래에 겹치지 않고 들어오는지."""
    return page.evaluate("""() => {
        const cv = document.getElementById('game');
        const o = View.layoutOffset(cv), ow = cv.offsetWidth, oh = cv.offsetHeight;
        const a = Renderer.worldToScreen(0, 0), b = Renderer.worldToScreen(MAP.ZW, MAP.ZH);
        let hudB = 0;
        for (const id of ['stageBadge', 'resHud', 'onlineBar', 'speedBar', 'specBar']) {
            const el = document.getElementById(id);
            if (!el || el.classList.contains('hidden') || getComputedStyle(el).display === 'none') continue;
            const e = View.layoutOffset(el);
            const lx = e.x - o.x, ly = e.y - o.y, w = el.offsetWidth, h = el.offsetHeight;
            if (w <= 0 || h <= 0) continue;
            if (lx + w <= 1 || lx >= ow - 1) continue;       // 가로로 캔버스 밖
            if (ly + h <= 1) continue;                         // 탑바 안(캔버스 위)
            hudB = Math.max(hudB, ly + h);
        }
        return { ow, oh, z: Renderer.zoom(), fit: Math.min(ow / MAP.ZW, oh / MAP.ZH),
                 a: [a.x, a.y], b: [b.x, b.y], hudB, tile: Math.round(32 * Renderer.zoom()) };
    }""")


def sector_bar_text(page):
    return page.evaluate("""() => [...document.querySelectorAll('#secBar .secBtn')].map(b => ({
        id: b.id, on: b.classList.contains('on'), full: b.classList.contains('full'),
        name: b.querySelector('b').textContent, cnt: b.querySelector('i').textContent }))""")


def free_sector_tiles(page, sec):
    """그 섹터의 비어 있는 배치 가능 타일 — 방어 지점(앵커)에 가까운 순."""
    ax, ay = SECTOR_ANCHOR[sec]
    return page.evaluate("""([sec, ax, ay]) => {
        const out = [];
        for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
            if (!G.buildable[y][x]) continue;
            if (!G.smap || G.smap[y][x] !== sec) continue;
            if (G.myUnitsAt.has(x + ',' + y)) continue;
            out.push([x, y, (x - ax) * (x - ax) + (y - ay) * (y - ay)]);
        }
        out.sort((a, b) => a[2] - b[2]);
        return out.map(t => [t[0], t[1]]);
    }""", [sec, ax, ay])


def place_in_sector(page, keys, sectors=(4, 3, 2, 1), wait_ms=0, anchors=None):
    """섹터 한도를 지키며 지정 섹터 순서로 유닛을 소환한다 (서버 스냅샷 반영을 기다려 안정적)."""
    done = []
    anc = {1: (35, 2), 2: (2, 20), 3: (2, 11), 4: (16, 11)}
    if anchors:
        anc.update(anchors)
    axs = [0] + [anc[i][0] for i in (1, 2, 3, 4)]
    ays = [0] + [anc[i][1] for i in (1, 2, 3, 4)]
    for k in keys:
        t = page.evaluate("""([k, secs, axs, ays]) => {
            for (const sec of secs) {
                if ((G.me.sec[sec - 1] || 0) >= (G.me.seccap || 5)) continue;
                const ax = axs[sec], ay = ays[sec];
                const tiles = [];
                for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
                    if (!G.buildable[y][x] || !G.smap || G.smap[y][x] !== sec) continue;
                    if (G.myUnitsAt.has(x + ',' + y)) continue;
                    tiles.push([x, y, (x - ax) * (x - ax) + (y - ay) * (y - ay)]);
                }
                tiles.sort((a, b) => a[2] - b[2]);
                if (tiles.length) { Net.send({ t: 'summon', k, x: tiles[0][0], y: tiles[0][1] }); return [sec, tiles[0][0], tiles[0][1]]; }
            }
            return null;
        }""", [k, list(sectors), axs, ays])
        if t:
            done.append(t[0])
            try:
                page.wait_for_function("([x, y]) => (G.me.units || []).some(u => Math.floor(u.x) === x && Math.floor(u.y) === y)",
                                       arg=[t[1], t[2]], timeout=3000)
            except Exception:
                print("   (배치 반영 대기 초과)", k, t)
        page.wait_for_timeout(30)
    return done


def new_zone(page, grant=60000, stage=1):
    cmd(page, {"t": "new", "stage": stage})
    page.wait_for_timeout(400)
    cmd(page, {"t": "grant", "m": grant, "civ": 30})
    page.wait_for_timeout(350)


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
        lobby = page.inner_text(".lobbyHelp")
        assert "Final 15" in lobby and "인구수" in lobby and "섹터" in lobby and "사각 소용돌이" in lobby, lobby[:120]
        assert "15 ROUND" in page.inner_text(".logoSub"), page.inner_text(".logoSub")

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
        print("   시작:", {k: st0[k] for k in ("stage", "label", "rdy", "wa", "tab", "sector")}, st0["me"])
        assert st0["stage"] == 1 and st0["label"] == "Round 1" and st0["me"]["un"] == 0
        assert st0["rdy"] == 1 and st0["wa"] == 0, "첫 시작은 수동 시작(정비 대기)"
        assert st0["me"]["l"] == 1000 and st0["me"]["lm"] == 1000
        assert st0["me"]["sup"] == 0 and st0["me"]["supm"] == 17, "시작 인구수 0/17"
        assert st0["me"]["sec"] == [0, 0, 0, 0] and st0["me"]["seccap"] == 5, "섹터 한도 5기(17/4)"
        assert st0["tab"] == "gacha", "기본 탭은 뽑기"
        assert st0["view"]["land"] is False and st0["view"]["phone"] is False, "데스크톱은 가로 전환 없음"
        assert st0["sector"] == 1, "섹터 기본 선택 = 1섹터"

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

        # ---- 스타1 감성 루프 BGM (Web Audio) — 입장 시 시작 · 별도 토글 · 볼륨 ≤ 0.16 ----
        bgm = page.evaluate("() => SFX.bgmStatus()")
        print("   BGM(입장 직후):", bgm)
        assert bgm["on"] is True and bgm["playing"] is True and bgm["hasCtx"] is True, bgm
        assert bgm["vol"] <= 0.16 and bgm["level"] <= 0.161, ("BGM 볼륨 ≤ 0.16", bgm)
        assert bgm["bpm"] >= 80 and bgm["step"] >= 1, bgm
        assert page.evaluate("() => document.getElementById('btnBgm').classList.contains('on')"), "🎵 버튼 ON 표시"
        page.click("#btnBgm"); page.wait_for_timeout(350)
        bgm_off = page.evaluate("() => ({st: SFX.bgmStatus(), ls: localStorage.getItem('sd_bgm'), off: document.getElementById('btnBgm').classList.contains('off')})")
        print("   BGM 끔:", bgm_off)
        assert bgm_off["st"]["on"] is False and bgm_off["st"]["playing"] is False, bgm_off
        assert bgm_off["ls"] == "0" and bgm_off["off"], bgm_off
        assert bgm_off["st"]["level"] < 0.02, ("BGM 끔 — 볼륨 0", bgm_off)
        page.click("#btnBgm"); page.wait_for_timeout(400)
        bgm_on = page.evaluate("() => SFX.bgmStatus()")
        print("   BGM 켬:", bgm_on)
        assert bgm_on["on"] is True and bgm_on["playing"] is True and bgm_on["level"] > 0.10, bgm_on
        assert page.evaluate("() => localStorage.getItem('sd_bgm')") == "1"
        # 🔊 전체 음소거는 효과음+BGM 모두 0
        page.click("#btnSound"); page.wait_for_timeout(300)
        assert page.evaluate("() => SFX.muted()") and page.inner_text("#btnSound") == "🔇"
        assert page.evaluate("() => SFX.bgmStatus().level") < 0.02, "전체 음소거 시 BGM 도 0"
        page.click("#btnSound"); page.wait_for_timeout(400)
        assert not page.evaluate("() => SFX.muted()") and page.evaluate("() => SFX.bgmStatus().level") > 0.10
        assert page.inner_text("#btnSound") == "🔊", "음소거 해제"
        shot(page, "28_bgm_toggle")

        # ---- 사각 소용돌이 4섹터 지형 · 미니맵(좌측 하단) · 다음 웨이브 예고 ----
        mapsz = page.evaluate("""() => ({
            gx: MAP.GX, gy: MAP.GY, spawn: MAP.SPAWN, exit: MAP.EXIT, tiles: G.path.length, lay: G.lay,
            smap: G.smap ? G.smap.map(r => r.join('')).join('/') : null,
            artSec: (MAP.SECTOR || []).map(r => r.join('')).join('/'),
            bld: G.buildable.flat().filter(Boolean).length, wlk: G.walkable.flat().filter(Boolean).length,
        })""")
        print("   맵:", {k: mapsz[k] for k in ("gx", "gy", "spawn", "exit", "tiles", "bld", "wlk")})
        assert (mapsz["gx"], mapsz["gy"]) == (38, 24), mapsz
        assert mapsz["spawn"] == [0, 0] and mapsz["exit"] == [20, 11], ("입구=왼쪽 위 끝 · 코어=안쪽 중앙", mapsz["spawn"], mapsz["exit"])
        lay_rows = mapsz["lay"].split("/")
        assert len(lay_rows) == 24 and all(len(r) == 38 for r in lay_rows)
        assert lay_rows[0] == "S" + "." * 37, lay_rows[0]
        assert lay_rows[3] == "." * 38 and lay_rows[4] == "." * 38, (lay_rows[3], lay_rows[4])
        assert lay_rows[5] == "#" * 33 + "." * 5 and lay_rows[8] == "#" * 33 + "." * 5, (lay_rows[5], lay_rows[8])
        assert lay_rows[9] == "." * 22 + "#" * 11 + "." * 5, lay_rows[9]
        assert lay_rows[11] == "." * 20 + "E" + "." + "#" * 11 + "." * 5, lay_rows[11]
        assert lay_rows[14] == "." * 5 + "#" * 28 + "." * 5, lay_rows[14]
        assert lay_rows[18] == "." * 38 and lay_rows[22] == "." * 38 and lay_rows[23] == "#" * 38
        assert "p" not in mapsz["lay"]
        # 섹터 그리드 서버 == 클라이언트 == art.js (5×5 코너 정사각형 4곳)
        exp_sector = "/".join(
            ["0" * 33 + "1" * 5] * 5 + ["0" * 38] * 4 +
            ["3" * 5 + "0" * 9 + "4" * 5 + "0" * 19] * 5 + ["0" * 38] * 4 +
            ["2" * 5 + "0" * 33] * 5 + ["0" * 38])
        assert mapsz["smap"] == exp_sector and mapsz["artSec"] == exp_sector, "섹터 그리드 불일치 (sim ↔ main ↔ art)"
        assert (mapsz["bld"], mapsz["wlk"]) == (100, 575), (mapsz["bld"], mapsz["wlk"])
        assert len(mapsz["smap"].split("/")) == 24
        # ---- fitView: 전체 맵이 캔버스 안, 상단 HUD 아래에 들어온다 ----
        fm = fit_metrics(page)
        print("   fitView(데스크톱):", fm)
        assert fm["a"][0] >= -2 and fm["a"][1] >= fm["hudB"] - 2, ("맵 왼쪽/위가 HUD에 가리지 않음", fm)
        assert fm["b"][0] <= fm["ow"] + 2 and fm["b"][1] <= fm["oh"] + 2, ("맵 오른쪽/아래가 캔버스 안", fm)
        assert fm["z"] >= fm["fit"] * 0.85, ("전장이 화면에 꽤 크게 채워짐", fm)
        assert fm["tile"] >= 16, ("타일 크기", fm)
        # PC 우측 사이드바 확대(상태창+TOP10 / 큰 미니맵+자동진행) · 하단 콘솔 슬림 유지
        panels = page.evaluate("""() => {
            const R = (id) => document.getElementById(id).getBoundingClientRect();
            const side = R('sideCol'), rp = R('rankPanel'), con = R('console'), st = R('stage');
            const hud = R('resHud'), mw = R('miniWrap'), au = R('btnAuto');
            const sideEl = document.getElementById('sideCol');
            const inSide = (id) => sideEl.contains(document.getElementById(id));
            return { sideW: Math.round(side.width), sideH: Math.round(side.height),
                     conH: Math.round(con.height), stageW: Math.round(st.width), stageH: Math.round(st.height),
                     stageR: Math.round(st.right), sideL: Math.round(side.left),
                     hud: [Math.round(hud.left), Math.round(hud.top), Math.round(hud.width), Math.round(hud.height), Math.round(hud.bottom)],
                     rank: [Math.round(rp.left), Math.round(rp.top), Math.round(rp.width), Math.round(rp.height), Math.round(rp.bottom)],
                     mini: [Math.round(mw.left), Math.round(mw.top), Math.round(mw.width), Math.round(mw.height), Math.round(mw.bottom)],
                     auto: [Math.round(au.left), Math.round(au.top), Math.round(au.width), Math.round(au.height), Math.round(au.bottom)],
                     inSide: ['resHud', 'rankPanel', 'miniWrap', 'btnAuto'].every(inSide),
                     hudNumFs: parseFloat(getComputedStyle(document.getElementById('topMin')).fontSize),
                     hudKillsFs: parseFloat(getComputedStyle(document.getElementById('hudKills')).fontSize),
                     rankTitleFs: parseFloat(getComputedStyle(document.querySelector('#rankPanel .rhTitle')).fontSize),
                     rankRowFs: parseFloat(getComputedStyle(document.querySelector('#rankList .rankRow') || document.querySelector('#rankList .rankEmpty')).fontSize),
                     autoTxt: document.getElementById('btnAuto').textContent,
                     autoVis: getComputedStyle(document.getElementById('btnAuto')).display !== 'none' };
        }""")
        print("   패널 크기:", panels)
        assert 280 <= panels["sideW"] <= 320, ("PC 우측 사이드바 확대(280~320px)", panels)
        assert panels["conH"] <= 190, ("하단 콘솔 높이 슬림(≤190px)", panels)
        assert panels["stageW"] >= 1000 and panels["stageH"] >= 540, ("전장 캔버스 확보", panels)
        assert panels["stageR"] <= panels["sideL"] + 1, ("우측 사이드바가 전장 캔버스를 가리지 않음", panels)
        assert panels["inSide"], "상태창·TOP10·미니맵·자동진행은 우측 사이드바 안에 있어야 한다"
        assert panels["hud"][4] <= panels["rank"][1] and panels["rank"][4] <= panels["mini"][1] and panels["mini"][4] <= panels["auto"][1], ("우측 상단 상태창→TOP10, 하단 미니맵→자동진행 순서", panels)
        assert panels["hud"][2] >= 290 and panels["rank"][2] >= 290 and panels["mini"][2] >= 280, ("사이드바 카드 폭", panels)
        assert panels["hudNumFs"] >= 16 and panels["hudKillsFs"] >= 16, ("상태창 숫자 확대", panels)
        assert panels["rankTitleFs"] >= 14 and panels["rankRowFs"] >= 13, ("TOP 10 글씨 확대", panels)
        assert panels["autoVis"] and "자동진행" in panels["autoTxt"] and panels["auto"][2] >= 280, ("미니맵 하단 자동진행 토글", panels)

        mm = page.evaluate("""() => {
            const el = document.getElementById('minimap'), w = document.getElementById('miniWrap');
            const r = el.getBoundingClientRect(), side = document.getElementById('sideCol').getBoundingClientRect();
            const c = el.getContext('2d').getImageData(0, 0, el.width, el.height).data;
            let colored = 0, grey = 0, green = 0;
            for (let i = 0; i < c.length; i += 4) { if (c[i+3] > 0) { grey++; if (Math.abs(c[i]-c[i+1]) > 20 || Math.abs(c[i+1]-c[i+2]) > 20) colored++;
                if (c[i+1] > c[i] + 12 && c[i+1] > c[i+2] + 10) green++; } }
            return { vis: getComputedStyle(w).display !== 'none' && r.width > 100, inSide: document.getElementById('sideCol').contains(w),
                     right: side.right - r.right, bottom: side.bottom - r.bottom, w: Math.round(r.width), h: Math.round(r.height), grey, green };
        }""")
        print("   미니맵:", mm)
        assert mm["vis"] and mm["inSide"], mm
        assert 280 <= mm["w"] <= 310 and 180 <= mm["h"] <= 200, ("PC 미니맵 확대(약 280~310 × 180~200)", mm)
        assert mm["right"] < 20 and mm["bottom"] < 60, ("미니맵이 우측 하단(사이드바 안)이 아님", mm)
        assert mm["grey"] > 12000, "미니맵 지형이 그려지지 않음"
        assert mm["green"] >= 140, "미니맵에 코너 정사각형 4섹터(녹색 패드)가 그려지지 않음"
        nx = st0["next"]
        print("   다음 예고:", nx)
        assert nx and nx["n"] == 1 and nx["cnt"] >= 1 and nx["name"] == "저글링" and nx["label"] == "Round 1", nx
        assert page.is_visible("#nextWave")
        nwtxt = page.inner_text("#nextWave")
        assert "다음" in nwtxt and nx["name"] in nwtxt and str(nx["cnt"]) in nwtxt, nwtxt
        prev_ok = page.evaluate("""() => {
            const cv = document.getElementById('game');
            const s = Renderer.worldToScreen((MAP.SPAWN[0] + 1.8) * 32, (MAP.SPAWN[1] + 1.55) * 32);
            const c = cv.getContext('2d');
            const k = cv.width / cv.offsetWidth;
            const d = c.getImageData(Math.max(0, Math.round(s.x * k) - 14), Math.max(0, Math.round(s.y * k) - 34), 28, 40).data;
            let bright = 0;
            for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 210) bright++;
            return bright;
        }""")
        print("   예고 스프라이트 밝은 픽셀:", prev_ok)
        assert prev_ok >= 30, ("입구(왼쪽 위 끝) 예고 스프라이트가 안 보임", prev_ok)

        # ---- 자동진행 토글 (기본 OFF) ----
        assert st0["auto"] == 0
        page.click("#btnAuto"); page.wait_for_timeout(320)
        assert page.evaluate("() => G.auto") == 1
        page.click("#btnAuto"); page.wait_for_timeout(320)
        assert page.evaluate("() => G.auto") == 0

        # ---- 실시간 채팅 (PC 하단 콘솔) — 최근 메시지 · 입력칸 · 전송 버튼 · Enter 전송 · 단축키 가드 ----
        chat_geom = page.evaluate("""() => {
            const R = (id) => { const b = document.getElementById(id).getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)]; };
            const cp = document.getElementById('chatPanel'), sel = document.getElementById('selPanel');
            const st = document.getElementById('stage').getBoundingClientRect();
            return { panel: R('chatPanel'), sel: R('selPanel'), list: R('chatList'), input: R('chatInput'), send: R('chatSend'),
                     inSel: sel.contains(cp), inConsole: document.getElementById('console').contains(cp),
                     stage: [Math.round(st.left), Math.round(st.top), Math.round(st.width), Math.round(st.height)],
                     disp: getComputedStyle(cp).display,
                     btnChatDisp: getComputedStyle(document.getElementById('btnChat')).display,
                     placeholder: document.getElementById('chatInput').placeholder };
        }""")
        print("   채팅 패널(PC):", chat_geom)
        assert chat_geom["inSel"] and chat_geom["inConsole"] and chat_geom["disp"] != "none"
        assert chat_geom["panel"][2] >= 260 and chat_geom["panel"][3] >= 120, "채팅 패널 크기"
        assert chat_geom["input"][2] >= 120 and chat_geom["send"][0] >= chat_geom["input"][0] + chat_geom["input"][2] - 1, chat_geom
        assert chat_geom["btnChatDisp"] == "none", "PC 에서는 채팅 패널 상시 표시(상단 💬 버튼 숨김)"
        assert "Enter" in chat_geom["placeholder"]
        # Enter 로 전송
        page.click("#chatInput")
        page.keyboard.type("영빈 첫 채팅")
        page.keyboard.press("Enter")
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '영빈 첫 채팅')", timeout=4000)
        page.wait_for_timeout(250)
        assert "영빈 첫 채팅" in page.inner_text("#chatList")
        assert page.evaluate("() => document.getElementById('chatInput').value") == "", "전송 후 입력칸 비움"
        # 채팅 입력 중 게임 단축키(Q/W/E/M/1~3 등) 미간섭
        before_guard = page.evaluate("() => ({m: G.me.m, bm: G.buildMode, sel: G.sel, tab: HUD.tab, wp: G.me.wp, un: (G.me.units||[]).length})")
        page.click("#chatInput")
        page.keyboard.type("qwe123m a")
        page.wait_for_timeout(250)
        guard = page.evaluate("() => ({m: G.me.m, bm: G.buildMode, sel: G.sel, tab: HUD.tab, wp: G.me.wp, un: (G.me.units||[]).length, val: document.getElementById('chatInput').value})")
        print("   채팅 입력 단축키 가드:", guard)
        assert guard["val"] == "qwe123m a" and 0 <= guard["m"] - before_guard["m"] <= 5 and guard["bm"] is None, ("PC 채팅 입력 중 단축키 미간섭", guard, before_guard)
        assert guard["tab"] == before_guard["tab"] and guard["wp"] == before_guard["wp"] and guard["un"] == before_guard["un"]
        page.fill("#chatInput", "")
        page.evaluate("() => document.getElementById('chatInput').blur()")
        # 전송 버튼 클릭으로도 전송
        page.fill("#chatInput", "전송 버튼으로 보냄")
        page.click("#chatSend"); page.wait_for_timeout(450)
        assert page.evaluate("() => (G.chat || []).some(m => m.m === '전송 버튼으로 보냄')"), "전송 버튼"

        # ---- 탭 / [1섹터][2섹터][3섹터][4섹터] 선택 바 ----
        tabs = page.evaluate("() => [...document.querySelectorAll('#cmdTabs .ctab')].map(b => b.textContent.trim())")
        assert tabs == ["뽑기", "유닛", "업글", "관리"], tabs
        bar = sector_bar_text(page)
        print("   섹터 바 초기:", bar)
        assert [b["name"] for b in bar] == ["1섹터", "2섹터", "3섹터", "4섹터"], bar
        assert [b["cnt"] for b in bar] == ["0/5", "0/5", "0/5", "0/5"], bar
        assert bar[0]["on"] and not bar[1]["on"], "기본 선택 = 1섹터"
        # 섹터 바는 커맨드 카드(탭) 위에 있다
        geom = page.evaluate("""() => { const b = document.getElementById('secBar').getBoundingClientRect();
            const t = document.getElementById('cmdTabs').getBoundingClientRect(); const w = document.getElementById('cmdWrap');
            return { above: b.bottom <= t.top + 1, inWrap: w.contains(document.getElementById('secBar')), w: b.width, h: b.height }; }""")
        assert geom["above"] and geom["inWrap"] and geom["w"] > 200 and geom["h"] >= 20, geom

        # ---- 뽑기 1회 = 1기 · 선택한 섹터(1섹터)에 자동 배치 ----
        cmd(page, {"t": "grant", "m": 1200})
        page.wait_for_timeout(350)
        before = state(page)["me"]["un"]
        page.click("#cmdCard .cmdBtn:nth-child(3)")     # 영웅 뽑기
        page.wait_for_timeout(800)
        st_g = state(page)
        print("   뽑기(영웅):", before, "→", st_g["me"]["un"], "섹터", st_g["me"]["sec"], "바", [b["cnt"] for b in sector_bar_text(page)])
        assert st_g["me"]["un"] == before + 1, "뽑기 1회 = 유닛 1기"
        assert st_g["me"]["sec"] == [1, 0, 0, 0], ("선택한 1섹터에 배치", st_g["me"]["sec"])
        assert sector_bar_text(page)[0]["cnt"] == "1/5", sector_bar_text(page)
        assert all(u[5] == 1 for u in st_g["units"]), ("섹터 1 타일에 있어야", st_g["units"])
        for _ in range(2):
            page.click("#cmdCard .cmdBtn:nth-child(1)")
            page.wait_for_timeout(480)
        st_g2 = state(page)
        assert st_g2["me"]["un"] == before + 3, ("뽑기 1회당 1기 고정", st_g2["me"]["un"])
        assert st_g2["me"]["sup"] == 3 and st_g2["me"]["sec"] == [3, 0, 0, 0], (st_g2["me"]["sup"], st_g2["me"]["sec"])
        placed = page.evaluate("""() => (G.me.units || []).map(u => {
            const gx = Math.floor(u.x), gy = Math.floor(u.y);
            return { ok: !!G.buildable[gy][gx], sec: G.smap[gy][gx] };
        })""")
        assert all(p["ok"] and p["sec"] == 1 for p in placed), placed
        # ---- 2섹터 버튼 클릭 → 선택 변경 · 그 섹터로 뽑기 ----
        page.click("#sec2"); page.wait_for_timeout(300)
        bar2 = sector_bar_text(page)
        assert page.evaluate("() => G.sector") == 2 and bar2[1]["on"] and not bar2[0]["on"], bar2
        page.click("#cmdCard .cmdBtn:nth-child(1)"); page.wait_for_timeout(500)
        st_g3 = state(page)
        assert st_g3["me"]["sec"] == [3, 1, 0, 0], ("2섹터 선택 후 뽑기 → 2섹터에 배치", st_g3["me"]["sec"])
        assert sector_bar_text(page)[1]["cnt"] == "1/5", sector_bar_text(page)
        shot(page, "03_gacha_tab")

        # ---- 1섹터를 5/5까지 채우고 6기째 거부 · 가득 찬 버튼 클릭 시 자동 선택 ----
        page.click("#sec1"); page.wait_for_timeout(300)
        assert page.evaluate("() => G.sector") == 1
        for _ in range(2):
            page.click("#cmdCard .cmdBtn:nth-child(1)"); page.wait_for_timeout(470)
        st_f = state(page)
        assert st_f["me"]["sec"] == [5, 1, 0, 0], st_f["me"]["sec"]
        assert sector_bar_text(page)[0]["full"] and sector_bar_text(page)[0]["cnt"] == "5/5", sector_bar_text(page)
        # 6기째 뽑기 → 섹터 1 가득 → 빈 섹터 자동 선택 (2섹터는 1/5 → 2섹터) + 토스트
        page.click("#cmdCard .cmdBtn:nth-child(1)"); page.wait_for_timeout(600)
        st_f2 = state(page)
        toast = page.inner_text("#toasts")
        print("   섹터 가득 후 자동 선택:", st_f2["sector"], st_f2["me"]["sec"], "| 토스트:", toast.replace("\n", " / ")[:80])
        assert "섹터 1" in toast and "자동 선택" in toast, toast
        assert st_f2["me"]["sec"][0] == 5 and sum(st_f2["me"]["sec"]) == 7, st_f2["me"]["sec"]
        assert st_f2["sector"] == 2, ("빈 섹터(2) 자동 선택", st_f2["sector"])
        # 가득 찬 1섹터 버튼을 눌러도 빈 섹터로 자동 선택
        page.click("#sec1"); page.wait_for_timeout(350)
        assert page.evaluate("() => G.sector") == 2, ("가득 찬 섹터 클릭 → 빈 섹터 자동 선택", page.evaluate("() => G.sector"))
        assert "자동 선택" in page.inner_text("#toasts")

        # ---- 상점 배치 + 단일 전장 배치 그리드 + 벽/입구/코어 거부 + 섹터 가득 타일 거부 ----
        new_zone(page, 60000, 1)
        page.evaluate("() => HUD.setTab('shop')")
        page.wait_for_timeout(400)
        shop_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        assert shop_btns >= 20 and page.evaluate("() => document.getElementById('cmdCard').classList.contains('scroll')")
        st_b = state(page)
        page.click("#cmdCard .cmdBtn:nth-child(3)")      # 질럿
        page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'unit'")
        click_tile(page, 35, 2)                            # 1섹터(5×5) 중앙 타일 — fitView 로 HUD 아래에 다 보인다
        page.wait_for_timeout(450)
        st_b2 = state(page)
        assert st_b2["me"]["un"] == st_b["me"]["un"] + 1, "상점 유닛 배치 실패"
        assert st_b2["units"][-1][5] == 1 and st_b2["sector"] == 1, ("배치한 타일의 섹터로 선택 갱신", st_b2["units"][-1], st_b2["sector"])
        # 배치 그리드 스크린샷
        page.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        page.wait_for_timeout(250)
        shot(page, "03_built")
        # 절벽 벽 클릭 거부 (섹터와 떨어진 벽)
        click_tile(page, 10, 5); page.wait_for_timeout(350)
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "절벽 벽에는 배치되면 안 됨"
        assert "절벽" in page.inner_text("#toasts") or "놓을 수" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 입구(왼쪽 위 끝) 바로 앞 거부
        page.evaluate("() => G.doCommand({k:'summon', key:'marine'})"); page.wait_for_timeout(200)
        click_tile(page, 0, 1); page.wait_for_timeout(350)
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "입구 바로 앞에는 배치되면 안 됨"
        # 코어 주변(일반 통로) 거부
        page.evaluate("() => G.doCommand({k:'summon', key:'marine'})"); page.wait_for_timeout(200)
        click_tile(page, 19, 11); page.wait_for_timeout(350)
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "코어 주변에는 배치되면 안 됨"
        page.keyboard.press("Escape"); page.wait_for_timeout(150)

        # ---- 섹터 한도: 3섹터(왼쪽 안쪽 코너)를 상점 클릭으로 5/5 채우고 6기째 클릭 거부 + 토스트 ----
        new_zone(page, 60000, 1)
        page.evaluate("() => HUD.setTab('shop')"); page.wait_for_timeout(350)
        s3_tiles = free_sector_tiles(page, 3)
        assert len(s3_tiles) >= 6
        placed_n = 0
        for i in range(5):
            page.evaluate("() => G.doCommand({k:'summon', key:'zealot'})"); page.wait_for_timeout(140)
            t = free_sector_tiles(page, 3)[0]
            click_tile(page, t[0], t[1]); page.wait_for_timeout(300)
            placed_n += 1
        st_cap = state(page)
        print("   3섹터 가득(상점):", st_cap["me"]["sec"], "바", [b["cnt"] for b in sector_bar_text(page)])
        assert st_cap["me"]["sec"] == [0, 0, 5, 0], st_cap["me"]["sec"]
        assert sector_bar_text(page)[2]["full"], sector_bar_text(page)
        # 6기째: 3섹터는 가득 → 3섹터 타일 클릭은 거부
        page.evaluate("() => G.doCommand({k:'summon', key:'zealot'})"); page.wait_for_timeout(200)
        t6 = free_sector_tiles(page, 3)[0]
        click_tile(page, t6[0], t6[1]); page.wait_for_timeout(400)
        toast = page.inner_text("#toasts")
        assert "섹터 3" in toast and "가득" in toast, toast
        assert state(page)["me"]["un"] == 5, ("섹터 가득 타일 클릭 거부", state(page)["me"]["un"])
        # 2섹터 타일을 클릭하면 그 섹터로 배치(자동으로 선택 섹터 이동)
        t2 = free_sector_tiles(page, 2)[0]
        click_tile(page, t2[0], t2[1]); page.wait_for_timeout(450)
        st_c2 = state(page)
        assert st_c2["me"]["un"] == 6 and st_c2["me"]["sec"] == [0, 1, 5, 0], ("다른 섹터 타일 클릭 → 그 섹터에 배치", st_c2["me"]["sec"])
        page.keyboard.press("Escape"); page.wait_for_timeout(120)

        # ---- 인구수 제한 17 → 확장(섹터 한도 6) ----
        new_zone(page, 60000, 1)
        page.wait_for_timeout(300)
        # 17기까지 채운다 (섹터별 한도 5 준수: 5/5/5/2)
        guard = 0
        while page.evaluate("() => (G.me.units || []).length") < 17 and guard < 80:
            guard += 1
            ok = page.evaluate("""() => {
                for (let sec = 1; sec <= 4; sec++) {
                    if ((G.me.sec[sec - 1] || 0) >= (G.me.seccap || 5)) continue;
                    for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
                        if (G.buildable[y][x] && G.smap[y][x] === sec && !G.myUnitsAt.has(x + ',' + y)) {
                            Net.send({ t: 'summon', k: 'zergling', x, y }); return true;
                        }
                    }
                }
                return false;
            }""")
            if not ok:
                break
            page.wait_for_timeout(75)
        st_cap = state(page)
        print("   인구수 가득:", st_cap["me"]["un"], "/", st_cap["me"]["supm"], "섹터", st_cap["me"]["sec"])
        assert st_cap["me"]["un"] == 17 and st_cap["me"]["sup"] == 17 and st_cap["me"]["supm"] == 17, st_cap["me"]
        assert st_cap["me"]["sec"] == [5, 5, 5, 2], st_cap["me"]["sec"]
        # 18기째 거부 (서버 + 클라 토스트) — 남는 자리는 있지만 인구 상한
        page.evaluate("""() => { for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++)
            if (G.buildable[y][x] && G.smap[y][x] === 4 && !G.myUnitsAt.has(x + ',' + y)) { Net.send({t:'summon', k:'marine', x, y}); return; } }""")
        page.wait_for_timeout(450)
        assert "인구" in page.inner_text("#toasts"), page.inner_text("#toasts")
        assert state(page)["me"]["un"] == 17
        # 업글 탭 '인구수 확장' → 상한 +5 (22) · 섹터 한도 5 → 6 (바 표시가 x/6)
        page.evaluate("() => HUD.setTab('upg')"); page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["공격력", "방어력", "공속", "치명타", "뽑기확률", "인구수 확장"]
        assert page.evaluate("() => G.me.m >= HUD.upCost('supply', G.me.supl)"), state(page)["me"]
        page.click("#cmdCard .cmdBtn:nth-child(6)"); page.wait_for_timeout(500)
        st_exp = state(page)
        print("   인구수 확장:", st_exp["me"]["supl"], "상한", st_exp["me"]["supm"], "섹터한도", st_exp["me"]["seccap"], "바", [b["cnt"] for b in sector_bar_text(page)])
        assert st_exp["me"]["supl"] == 1 and st_exp["me"]["supm"] == 22 and st_exp["me"]["seccap"] == 6
        assert "17/22" in page.inner_text("#topSup") and sector_bar_text(page)[0]["cnt"] == "5/6", sector_bar_text(page)
        shot(page, "03f_upgrades")

        # ---- 업그레이드 6종 ----
        cmd(page, {"t": "grant", "m": 4000}); page.wait_for_timeout(300)
        for i in (1, 2, 3, 4, 5):
            page.click(f"#cmdCard .cmdBtn:nth-child({i})"); page.wait_for_timeout(300)
        st_u = state(page)
        assert (st_u["me"]["wp"], st_u["me"]["ar"], st_u["me"]["ad"]) == (1, 1, 1), st_u["me"]
        assert st_u["me"]["cr"] >= 1 and st_u["me"]["lk"] >= 1, "치명타/뽑기확률 업글 반영 실패"

        # ---- 관리 탭: 판매·재배치·중복정리·강제정리·자동진행 ----
        page.evaluate("() => HUD.setTab('manage')"); page.wait_for_timeout(350)
        assert page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)") == \
            ["판매", "재배치", "중복정리", "강제정리", "자동진행"]
        page.click("#cmdCard .cmdBtn:nth-child(4)"); page.wait_for_timeout(500)
        assert page.evaluate("() => G.me.pc > 0") or "정리" in page.inner_text("#toasts"), page.inner_text("#toasts")

        # ---- PC RTS 조작: 클릭 선택 → 우클릭 이동 / 박스 선택 → 다중 이동 / 우클릭 일점사 / 섹터 가득 이동 거부 ----
        new_zone(page, 60000, 1)
        page.wait_for_timeout(300)
        # 1섹터에 2기(질럿·마린) 배치 → 1섹터를 가득 채우지 않은 상태
        page.wait_for_timeout(200)
        units_now = state(page)["units"]
        assert len(units_now) == 0
        place_in_sector(page, ["zealot", "marine"], sectors=(1,))
        page.wait_for_timeout(500)
        units_now = state(page)["units"]
        assert len(units_now) == 2 and all(u[5] == 1 for u in units_now), units_now
        # 유닛 목록은 렌더 정렬(y 오름차순)로 바뀌므로, HUD에 가리지 않는 맨 아래 줄(y가 가장 큰) 유닛을 고른다
        u0 = sorted(units_now, key=lambda u: -u[3])[0]
        assert u0[3] >= 2.5, units_now
        click_tile(page, int(u0[2] // 1), int(u0[3] // 1))
        page.wait_for_timeout(300)
        st_sel = state(page)
        assert st_sel["sel"] and st_sel["sel"]["kind"] == "unit" and st_sel["sel"]["ids"] == [u0[0]], st_sel["sel"]
        assert page.inner_text("#selName")
        shot(page, "03d_unit_selected")
        # 우클릭: 빈 전장 타일(같은 1섹터)로 즉시 이동
        empty_t = free_sector_tiles(page, 1)[0]
        dx_t, dy_t = empty_t[0] + 0.5, empty_t[1] + 0.5
        right_click_tile(page, dx_t, dy_t)
        page.wait_for_timeout(500)
        moved_u = [u for u in state(page)["units"] if u[0] == u0[0]][0]
        print("   우클릭 이동:", (u0[2], u0[3]), "→", (moved_u[2], moved_u[3]), "목표", (dx_t, dy_t))
        assert abs(moved_u[2] - dx_t) < 0.01 and abs(moved_u[3] - dy_t) < 0.01, ("우클릭 이동 실패", moved_u, empty_t)
        shot(page, "03e_moved")
        # 우클릭 벽 → 이동 거부
        right_click_tile(page, 10.5, 5.5); page.wait_for_timeout(350)
        moved_u2 = [u for u in state(page)["units"] if u[0] == u0[0]][0]
        assert abs(moved_u2[2] - dx_t) < 0.01 and abs(moved_u2[3] - dy_t) < 0.01, "벽으로의 이동이 거부되어야 함"
        assert "지형" in page.inner_text("#toasts") or "절벽" in page.inner_text("#toasts"), page.inner_text("#toasts")

        # 3섹터(왼쪽 안쪽 코너)를 4/5로 만들고: 다른 섹터 유닛을 3섹터로 이동하려 하면 거부
        place_in_sector(page, ["zealot"] * 4, sectors=(3,))       # 3섹터 4/5
        page.wait_for_timeout(450)
        place_in_sector(page, ["marine", "marine", "marine"], sectors=(2,))   # 2섹터에 유닛
        page.wait_for_timeout(500)
        st_sec = state(page)
        assert st_sec["me"]["sec"][2] == 4 and st_sec["me"]["sec"][1] == 3, st_sec["me"]["sec"]
        # 2섹터 유닛 2기를 선택해 3섹터(4/5 → 1자리)로 우클릭 이동 → 거부 (2기 > 1자리)
        s2_units = [u for u in st_sec["units"] if u[5] == 2]
        s2_ids = [s2_units[0][0], s2_units[1][0]]
        page.evaluate("(ids) => { G.sel = { kind: 'unit', ids }; }", s2_ids)
        dest3 = free_sector_tiles(page, 3)[0]
        right_click_tile(page, dest3[0] + 0.5, dest3[1] + 0.5); page.wait_for_timeout(450)
        toast = page.inner_text("#toasts")
        print("   섹터 가득 이동 거부:", toast.replace("\n", " / ")[-70:])
        assert "섹터 3" in toast and ("자리가 부족" in toast or "가득" in toast), toast
        after_sec = state(page)
        assert {u[0]: u[5] for u in after_sec["units"]}[s2_ids[0]] == 2, "거부 시 이동하지 않는다"
        assert after_sec["me"]["sec"][2] == 4
        # 2섹터 유닛 1기만 이동 → 1자리 남았으니 허용 → 3섹터 5/5
        page.evaluate("(id) => { G.sel = { kind: 'unit', ids: [id] }; }", s2_ids[0])
        right_click_tile(page, dest3[0] + 0.5, dest3[1] + 0.5); page.wait_for_timeout(500)
        st_mv = state(page)
        assert st_mv["me"]["sec"][2] == 5 and {u[0]: u[5] for u in st_mv["units"]}[s2_ids[0]] == 3, ("1자리 남으면 이동 허용", st_mv["me"]["sec"])
        # 3섹터가 5/5 가득 찬 상태에서 같은 3섹터 안 이동은 허용
        u_in3 = [u for u in st_mv["units"] if u[0] == s2_ids[0]][0]
        page.evaluate("(id) => { G.sel = { kind: 'unit', ids: [id] }; }", u_in3[0])
        free3 = free_sector_tiles(page, 3)[0]
        right_click_tile(page, free3[0] + 0.5, free3[1] + 0.5); page.wait_for_timeout(450)
        st_mv2 = state(page)
        u_after = [u for u in st_mv2["units"] if u[0] == u_in3[0]][0]
        assert abs(u_after[2] - (free3[0] + 0.5)) < 0.01 and abs(u_after[3] - (free3[1] + 0.5)) < 0.01, ("같은 섹터 내 이동 허용", u_after, free3)

        # 박스 선택: 왼쪽 안쪽 코너(3섹터, x 0..4 · y 9..13)에 있는 유닛을 좌드래그로 선택
        page.wait_for_timeout(500)
        box_units = page.evaluate("""() => (G.me.units || []).filter(u => G.smap[Math.floor(u.y)][Math.floor(u.x)] === 3).map(u => [u.id, u.x, u.y])""")
        print("   박스 선택 대상(3섹터):", box_units)
        assert len(box_units) >= 2, box_units
        a = client_xy_world(page, 0.2, 8.8)
        b = client_xy_world(page, 5.2, 14.2)
        page.mouse.move(a["x"], a["y"]); page.mouse.down(); page.mouse.move((a["x"]+b["x"])/2, (a["y"]+b["y"])/2, steps=4)
        page.mouse.move(b["x"], b["y"], steps=4); page.wait_for_timeout(120)
        shot(page, "03c_box_select")
        page.mouse.up(); page.wait_for_timeout(350)
        st_box = state(page)
        print("   박스 선택 결과:", st_box["sel"])
        assert st_box["sel"] and len(st_box["sel"]["ids"]) >= 2, ("드래그 박스 다중 선택 실패", st_box["sel"])
        ids_box = st_box["sel"]["ids"]
        # 다중 선택 유닛을 우클릭으로 3섹터 안 다른 위치로 이동 (같은 섹터 → 한도 무관)
        far_empty = page.evaluate("""() => {
            const out = [];
            for (let y = 9; y <= 13; y++) for (let x = 0; x <= 4; x++)
                if (G.buildable[y][x] && G.smap[y][x] === 3 && !G.myUnitsAt.has(x + ',' + y)) out.push([x, y]);
            return out.length ? out[out.length - 1] : null;
        }""")
        assert far_empty, "3섹터 빈 타일 없음"
        mx_t, my_t = far_empty[0], far_empty[1]
        right_click_tile(page, mx_t + 0.5, my_t + 0.5)
        page.wait_for_timeout(600)
        after_multi = {u[0]: (u[2], u[3], u[5]) for u in state(page)["units"]}
        got = [after_multi[i] for i in ids_box]
        print("   다중 이동:", got, "목표", (mx_t, my_t))
        assert any(abs(g[0] - (mx_t + 0.5)) < 0.01 and abs(g[1] - (my_t + 0.5)) < 0.01 for g in got), ("다중 이동 목표 타일 실패", got)
        assert all(g[2] == 3 for g in got), ("다중 이동은 목표 섹터(3) 안에만", got)

        # ---- Round 1 클리어용 방어선: 섹터별 한도(5기) 지켜 4섹터에 분산 배치 ----
        new_zone(page, 60000, 1)
        page.wait_for_timeout(350)
        keys17 = ["torrasque", "tank", "reaver", "hightemplar", "archon",
                  "torrasque", "tank", "reaver", "hightemplar", "archon",
                  "torrasque", "tank", "reaver", "archon", "goliath",
                  "archon", "tank"]
        place_in_sector(page, keys17, sectors=(4, 3, 2, 1), wait_ms=130)
        page.wait_for_timeout(800)
        st_d = state(page)
        print("   방어선 구성:", st_d["me"]["un"], "/", st_d["me"]["supm"], "섹터", st_d["me"]["sec"])
        assert st_d["me"]["un"] == 17 and max(st_d["me"]["sec"]) <= 5 and st_d["me"]["sec"] == [2, 5, 5, 5], st_d["me"]["sec"]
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
        page.wait_for_function("() => (G.me.monsters || []).length >= 5 || G.me.k >= 1", timeout=15000)
        shot(page, "04_wave_monsters")
        on_track = page.evaluate("() => (G.me.monsters || []).every(m => G.walkable[Math.floor(m.y)][Math.floor(m.x)])")
        assert on_track, "모든 적은 전장 바닥 위"
        # 박스 선택(3섹터 방어선) + 우클릭 적 일점사 (움직이는 적은 타이밍에 따라 빗나갈 수 있어 최대 3회 시도)
        a = client_xy_world(page, 0.2, 8.8)
        b = client_xy_world(page, 5.2, 14.2)
        page.mouse.move(a["x"], a["y"]); page.mouse.down(); page.mouse.move(b["x"], b["y"], steps=5); page.mouse.up()
        page.wait_for_timeout(300)
        sel_now = state(page)["sel"]
        assert sel_now and len(sel_now["ids"]) >= 2, ("박스 선택 실패", sel_now)
        focus_ok = False
        for _try in range(4):
            alive_m = page.evaluate("""() => {
                const ms = G.me.monsters || [];
                if (!ms.length) return null;
                const still = ms.filter(m => m.att === 2);
                const pool = still.length ? still : ms;
                const m = pool[pool.length - 1];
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

        # ---- 새로고침 후 이어하기 (v8) ----
        page.evaluate("() => Save.write(G, true)")
        page.wait_for_timeout(300)
        assert page.evaluate("() => localStorage.getItem('sd_solo_v8') !== null")
        page.reload(wait_until="load")
        page.wait_for_timeout(1400)
        assert "이어하기" in page.inner_text("#continueBtn") and "Round 2" in page.inner_text("#continueBtn"), page.inner_text("#continueBtn")
        shot(page, "07_lobby_continue")
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play'", timeout=15000)
        page.wait_for_timeout(900)
        st3 = state(page)
        assert st3["me"]["un"] >= 1 and st3["rdy"] == 1 and st3["stage"] == 2, st3
        assert max(st3["me"]["sec"]) <= st3["me"]["seccap"]
        shot(page, "09_rank_panel")

        # ---- 쇼케이스: Round 12 다크 템플러 대군 — 4섹터에 나눠 배치, 1섹터에서 길막 교전 ----
        new_zone(page, 60000, 12)
        page.wait_for_timeout(400)
        for _ in range(2):
            cmd(page, {"t": "up", "kind": "supply"}); page.wait_for_timeout(110)
        page.wait_for_timeout(300)
        show_keys = ["torrasque", "tank", "reaver", "hightemplar", "archon", "goliath",
                     "torrasque", "tank", "reaver", "hightemplar", "archon", "goliath",
                     "torrasque", "tank", "reaver", "hightemplar", "archon", "goliath",
                     "torrasque", "tank", "hightemplar", "archon"]
        place_in_sector(page, show_keys[:18], sectors=(1, 2, 3, 4), wait_ms=120)
        page.wait_for_timeout(700)
        st_sh = state(page)
        print("   쇼케이스 배치:", st_sh["me"]["un"], "섹터", st_sh["me"]["sec"], "한도", st_sh["me"]["seccap"])
        assert st_sh["me"]["un"] >= 15 and max(st_sh["me"]["sec"]) <= st_sh["me"]["seccap"], st_sh["me"]
        shot(page, "16_showcase_units_ready")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        blk = {"max": 0, "k": 0, "mo": 0}
        for _ in range(450):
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

        # ---- 대물량 스웜: Round 8 벌쳐 110기 — 2섹터(왼쪽 아래 코너) 방어선에 몰려오는 물량 포착 (최대 9기/섹터) ----
        new_zone(page, 60000, 8)
        page.wait_for_timeout(400)
        for _ in range(5):
            cmd(page, {"t": "up", "kind": "supply"}); page.wait_for_timeout(100)
        page.wait_for_timeout(300)
        swarm_keys = ["torrasque", "tank", "reaver", "hightemplar", "archon", "torrasque", "tank", "reaver",
                      "hightemplar"]
        place_in_sector(page, swarm_keys, sectors=(2,), anchors={2: (1, 12)})
        page.wait_for_timeout(700)
        st_sw = state(page)
        print("   대물량 방어선:", st_sw["me"]["un"], "/", st_sw["me"]["supm"], "섹터", st_sw["me"]["sec"])
        assert st_sw["me"]["un"] == 9 and st_sw["me"]["sec"] == [0, 9, 0, 0], st_sw["me"]["sec"]
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        peak = {"mo": 0, "blk": 0, "fps": 0}
        for _ in range(44):
            page.wait_for_timeout(550)
            st = page.evaluate("() => ({mo: (G.me.monsters || []).length, blk: G.me.blk, fps: G._fps, wa: G.waveActive})")
            peak["mo"] = max(peak["mo"], st["mo"]); peak["blk"] = max(peak["blk"], st["blk"]); peak["fps"] = max(peak["fps"], st["fps"])
            if st["mo"] >= 45:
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
        # ---- 두 클라이언트 간 실시간 채팅 — 친구 → 영빈 수신 + SFX.play('chat') / 영빈 → 친구 답장 ----
        page.evaluate("() => { window.__sfx = []; if (!window.__sfxWrapped) { window.__sfxWrapped = true; const o = SFX.play; SFX.play = (n, opt) => { window.__sfx.push(n); return o(n, opt); }; } }")
        wp.click("#chatInput")
        wp.keyboard.type("친구 인사! 영빈아 반가워")
        wp.keyboard.press("Enter")
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '친구 인사! 영빈아 반가워')", timeout=4000)
        page.wait_for_timeout(300)
        d_chat = page.evaluate("() => ({last: G.chat.slice(-1)[0], list: document.getElementById('chatList').innerText, sfx: window.__sfx.slice()})")
        print("   친구→영빈 채팅 수신:", d_chat["last"], "sfx chat:", d_chat["sfx"].count("chat"))
        assert d_chat["last"]["n"] == "친구" and d_chat["last"]["m"] == "친구 인사! 영빈아 반가워", d_chat["last"]
        assert "친구 인사! 영빈아 반가워" in d_chat["list"]
        assert "chat" in d_chat["sfx"], ("채팅 수신 시 SFX.play('chat')", d_chat["sfx"][-5:])
        page.click("#chatInput")
        page.keyboard.type("친구야 안녕 ㅋㅋ")
        page.keyboard.press("Enter")
        wp.wait_for_function("() => (G.chat || []).some(m => m.m === '친구야 안녕 ㅋㅋ')", timeout=4000)
        wp.wait_for_timeout(300)
        assert "친구야 안녕 ㅋㅋ" in wp.inner_text("#chatList"), "영빈→친구 채팅 수신"
        assert wp.evaluate("() => G.chat.slice(-1)[0].n") == "영빈"
        shot(page, "26_chat_desktop")
        cmd(wp, {"t": "grant", "m": 9000}); wp.wait_for_timeout(250)
        # 친구: 3섹터(하단 가로)에 3기
        place_in_sector(wp, ["torrasque", "archon", "marine"], sectors=(3,))
        wp.wait_for_timeout(450)
        friend_before = wp.evaluate("() => ({un: G.me.units.length, sec: G.me.sec, cap: G.me.seccap})")
        wp.click("#btnStart")
        wp.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        wp.wait_for_timeout(1200)
        friend_state = wp.evaluate("() => ({i: G.me.i, n: G.me.n, un: G.me.units.length, mo: G.me.monsters.length, wa: G.waveActive})")
        print("   친구 구역:", friend_state, friend_before)

        page.wait_for_timeout(700)
        page.wait_for_selector("#onlineList [data-wid]", timeout=5000)
        chip = page.evaluate("""() => [...document.querySelectorAll('#onlineList [data-wid]')].map(n => [n.getAttribute('data-wid'), n.getAttribute('data-wn'), n.innerText])""")
        print("   접속자 칩:", chip)
        assert any(c[1] == "친구" and c[0] == friend_state["i"] for c in chip), chip
        page.click('#onlineList [data-wn="친구"]')
        page.wait_for_function("() => G.watch && G.specMe", timeout=8000)
        page.wait_for_timeout(1300)
        sp = page.evaluate("""() => ({
            watch: G.watch, specStage: G.specStage, specLabel: G.specLabel,
            un: (G.specMe.units || []).length, mo: (G.specMe.monsters || []).length, l: G.specMe.l, n: G.specMe.n,
            sec: G.specMe.sec, secCap: G.specMe.seccap,
            bar: !document.getElementById('specBar').classList.contains('hidden'),
            barTxt: document.getElementById('specText').innerText, back: document.getElementById('specBack').innerText,
            miniZone: document.getElementById('miniZone').innerText,
            ownUn: (G.me.units || []).length,
        })""")
        print("   관전 상태:", sp)
        assert sp["watch"]["n"] == "친구" and sp["n"] == "친구" and sp["un"] == friend_state["un"], sp
        assert sp["sec"] == friend_before["sec"], ("관전 구역 섹터 현황", sp["sec"], friend_before["sec"])
        assert sp["bar"] and "관전 중" in sp["barTxt"] and "친구" in sp["barTxt"] and "내 구역으로 돌아가기" in sp["back"], sp
        assert sp["miniZone"] and "친구" in sp["miniZone"], sp
        # 관전 중 내 조작 잠금
        cmd(page, {"t": "summon", "k": "marine", "x": 9, "y": 12})
        page.wait_for_timeout(500)
        assert "관전" in page.inner_text("#toasts"), page.inner_text("#toasts")
        assert page.evaluate("() => (G.me.units || []).length") == sp["ownUn"], "관전 중 내 유닛이 바뀌면 안 됨"
        # 관전 화면 미니맵에 상대 유닛/적 표시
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
        # 친구가 유닛을 추가하면 관전 화면에도 실시간 반영 (3섹터에 추가)
        place_in_sector(wp, ["zealot"], sectors=(3,))
        page.wait_for_timeout(900)
        assert page.evaluate("() => (G.specMe.units || []).length") >= friend_state["un"] + 1, "관전 중 상대 유닛 실시간 반영"
        page.click("#specBack")
        page.wait_for_function("() => !G.watch && !G.specMe", timeout=6000)
        page.wait_for_timeout(700)
        assert page.evaluate("() => document.getElementById('specBar').classList.contains('hidden')")
        assert page.evaluate("() => document.getElementById('miniZone').innerText") == "내 구역"
        assert page.evaluate("() => (G.me.units || []).length") == sp["ownUn"]
        wctx.close()

        # ==================================================== 중앙선 행군 · 사각 소용돌이 4섹터 방향 (유닛 없는 새 판)
        cctx = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        wp = cctx.new_page()
        hook(wp, "centerline")
        wp.goto(BASE + "/?nick=행군", wait_until="load")
        wp.wait_for_timeout(1000)
        join(wp, "행군")
        wp.wait_for_function("() => ART.animsReady()", timeout=20000)
        wp.click("#btnStart")
        wp.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        metrics = {"top_n": 0, "top_spread": 0.0, "top_maxOff": 0.0, "right_n": 0, "right_maxOff": 0.0,
                   "bottom_n": 0, "bottom_maxOff": 0.0, "left_n": 0, "left_maxOff": 0.0,
                   "inner_n": 0, "inner_maxOff": 0.0, "leftMove": 0, "rightMove": 0, "bad": 0}
        t_end = time.time() + 80.0
        while time.time() < t_end:
            m = wp.evaluate("""() => {
                const ms = (G.me.monsters || []);
                const top = ms.filter(q => q.y < 5.0 && q.x > 2.5 && q.x < 31.5);          // 1섹터 상단 가로 (중심 y=2.5)
                const right = ms.filter(q => q.x > 33.0 && q.y > 5.5 && q.y < 17.5);        // 2섹터 오른쪽 세로 (중심 x=35.5)
                const bottom = ms.filter(q => q.y > 18.0 && q.x > 5.5 && q.x < 32.5);       // 3섹터 하단 가로 (중심 y=20.5)
                const left = ms.filter(q => q.x < 5.0 && q.y > 14.5 && q.y < 17.5);         // 4섹터 왼쪽 세로 (중심 x=2.5)
                const inner = ms.filter(q => q.y > 9.0 && q.y < 14.0 && q.x > 5.5 && q.x < 13.5);  // 4섹터 안쪽 통로 (중심 y=11.5)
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
                    top: top.map(q => q.y), right: right.map(q => q.x), bottom: bottom.map(q => q.y),
                    left: left.map(q => q.x), inner: inner.map(q => q.y),
                    leftMove: mov.filter(q => q.vx < 0).length, rightMove: mov.filter(q => q.vx > 0).length, bad,
                    onTrack: ms.every(q => G.walkable[Math.floor(q.y)][Math.floor(q.x)]),
                };
            }""")
            assert m["onTrack"], "모든 적은 전장 바닥 위"
            def upd(key_n, key_off, arr, center):
                if len(arr) >= 4:
                    metrics[key_n] = max(metrics[key_n], len(arr))
                    metrics[key_off] = max(metrics[key_off], max(abs(v - center) for v in arr))
            upd("top_n", "top_maxOff", m["top"], 2.5)
            upd("right_n", "right_maxOff", m["right"], 35.5)
            upd("bottom_n", "bottom_maxOff", m["bottom"], 20.5)
            upd("left_n", "left_maxOff", m["left"], 2.5)
            upd("inner_n", "inner_maxOff", m["inner"], 11.5)
            if len(m["top"]) >= 3:
                metrics["top_spread"] = max(metrics["top_spread"], max(m["top"]) - min(m["top"]))
            metrics["leftMove"] += m["leftMove"]
            metrics["rightMove"] += m["rightMove"]
            metrics["bad"] += m["bad"]
            if (metrics["top_n"] >= 4 and metrics["top_spread"] >= 2.2 and metrics["leftMove"] >= 15
                    and metrics["rightMove"] >= 15 and metrics["bad"] == 0 and metrics["bottom_n"] >= 4
                    and metrics["left_n"] >= 4 and metrics["inner_n"] >= 4 and metrics["right_n"] >= 4):
                break
            wp.wait_for_timeout(160)
        print("   사각 소용돌이 행군:", metrics)
        assert metrics["top_n"] >= 4 and metrics["top_spread"] >= 2.2, metrics
        assert metrics["top_maxOff"] <= 1.95, ("1섹터 중앙선 이탈", metrics)
        assert metrics["right_n"] >= 4 and metrics["right_maxOff"] <= 1.95, ("2섹터 오른쪽 세로", metrics)
        assert metrics["bottom_n"] >= 4 and metrics["bottom_maxOff"] <= 1.95, ("3섹터 하단 가로", metrics)
        assert metrics["left_n"] >= 4 and metrics["left_maxOff"] <= 1.95, ("4섹터 왼쪽 세로", metrics)
        assert metrics["inner_n"] >= 4 and metrics["inner_maxOff"] <= 1.95, ("4섹터 안쪽 통로", metrics)
        assert metrics["leftMove"] >= 15 and metrics["rightMove"] >= 15, ("좌우 이동 표본 부족", metrics)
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
        # 회전(90도) 상태에서도 상단 💬 채팅 토글 → 드로어 열기/닫기
        mbtn = m.evaluate("() => { const b = document.getElementById('btnChat'); return { disp: getComputedStyle(b).display, open: document.getElementById('chatPanel').classList.contains('open'), panelDisp: getComputedStyle(document.getElementById('chatPanel')).display }; }")
        assert mbtn["disp"] != "none" and not mbtn["open"] and mbtn["panelDisp"] == "none", mbtn
        tap_el(m, "#btnChat"); m.wait_for_timeout(400)
        mrot = m.evaluate("() => ({ open: document.getElementById('chatPanel').classList.contains('open'), disp: getComputedStyle(document.getElementById('chatPanel')).display, layout: View.layoutOffset(document.getElementById('chatPanel')), w: document.getElementById('chatPanel').offsetWidth, h: document.getElementById('chatPanel').offsetHeight })")
        print("   회전 모드 채팅 드로어:", mrot)
        assert mrot["open"] and mrot["disp"] != "none" and mrot["w"] >= 240 and mrot["h"] >= 200, mrot
        tap_el(m, "#chatClose"); m.wait_for_timeout(300)
        assert not m.evaluate("() => document.getElementById('chatPanel').classList.contains('open')")
        mfit = fit_metrics(m)
        print("   fitView(모바일 회전/가로):", mfit)
        assert mfit["a"][0] >= -2 and mfit["a"][1] >= mfit["hudB"] - 2, ("회전 화면: 맵이 HUD 에 가리지 않음", mfit)
        assert mfit["b"][0] <= mfit["ow"] + 2 and mfit["b"][1] <= mfit["oh"] + 2, ("회전 화면: 맵 전체가 캔버스 안", mfit)
        assert mfit["tile"] >= 11, ("회전 화면 타일 크기", mfit)
        shot(m, "11_mobile_play_rot", rotate=True)
        # 회전 상태 터치: 유닛 배치 → 탭 선택 → 빈 칸 탭 이동
        cmd(m, {"t": "grant", "m": 3000}); m.wait_for_timeout(350)
        m.evaluate("() => { HUD.setTab('shop'); }")
        m.wait_for_timeout(250)
        m.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        m.wait_for_timeout(300)
        click_tile(m, 16, 11, mobile=True)
        m.wait_for_timeout(700)
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")
        placed = m.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        print("   회전 배치:", placed)
        assert any(p[1] == 16 and p[2] == 11 for p in placed), ("회전 상태 터치 배치 실패", placed)
        click_tile(m, 16, 11, mobile=True); m.wait_for_timeout(350)
        assert "마린" in m.inner_text("#selName"), m.inner_text("#selName")
        click_tile(m, 15, 11, mobile=True); m.wait_for_timeout(600)
        moved = m.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert any(p[1] == 15 and p[2] == 11 for p in moved), ("회전 상태 탭 이동 실패", moved)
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
            const sb = document.getElementById('secBar').getBoundingClientRect();
            const spTxt = document.getElementById('statusPanel').innerText.replace(/\n/g, ' | ');
            return { st: [st.left, st.width, st.height], con: [con.left, con.width, con.height],
                     card: [card.width, card.height], status: [sp.left, sp.top, sp.width, sp.height], spTxt,
                     secBar: [Math.round(sb.width), Math.round(sb.height), Math.round(sb.top)],
                     secTxt: [...document.querySelectorAll('#secBar .secBtn')].map(b => b.innerText.replace(/\n/g, ' ')),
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
        assert lay["tile"] >= 11, ("가로 타일 크기", lay)
        # 우측 레일 폭 슬림화 (화면의 30% 안팎) + fitView: 맵 전체가 상단 HUD 아래 캔버스 안에 들어온다
        assert 230 <= lay["con"][1] <= 272, ("모바일 가로 레일 폭 슬림(240~265)", lay["con"])
        lmf = fit_metrics(l)
        print("   fitView(모바일 가로):", lmf)
        assert lmf["a"][0] >= -2 and lmf["a"][1] >= lmf["hudB"] - 2, ("모바일 가로: 맵이 HUD 아래", lmf)
        assert lmf["b"][0] <= lmf["ow"] + 2 and lmf["b"][1] <= lmf["oh"] + 2, ("모바일 가로: 맵 전체가 캔버스 안", lmf)
        assert lmf["z"] >= lmf["fit"] * 0.80, ("모바일 가로: 전장이 화면에 꽤 크게 채워짐", lmf)
        assert lay["miniHidden"], "모바일 가로에서는 미니맵을 숨긴다 (공간 효율)"
        assert lay["selectAll"] and "전체 선택" in lay["selectAllTxt"], ("전체 선택 버튼", lay)
        assert lay["online"][2] > 120 and lay["online"][3] >= 18, ("상단 접속자 바", lay["online"])
        assert lay["resHud"][2] > 100 and "Round 1" in lay["badge"] and "Final 15" in lay["badge"], (lay["badge"], lay["hud"])
        assert "0/17" in lay["hud"] and "HP 1000" in lay["hud"], lay["hud"]
        assert lay["status"][2] >= 120 and lay["status"][3] >= 60, ("가로 상황판 크기", lay["status"])
        assert "실시간 접속자" in lay["spTxt"] and "가로" in lay["spTxt"], lay["spTxt"]
        assert "TOP 10" not in lay["spTxt"], "모바일 가로 상황판은 접속자만 (TOP10 은 상단 버튼/토글)"
        assert l.evaluate("() => { const b = document.getElementById('btnRank'); return b.getBoundingClientRect().width > 30 && b.getBoundingClientRect().right <= window.innerWidth + 1; }")
        clip = l.evaluate("() => { const sp = document.getElementById('statusPanel'); return sp.scrollWidth <= sp.clientWidth + 2; }")
        assert clip, "가로 상황판 가로 넘침"
        # 모바일 가로에서도 섹터 바 4버튼이 레일에 보인다
        assert len(lay["secTxt"]) == 4 and "1섹터" in lay["secTxt"][0] and "0/5" in lay["secTxt"][0] and lay["secBar"][0] >= 200, lay["secTxt"]
        top = l.evaluate("""() => {
            const r = (id) => { const b = document.getElementById(id).getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; };
            return { speed: r('speedBar'), online: r('onlineBar'), badge: r('stageBadge') };
        }""")
        assert top["speed"][1] <= top["online"][0] + 1 or abs(top["speed"][2] - top["online"][2]) > 10, ("속도바·접속자바 겹침", top)
        assert top["badge"][1] <= top["speed"][0] + 1, ("라운드 배지·속도바 겹침", top)

        # ---- 모바일 가로 실시간 채팅: 상단 💬 토글(새 메시지 배지) → 드로어 열기/닫기 · 전송 ----
        mchat = l.evaluate("""() => {
            const R = (id) => { const b = document.getElementById(id).getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)]; };
            return { btn: R('btnChat'), btnDisp: getComputedStyle(document.getElementById('btnChat')).display,
                     panelDisp: getComputedStyle(document.getElementById('chatPanel')).display,
                     open: document.getElementById('chatPanel').classList.contains('open'),
                     badgeHidden: document.getElementById('chatBadge').classList.contains('hidden'),
                     top: R('topbar') };
        }""")
        print("   모바일 채팅 버튼:", mchat)
        assert mchat["btnDisp"] != "none" and mchat["btn"][2] >= 20 and mchat["btn"][0] + mchat["btn"][2] <= 844
        assert mchat["panelDisp"] == "none" and not mchat["open"], "모바일 가로는 채팅 드로어 기본 닫힘(전장 비가림)"
        # 데스크톱 친구가 메시지 전송 → 닫힌 드로어 위에 새 메시지 배지
        page.fill("#chatInput", "가로 화면 확인 메시지")
        page.click("#chatSend")
        l.wait_for_function("() => (G.chat || []).some(m => m.m === '가로 화면 확인 메시지')", timeout=4000)
        l.wait_for_timeout(300)
        badge = l.evaluate("() => ({unread: G.chatUnread, badge: document.getElementById('chatBadge').innerText, hidden: document.getElementById('chatBadge').classList.contains('hidden'), open: document.getElementById('chatPanel').classList.contains('open')})")
        print("   모바일 새 메시지 배지:", badge)
        assert badge["unread"] >= 1 and not badge["hidden"] and badge["badge"] == str(badge["unread"]), badge
        assert not badge["open"]
        # 💬 토글 탭 → 드로어 열림 · 배지 지움 · 전장(캔버스) 안 일부만 덮음
        tap_el(l, "#btnChat"); l.wait_for_timeout(450)
        opened = l.evaluate("""() => {
            const cp = document.getElementById('chatPanel'); const b = cp.getBoundingClientRect();
            const stg = document.getElementById('stage').getBoundingClientRect();
            return { open: cp.classList.contains('open'), disp: getComputedStyle(cp).display,
                     box: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)],
                     stage: [Math.round(stg.left), Math.round(stg.top), Math.round(stg.width), Math.round(stg.height)],
                     badgeHidden: document.getElementById('chatBadge').classList.contains('hidden'),
                     unread: G.chatUnread, text: document.getElementById('chatList').innerText };
        }""")
        print("   모바일 채팅 드로어 열림:", {k: opened[k] for k in ("open", "disp", "box", "stage", "unread", "badgeHidden")})
        assert opened["open"] and opened["disp"] != "none", opened
        assert opened["box"][0] >= opened["stage"][0] and opened["box"][2] <= opened["stage"][2] - 40, ("드로어가 전장 왼쪽 일부만 덮음", opened)
        assert opened["box"][1] >= opened["stage"][1] - 2 and opened["box"][1] + opened["box"][3] <= opened["stage"][1] + opened["stage"][3] + 2, ("드로어가 전장 세로 안", opened)
        assert opened["badgeHidden"] and opened["unread"] == 0, "열면 배지 지움"
        assert "가로 화면 확인 메시지" in opened["text"]
        shot(l, "27_mobile_chat")
        # 모바일에서 입력칸에 입력 → 전송 버튼 탭 → 데스크톱 영빈 화면에 수신 · 입력 중 단축키 미간섭
        before_m = l.evaluate("() => ({m: G.me.m, bm: G.buildMode, tab: HUD.tab})")
        l.evaluate("() => document.getElementById('chatInput').focus()")
        l.keyboard.type("qwe1 가로에서 전송")
        l.wait_for_timeout(200)
        mid_m = l.evaluate("() => ({m: G.me.m, bm: G.buildMode, tab: HUD.tab, val: document.getElementById('chatInput').value})")
        assert mid_m["val"] == "qwe1 가로에서 전송" and 0 <= mid_m["m"] - before_m["m"] <= 5 and mid_m["bm"] is None and mid_m["tab"] == before_m["tab"], ("모바일 채팅 입력 중 단축키 미간섭", mid_m, before_m)
        l.evaluate("() => { document.getElementById('chatInput').value = '가로에서 전송'; }")
        tap_el(l, "#chatSend"); l.wait_for_timeout(400)
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '가로에서 전송' && m.n === '가로')", timeout=4000)
        page.wait_for_timeout(250)
        assert "가로에서 전송" in page.inner_text("#chatList"), "모바일 전송 → 데스크톱 수신"
        # 모바일 Enter 로도 전송
        l.evaluate("() => document.getElementById('chatInput').focus()")
        l.keyboard.type("가로 Enter 전송")
        l.keyboard.press("Enter")
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '가로 Enter 전송' && m.n === '가로')", timeout=4000)
        # ✕ 닫기 → 드로어 닫힘(전장 복귀)
        tap_el(l, "#chatClose"); l.wait_for_timeout(400)
        closed = l.evaluate("() => ({open: document.getElementById('chatPanel').classList.contains('open'), disp: getComputedStyle(document.getElementById('chatPanel')).display, btnOpen: document.getElementById('btnChat').classList.contains('open')})")
        assert not closed["open"] and closed["disp"] == "none" and not closed["btnOpen"], closed
        # 다시 💬 버튼 → 열림 토글 확인 후 닫기
        tap_el(l, "#btnChat"); l.wait_for_timeout(300)
        assert l.evaluate("() => document.getElementById('chatPanel').classList.contains('open')")
        tap_el(l, "#chatClose"); l.wait_for_timeout(250)

        # ---- 모바일 터치 RTS: 탭 선택 → 탭 이동 / 탭 일점사 / 전체 선택 버튼 / 섹터 버튼 ----
        l.evaluate("() => { Net.send({t:'grant', m:9000}); }")
        l.wait_for_timeout(400)
        # 섹터 버튼(2섹터) 탭 → 선택 변경
        tap_el(l, "#sec3"); l.wait_for_timeout(350)
        assert l.evaluate("() => G.sector") == 3, ("모바일 섹터 버튼 탭", l.evaluate("() => G.sector"))
        l.evaluate("() => HUD.setTab('shop')")
        l.wait_for_timeout(300)
        l.evaluate("() => G.doCommand({k:'summon', key:'torrasque'})")
        l.wait_for_timeout(250)
        click_tile(l, 1, 11, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => G.doCommand({k:'summon', key:'tank'})")
        l.wait_for_timeout(250)
        click_tile(l, 2, 11, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        l.wait_for_timeout(250)
        click_tile(l, 3, 11, mobile=True); l.wait_for_timeout(600)
        l.evaluate("() => { G.buildMode = null; HUD.hint(''); G.sel = null; }")
        lunits = l.evaluate("() => (G.me.units || []).map(u => [u.id, u.key, Math.floor(u.x), Math.floor(u.y), G.smap[Math.floor(u.y)][Math.floor(u.x)]])")
        print("   가로 배치:", lunits)
        assert len(lunits) == 3 and all(u[4] == 3 for u in lunits), lunits
        assert "3/5" in l.inner_text("#sec3"), l.inner_text("#sec3")
        # 1) 유닛 탭 선택
        click_tile(l, 1, 11, mobile=True); l.wait_for_timeout(350)
        assert "토라스크" in l.inner_text("#selName"), l.inner_text("#selName")
        # 2) 빈 전장 칸 탭 → 즉시 이동
        click_tile(l, 1, 10, mobile=True); l.wait_for_timeout(650)
        after_move = l.evaluate("() => (G.me.units || []).map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert any(p[1] == 1 and p[2] == 10 for p in after_move), ("모바일 탭 이동 실패", after_move)
        # 3) 전체 선택 버튼 → 3기 모두 선택
        tap_el(l, "#btnSelectAll"); l.wait_for_timeout(400)
        sel_all = l.evaluate("() => G.sel")
        print("   전체 선택:", sel_all)
        assert sel_all and len(sel_all["ids"]) == 3, ("전체 선택 버튼 실패", sel_all)
        assert "3기 선택" in l.inner_text("#selName"), l.inner_text("#selName")
        shot(l, "24_mobile_select_all")
        # 4) 다중 선택 상태에서 빈 칸 탭 → 일괄 이동 (같은 3섹터)
        click_tile(l, 2, 10, mobile=True); l.wait_for_timeout(700)
        after_move2 = l.evaluate("() => (G.me.units || []).map(u => [Math.floor(u.x), Math.floor(u.y)])")
        assert any(p == [2, 10] for p in after_move2), ("모바일 다중 이동 실패", after_move2)
        tap_el(l, "#btnSelectAll"); l.wait_for_timeout(300)
        assert l.evaluate("() => !G.sel"), "전체 선택 토글 해제 실패"
        # 5) 적 탭 → 일점사 (웨이브 시작 후) — 전체 선택으로 3기 선택
        tap_el(l, "#btnStart")
        l.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        l.wait_for_timeout(3200)
        tap_el(l, "#btnSelectAll"); l.wait_for_timeout(300)
        assert l.evaluate("() => G.sel && (G.sel.ids || []).length === 3"), l.evaluate("() => G.sel")
        focus_ok = False
        for _try in range(4):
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
        tap_el(l, "#btnRank"); l.wait_for_timeout(500)
        shot(l, "23_land_rank")
        assert l.evaluate("() => document.getElementById('rankPanel').classList.contains('open')")
        tap_el(l, "#rankClose"); l.wait_for_timeout(300)

        # ---- 채팅 XSS 방지(textContent) · 클라이언트 최대 50줄 유지 ----
        cmd(l, {"t": "chat", "m": "<img src=x onerror=window.__xss=1>"})
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '<img src=x onerror=window.__xss=1>')", timeout=4000)
        page.wait_for_timeout(300)
        xss = page.evaluate("() => ({ imgs: document.querySelectorAll('#chatList img').length, xss: window.__xss || 0, txt: document.getElementById('chatList').innerText })")
        print("   채팅 XSS 방지:", {k: xss[k] for k in ("imgs", "xss")})
        assert xss["imgs"] == 0 and xss["xss"] == 0, "채팅은 textContent 로만 렌더(img/onerror 미실행)"
        assert "<img src=x onerror=window.__xss=1>" in xss["txt"]
        page.evaluate("""() => {
            const rows = [];
            for (let i = 5000; i < 5060; i++) rows.push([i, 'x', '테스터', 0, '줄 ' + i, 0]);
            applyChat(rows, 5060);
        }""")
        page.wait_for_timeout(450)
        capres = page.evaluate("() => ({ len: G.chat.length, first: G.chat[0].i, last: G.chat[G.chat.length - 1].i, dom: document.getElementById('chatList').children.length })")
        print("   채팅 50줄 유지:", capres)
        assert capres["len"] == 50 and capres["first"] == 5010 and capres["last"] == 5059 and capres["dom"] == 50, capres
        assert page.evaluate("() => G.chat.length <= 50")

        print("== 오류 ==")
        for e in errors[:20]:
            print("  ", e)
        print("총 오류:", len(errors))
        br.close()
    return 1 if errors else 0


def await_land_layout(page):
    """가로 레이아웃(레이아웃 좌표 기준): 맵이 왼쪽, 콘솔(레일)이 오른쪽 / 레일 안에 자원바·섹터바·카드·상황판."""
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
               inRail('cmdCard') && inRail('resBar') && inRail('statusPanel') && inRail('secBar');
    }""")


if __name__ == "__main__":
    sys.exit(main())
