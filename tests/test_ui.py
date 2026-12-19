"""5.0 3구역 개편 — 헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (개인 물량막기 5.0 · 3구역: ⚔️ 방어 전장 / 💠 유닛 선택 비콘 / 🏛️ 업그레이드 건물)
  - 로비(5.0 · 원작 A2.3 hell 23라운드 규칙 안내) → 입장(정비 대기) · 상단 HUD(Round 1 / Final 23 · 킬 · 미네랄 · 인구 0/20 · HP 1000 · 배속) · 구역 배지
  - 3개 구역 전환: 사이드 구역 탭(⚔️/💠/🏛️) · 키보드 1/2/3 · Tab · 미니맵 3패널 클릭 → 카메라 즉시 전환
  - 미니맵: ⚔️ 방어 전장(아군/적/코어) · 💠 유닛 선택 1|2·3|4(선택 상태 ✓/▶) · 🏛️ 업그레이드 건물 4동
  - 💠 유닛 선택 구역: 1|2/3|4 초록 패드 + 파란 비콘 16개(구역별 4세트 × 5기) · 1→2→3→4 순서 강제 · 중복/순서 위반 거부
  - 비콘 클릭(캔버스) / 커맨드 카드 세트 클릭으로 4회 편성 → 20기·섹터 5/5/5/5 배치 · 편성 완료 후 5번째 선택 거부
  - 🏛️ 업그레이드 건물 구역: 건물 4동(테란 아머리·에볼루션 챔버·사이언스 퍼실리티·프로토스 코어·파일런) 클릭 → 커맨드 카드 2종 업글 + 뒤로
  - 전투 보상 자원으로 업글 구매(비용 차감·레벨 상승) · 상점 소환 없음
  - 🎲 정비 시간 추가 뽑기(도박): Round 1 돌파 후~다음 라운드 시작 전 · 라운드 돌파마다 선택권 적립(1장 우선 사용, 없으면 미네랄 120) ·
       섹터 선택(비콘/🎯 대상 카드/구역 칩) · 인구 부족 안내 → 인구수 확장(+5) → 추가 뽑기 성공 · 전투 중 거부
  - ⚔️ 방어 전장: PC RTS 드래그 박스 선택 · 우클릭 이동 · 적 우클릭 일점사 · 전체 선택 · 배속 1x/2x/3x
  - Round 1 시작 → 통로 행군·교전·돌파(보상) → 새로고침 후 이어하기(v9 · 편성/유닛/업글 복원)
  - 실시간 기능 4종: ① 실시간 채팅(PC 하단 콘솔 · Enter 전송 · 단축키 가드 · 모바일 💬 드로어) ② TOP 10 랭킹·돌파 공지
    ③ 실시간 접속자 리스트(상단·상황판) ④ 실시간 관전(닉네임 클릭 → 친구 구역 · 조작 잠금 · 복귀)
  - 스타1 감성 BGM 토글/음소거
  - 모바일 가로 844×390: 레일 구역 탭 · 비콘 탭 선택 · 건물 탭 업글 · 💬 채팅 드로어 · 전체 선택
  - 모바일 세로 90도 회전 폴백 · JS 오류 0 · 스크린샷 생성
"""
import os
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
        next: G.next, watch: G.watch, zone: G.zone, bld: G.bld, sector: G.sector, gachaSec: G.gachaSec,
        gachaCost: HUD.GACHA_COST,
        sel: G.sel, hoverSel: G.hoverSel, hoverBld: G.hoverBld,
        cards: HUD.cardModel(G).map(c => c.label),
        sets: (G.sets || []).map(a => a.map(s => s.n)),
        blds: (G.blds || []).map(b => b.n),
        me: G.me && {i: G.me.i, n: G.me.n, m: G.me.m, l: G.me.l, lm: G.me.lm, k: G.me.k, tk: G.me.tk || 0,
                     un: (G.me.units || []).length, mo: (G.me.monsters || []).length,
                     wp: G.me.wp, ar: G.me.ar, ad: G.me.ad, cr: G.me.cr, vit: G.me.vit, spx: G.me.spx, bf: G.me.bf,
                     supl: G.me.supl, sup: G.me.sup, supm: G.me.supm, sp: G.me.sp, blk: G.me.blk, pc: G.me.pc,
                     bw: G.me.bw, al: G.me.al, rem: G.me.rem, pk: G.me.pk, pkx: G.me.pkx,
                     sec: G.me.sec || [0, 0, 0, 0], seccap: G.me.seccap || 5},
        units: G.me ? (G.me.units || []).map(u => [u.id, u.key, u.x, u.y, u.focus || 0,
                       G.smap ? G.smap[Math.floor(u.y)][Math.floor(u.x)] : 0]) : [],
        lb: (G.lb || []).length, ann: (G.ann || []).length, online: (G.online || []).length,
        tab: HUD.tab, view: View.state(), cam: [Math.round(Renderer.camX), Math.round(Renderer.camY), Math.round(Renderer.zoom() * 1000) / 1000],
        errs: window.__errors
    })""")


def client_xy_world(page, tx, ty):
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
    page.wait_for_timeout(240)


def right_click_world(page, tx, ty):
    p = client_xy_world(page, tx, ty)
    page.mouse.move(p["x"], p["y"])
    page.mouse.down(button="right")
    page.mouse.up(button="right")
    page.wait_for_timeout(320)


def beacon_client_xy(page, sec, seti):
    return page.evaluate("""([sec, seti]) => {
        const bp = beaconPos(sec, seti);
        const s = Renderer.worldToScreen(bp.x, bp.y + 6);
        const cv = document.getElementById('game');
        const o = View.layoutOffset(cv);
        return View.layoutToClient(o.x + s.x, o.y + s.y);
    }""", [sec, seti])


def click_beacon(page, sec, seti, mobile=False):
    p = beacon_client_xy(page, sec, seti)
    if mobile:
        page.touchscreen.tap(p["x"], p["y"])
    else:
        page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(520)


def click_bld(page, idx, mobile=False):
    p = page.evaluate("""(idx) => {
        const bp = bldPos(idx);
        const s = Renderer.worldToScreen(bp.x, bp.y + 6);
        const cv = document.getElementById('game');
        const o = View.layoutOffset(cv);
        return View.layoutToClient(o.x + s.x, o.y + s.y);
    }""", idx)
    if mobile:
        page.touchscreen.tap(p["x"], p["y"])
    else:
        page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(450)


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
    page.wait_for_timeout(500)


def cmd(page, obj):
    page.evaluate("o => Net.send(o)", obj)


def zone_btn(page, z):
    return page.locator(f'#cmdTabs .ctab[data-zone="{z}"]')


def switch_zone(page, z):
    r = page.evaluate("""(z) => { const b = document.querySelector('#cmdTabs .ctab[data-zone="' + z + '"]').getBoundingClientRect();
        return [b.left + b.width / 2, b.top + b.height / 2]; }""", z)
    page.mouse.click(r[0], r[1])
    page.wait_for_timeout(520)


def card_click(page, idx):
    page.evaluate("(i) => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[i]; if (b) b.click(); }", idx)
    page.wait_for_timeout(480)


def form_bar_text(page):
    return page.evaluate("""() => [1,2,3,4].map(i => {
        const b = document.getElementById('fm' + i);
        return { id: b.id, b: b.querySelector('b').textContent, i: b.querySelector('i').textContent,
                 on: b.classList.contains('on'), done: b.classList.contains('done'), locked: b.classList.contains('locked') };
    })""")


def wait_wave_end(page, timeout=90000):
    page.wait_for_function("() => (G.rdy && !G.waveActive && G.stage >= 1) || G.phase === 'over'", timeout=timeout)
    page.wait_for_timeout(400)


def main():
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBDIR
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu", "--mute-audio"], env=env)

        # ============================================================ 데스크톱 1440×900
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        hook(page, "desktop")
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        page.goto(BASE + "/?nick=영빈", wait_until="load")
        page.wait_for_timeout(1200)
        shot(page, "01_lobby")
        print("1) 로비")
        assert "물량막기 5.0" in page.title(), page.title()
        assert "3구역" in page.inner_text(".logoSub") and "MASS DEFENSE" in page.inner_text(".logoSub")
        lobby = page.inner_text(".lobbyHelp")
        for kw in ("3구역", "1|2 / 3|4", "1구역 → 2구역 → 3구역 → 4구역", "상점 소환 없음",
                   "🎲 추가 뽑기 · 선택권 1장", "인구수 확장", "11,680기+", "A2.3 hell", "23라운드",
                   "업그레이드 건물", "전투 보상", "Round 1 ~ Final 23", "실시간 채팅", "TOP 10", "실시간 관전"):
            assert kw in lobby, ("로비 안내 누락", kw)

        # ---- 입장 ----
        join(page, "영빈")
        page.wait_for_function("() => ART.spritesReady()", timeout=12000)
        page.wait_for_function("() => ART.bldSpritesReady()", timeout=12000)
        assert page.evaluate("() => ART.hasBuildingSprite(0) && ART.hasBuildingSprite(1) && ART.hasBuildingSprite(2) && ART.hasBuildingSprite(3)")
        page.wait_for_function("() => ART.animsReady()", timeout=25000)
        st = state(page)
        print("2) 입장:", {k: st[k] for k in ("phase", "zone", "bld", "cards")}, st["me"])
        assert st["phase"] == "play" and st["stage"] == 1 and st["label"] == "Round 1"
        assert st["rdy"] == 1 and st["wa"] == 0, "첫 시작은 수동 시작(정비 대기)"
        assert st["zone"] == "battle" and st["bld"] == -1
        assert st["me"]["pk"] == [-1, -1, -1, -1] and st["me"]["pkx"] == 1
        assert st["me"]["m"] == 0 and st["me"]["sup"] == 0 and st["me"]["supm"] == 20 and st["me"]["l"] == 1000
        assert st["sets"] == [
            ["화염 방화 소대", "질럿 선봉대", "히드라 사격대", "벌쳐 기동대"],
            ["드라군 방진", "기계화 소대", "다크 기습조", "뮤탈 폭격대"],
            ["러커 매복조", "시즈 포격대", "리버 포격대", "아콘 광역대"],
            ["스톰 성소", "울트라 수호대", "지휘관 결전조", "함대 수호대"]], st["sets"]
        assert st["blds"] == ["테란 아머리", "에볼루션 챔버", "사이언스 퍼실리티", "프로토스 코어·파일런"], st["blds"]
        assert st["cards"] == ["비콘 선택", "재배치", "강제정리", "자동진행"], st["cards"]
        # 상단 HUD · 구역 탭 · 편성 바 · 미니맵
        hud = page.evaluate("""() => ({
            badge: document.getElementById('stageBadge').innerText.replace(/\\n/g, ' '),
            zoneNow: document.getElementById('zoneNow').textContent,
            tabs: [...document.querySelectorAll('#cmdTabs .ctab')].map(b => [b.dataset.zone, b.textContent.trim(), b.classList.contains('on')]),
            form: [1,2,3,4].map(i => document.getElementById('fm' + i).innerText.replace(/\\n/g, ' ')),
            hudForm: document.getElementById('hudForm').textContent,
            topSup: document.getElementById('topSup').textContent, topLife: document.getElementById('topLife').textContent,
            hudRem: document.getElementById('hudRem').textContent, spd: [document.getElementById('spd1').classList.contains('on'),
                document.getElementById('spd2').classList.contains('on'), document.getElementById('spd3').classList.contains('on')],
            startVisible: !document.getElementById('btnStart').classList.contains('hidden'),
            mini: [document.getElementById('minimap').width, document.getElementById('minimap').height],
            miniZone: document.getElementById('miniZone').textContent,
            online: document.getElementById('onlineCount').textContent, spOnline: document.getElementById('spOnlineCount').textContent,
            chatVisible: HUD.chatVisible(), bgm: SFX.bgm(), bgmOn: document.getElementById('btnBgm').classList.contains('on'),
            panels: Object.keys(MINI_PANELS).sort()
        })""")
        print("   HUD:", hud)
        assert "Round 1" in hud["badge"] and "Final 23" in hud["badge"]
        assert hud["zoneNow"] == "⚔️ 방어 전장"
        assert hud["tabs"] == [["battle", "⚔️ 방어 전장", True], ["select", "💠 유닛 선택", False], ["upgrade", "🏛️ 업그레이드", False]], hud["tabs"]
        assert hud["form"] == ["1구역 비콘 선택!", "2구역 미선택", "3구역 미선택", "4구역 미선택"], hud["form"]
        assert hud["hudForm"] == "0/4" and hud["topSup"] == "0/20" and hud["topLife"] == "HP 1000"
        assert hud["spd"] == [True, False, False] and hud["startVisible"] is True
        assert hud["mini"] == [380, 250] and hud["panels"] == ["battle", "select", "upgrade"]
        assert hud["chatVisible"] is True and hud["bgm"] is True and hud["bgmOn"] is True
        assert int(hud["online"]) >= 1 and int(hud["spOnline"]) >= 1
        assert st["view"]["land"] is False and st["view"]["phone"] is False and st["view"]["rotated"] is False
        # 배틀 카메라: 방어 구역(38×24) 중앙에 맞춤
        bz = page.evaluate("""() => { const cv = document.getElementById('game');
            const o = View.layoutOffset(cv), a = Renderer.worldToScreen(0, 0), b = Renderer.worldToScreen(MAP.ZW, MAP.ZH);
            return { ow: cv.offsetWidth, oh: cv.offsetHeight, ox: o.x, oy: o.y, ax: o.x + a.x, ay: o.y + a.y, bx: o.x + b.x, by: o.y + b.y,
                     cam: [Renderer.camX, Renderer.camY], zone: Renderer.zone }; }""")
        print("   battle view:", {k: round(v, 1) if isinstance(v, float) else v for k, v in bz.items()})
        assert bz["zone"] == "battle"
        assert abs((bz["ax"] + bz["bx"]) / 2 - (bz["ox"] + bz["ow"] / 2)) < 3, "전투 구역 가로 중앙 정렬"
        assert bz["ax"] > bz["ox"] - 2 and bz["bx"] < bz["ox"] + bz["ow"] + 2, "전투 구역이 캔버스 안에 들어옴"
        assert bz["ay"] > bz["oy"] + 30, "상단 HUD 아래에 배치"
        page.wait_for_timeout(2600)      # 입장 배너가 사라진 깔끔한 화면
        shot(page, "02_battle_zone")

        # ---- 3구역 전환: 사이드 탭 · 키보드 · Tab · 미니맵 패널 클릭 ----
        print("3) 3구역 전환")
        switch_zone(page, "select")
        st = state(page)
        assert st["zone"] == "select" and st["tab"] == "select"
        assert page.evaluate("() => document.getElementById('zoneNow').textContent") == "💠 유닛 선택"
        assert page.evaluate("() => document.getElementById('btnStart').classList.contains('hidden')"), "전장 밖에서는 시작 버튼 숨김"
        assert page.evaluate("() => document.getElementById('nextWave').classList.contains('hidden')")
        sel_cam = st["cam"]
        assert abs(sel_cam[0] - (57 + 12) * 32) < 2, sel_cam       # 선택 구역 중앙 (57..81 타일)
        assert 16 == page.evaluate("() => { let n = 0; for (let s = 1; s <= 4; s++) for (let j = 0; j < 4; j++) { const bp = beaconPos(s, j); if (Renderer.zoneAtWorld(bp.x, bp.y) === 'select') n++; } return n; }")
        shot(page, "03_select_zone")
        # 키보드 3 → 업그레이드, 1 → 방어, Tab → 다음 구역
        page.keyboard.press("3"); page.wait_for_timeout(420)
        assert state(page)["zone"] == "upgrade"
        up_cam = state(page)["cam"]
        assert abs(up_cam[0] - (42 + 6) * 32) < 2, up_cam       # 업그레이드 구역 중앙 (42..54 타일)
        page.keyboard.press("1"); page.wait_for_timeout(420)
        assert state(page)["zone"] == "battle"
        page.keyboard.press("Tab"); page.wait_for_timeout(420)
        assert state(page)["zone"] == "select"
        # 미니맵 패널 클릭: upgrade → battle → select
        for z, panel in (("upgrade", "upgrade"), ("battle", "battle"), ("select", "select")):
            p = page.evaluate("""(panel) => { const mc = document.getElementById('minimap'); const r = mc.getBoundingClientRect();
                const P = MINI_PANELS[panel]; const sx = r.width / mc.width, sy = r.height / mc.height;
                return [r.left + (P.x + P.w / 2) * sx, r.top + (P.y + P.h / 2) * sy]; }""", panel)
            page.mouse.click(p[0], p[1])
            page.wait_for_timeout(420)
            assert state(page)["zone"] == z, (z, state(page)["zone"])
        shot(page, "04_minimap_select")

        # ---- 💠 유닛 선택: 순서 위반 거부 → 1구역 비콘 클릭 → 2·3·4구역 카드 선택 ----
        print("4) 유닛 선택 비콘 4회 편성")
        click_beacon(page, 2, 0)       # 1구역 전에 2구역 비콘 → 거부
        st = state(page)
        assert st["me"]["pk"] == [-1, -1, -1, -1] and st["me"]["un"] == 0, st["me"]["pk"]
        toast_txt = page.inner_text("#toasts")
        assert "1구역" in toast_txt and "순서" in toast_txt, toast_txt
        # 1구역 세트 1 (질럿 선봉대) 비콘 클릭
        click_beacon(page, 1, 1)
        page.wait_for_function("() => G.me.pk[0] === 1 && G.me.units.length === 5", timeout=5000)
        st = state(page)
        assert st["me"]["pk"] == [1, -1, -1, -1] and st["me"]["pkx"] == 2
        assert st["me"]["sec"] == [5, 0, 0, 0], st["me"]["sec"]
        assert all(u[5] == 1 for u in st["units"]), "1구역 섹터(1)에 배치"
        keys1 = sorted(u[1] for u in st["units"])
        assert keys1 == ["dragoon", "dragoon", "zealot", "zealot", "zealot"], keys1
        fb = form_bar_text(page)
        assert fb[0]["done"] and "질럿 선봉대" in fb[0]["i"] and fb[1]["on"] and not fb[1]["done"], fb
        assert state(page)["cards"] == ["드라군 방진", "기계화 소대", "다크 기습조", "뮤탈 폭격대"]
        assert page.inner_text("#hudForm") == "1/4"
        shot(page, "05_select_pick1")
        # 중복: 이미 고른 1구역 비콘 다시 클릭 → 거부 (이미 선택)
        click_beacon(page, 1, 0)
        st = state(page)
        assert st["me"]["pk"] == [1, -1, -1, -1] and st["me"]["un"] == 5
        assert "이미 선택" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 2·3·4구역은 커맨드 카드 세트 클릭으로: 2구역=기계화 소대(1), 3구역=시즈 포격대(1), 4구역=스톰 성소(0)
        card_click(page, 1)
        page.wait_for_function("() => G.me.pk[1] === 1 && G.me.units.length === 10", timeout=5000)
        assert state(page)["me"]["sec"] == [5, 5, 0, 0]
        shot(page, "06_select_pick2")
        card_click(page, 1)
        page.wait_for_function("() => G.me.pk[2] === 1 && G.me.units.length === 15", timeout=5000)
        card_click(page, 0)
        page.wait_for_function("() => G.me.pk[3] === 0 && G.me.units.length === 20", timeout=5000)
        st = state(page)
        assert st["me"]["pk"] == [1, 1, 1, 0] and st["me"]["pkx"] == 0
        assert st["me"]["sec"] == [5, 5, 5, 5] and st["me"]["sup"] == 20 and st["me"]["supm"] == 20
        # 편성 완료(4/4) → 💠 유닛 선택 구역 커맨드 카드가 추가 뽑기(🎲 추가 뽑기 · 120미네랄) + 대상 섹터 카드로 바뀐다
        assert st["cards"] == ["🎲 추가 뽑기", "🎯 대상: 1구역"], st["cards"]
        assert page.evaluate("() => HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].querySelector('.cost').textContent") == "120미네랄"
        fb = form_bar_text(page)
        assert all(c["done"] for c in fb) and fb[3]["i"].startswith("✓ 스톰 성소"), fb
        assert fb[0]["i"].startswith("🎲") and state(page)["gachaSec"] == 1, fb[0]
        assert page.inner_text("#hudForm") == "4/4"
        assert "편성 완료" in page.inner_text("#banner")
        shot(page, "07_formation_done")
        # 섹터 선택: 2구역 비콘 클릭 → 추가 뽑기 대상 2구역 · 🎯 대상 카드 클릭 → 3구역 순환 · 1구역 비콘 → 1구역
        click_beacon(page, 2, 0)
        assert state(page)["gachaSec"] == 2 and state(page)["me"]["un"] == 20
        assert "추가 뽑기 대상: 2구역" in page.inner_text("#toasts"), page.inner_text("#toasts")
        shot(page, "07b_gacha_sector_select")
        card_click(page, 1)
        assert state(page)["gachaSec"] == 3
        assert state(page)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 3구역"], state(page)["cards"]
        click_beacon(page, 1, 0)
        assert state(page)["gachaSec"] == 1 and state(page)["me"]["un"] == 20
        page.wait_for_timeout(2600)      # 배너·토스트가 사라진 뒤 업그레이드 구역으로

        # ---- 🏛️ 업그레이드 건물 구역 ----
        print("5) 업그레이드 건물 구역")
        switch_zone(page, "upgrade")
        st = state(page)
        assert st["zone"] == "upgrade" and st["bld"] == -1
        assert st["cards"] == ["테란 아머리", "에볼루션 챔버", "사이언스 퍼실리티", "프로토스 코어·파일런"], st["cards"]
        shot(page, "08_upgrade_zone")
        # 자원 0 → 업글 버튼 비활성, 구매 거부
        click_bld(page, 0)
        st = state(page)
        assert st["bld"] == 0 and st["cards"] == ["공격력", "화력", "← 건물 목록"], st["cards"]
        assert page.evaluate("() => HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].classList.contains('off')")
        card_click(page, 0)        # 자원 0 → 서버 거부(오류 토스트)
        page.wait_for_timeout(350)
        assert state(page)["me"]["wp"] == 0 and "부족" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 전투 보상 자원 지급(디버그) → 업글 구매
        cmd(page, {"t": "grant", "m": 3000})
        page.wait_for_timeout(450)
        assert state(page)["me"]["m"] == 3000
        card_click(page, 0)        # 공격력 Lv.1 (120)
        page.wait_for_function("() => G.me.wp === 1", timeout=4000)
        st = state(page)
        assert st["me"]["m"] == 2880 and st["me"]["wp"] == 1
        card_click(page, 1)        # 화력 Lv.1 (140)
        page.wait_for_function("() => G.me.cr === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2740
        shot(page, "09_upgrade_bought")
        # 뒤로 → 다른 건물(사이언스 퍼실리티) → 공속·특수
        card_click(page, 2)
        assert state(page)["bld"] == -1
        card_click(page, 2)        # 3번째 건물 = 사이언스 퍼실리티
        st = state(page)
        assert st["bld"] == 2 and st["cards"] == ["공속", "특수", "← 건물 목록"], st["cards"]
        card_click(page, 1)        # 특수 Lv.1 (150)
        page.wait_for_function("() => G.me.spx === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2590
        # 건물 클릭으로도 선택: 에볼루션 챔버(1) → 방어력·체력
        click_bld(page, 1)
        st = state(page)
        assert st["bld"] == 1 and st["cards"] == ["방어력", "체력", "← 건물 목록"], st["cards"]
        card_click(page, 1)        # 체력 Lv.1 (120)
        page.wait_for_function("() => G.me.vit === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2470
        # 프로토스 코어·파일런(3) → 인구수 확장 (20→25) · 보급 버프
        click_bld(page, 3)
        st = state(page)
        assert st["bld"] == 3 and st["cards"] == ["인구수 확장", "보급 버프", "← 건물 목록"], st["cards"]
        card_click(page, 0)
        page.wait_for_function("() => G.me.supl === 1 && G.me.supm === 25", timeout=4000)
        assert state(page)["me"]["m"] == 2320
        card_click(page, 1)        # 보급 버프 Lv.1 (130)
        page.wait_for_function("() => G.me.bf === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2190
        shot(page, "10_upgrade_all_buildings")

        # ---- ⚔️ 방어 전장: RTS 조작 ----
        print("6) 방어 전장 RTS 조작")
        switch_zone(page, "battle")
        st = state(page)
        assert st["zone"] == "battle" and st["cards"] == ["재배치", "강제정리", "자동진행", "🎲 추가 뽑기"], st["cards"]
        assert page.evaluate("() => !document.getElementById('btnStart').classList.contains('hidden')")
        # 전체 선택 (PC 단축키 A — 모바일은 #btnSelectAll 버튼)
        page.keyboard.press("a"); page.wait_for_timeout(300)
        assert len(state(page)["sel"]["ids"]) == 20
        page.screenshot(path=os.path.join(SHOT, "11_all_selected.png"))
        page.keyboard.press("a"); page.wait_for_timeout(250)
        assert state(page)["sel"] is None
        # 좌드래그 박스 선택: 1구역(오른쪽 위 x 33..37, y 0..4)
        a = client_xy_world(page, 33.0, 0.0); b = client_xy_world(page, 38.0, 5.0)
        page.mouse.move(a["x"], a["y"]); page.mouse.down()
        page.mouse.move((a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2, steps=4)
        page.mouse.move(b["x"], b["y"], steps=4); page.mouse.up()
        page.wait_for_timeout(320)
        sel = state(page)["sel"]
        assert sel and len(sel["ids"]) == 5, sel
        # 우클릭 이동: 1구역 빈 타일로
        free = page.evaluate("""() => { const used = new Set((G.me.units || []).map(u => Math.floor(u.x) + ',' + Math.floor(u.y)));
            const out = []; for (let y = 0; y < 5; y++) for (let x = 33; x < 38; x++) if (G.buildable[y][x] && !used.has(x + ',' + y)) out.push([x, y]);
            return out; }""")
        assert free, "1구역 빈 타일"
        tx, ty = free[0]
        before_pos = {u[0]: (u[2], u[3]) for u in state(page)["units"] if u[0] in sel["ids"]}
        right_click_world(page, tx + 0.5, ty + 0.5)
        page.wait_for_function("""([tx, ty]) => (G.me.units || []).some(u => Math.floor(u.x) === tx && Math.floor(u.y) === ty)""",
                               arg=[tx, ty], timeout=4000)
        after_pos = {u[0]: (u[2], u[3]) for u in state(page)["units"] if u[0] in sel["ids"]}
        assert before_pos != after_pos
        shot(page, "12_units_selected_moved")

        # ---- Round 1 시작 → 교전 → 일점사 → 돌파 ----
        print("7) Round 1 시작 · 교전 · 일점사 · 돌파")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive === 1 && G.me.monsters.length > 0", timeout=8000)
        page.wait_for_timeout(1200)
        st = state(page)
        assert st["wa"] == 1 and st["stage"] == 1 and st["me"]["rem"] > 0
        # 배속 3x
        page.click("#spd3"); page.wait_for_timeout(400)
        assert state(page)["me"]["sp"] == 3
        # 적 일점사 (우클릭): 선택 유닛 유지 중
        mon = page.evaluate("""() => { const m = (G.me.monsters || [])[0]; if (!m) return null;
            return [m.id, m.dispX != null ? m.dispX : m.x, m.dispY != null ? m.dispY : m.y]; }""")
        if mon:
            sel_ids = state(page)["sel"]["ids"] if state(page)["sel"] else []
            if sel_ids:
                right_click_world(page, mon[1], mon[2])
                page.wait_for_timeout(450)
                focused = [u for u in state(page)["units"] if u[0] in sel_ids and u[4] == mon[0]]
                assert focused, ("일점사 지정", mon, state(page)["sel"])
        shot(page, "13_wave_combat")
        # 돌파 대기 (3x 배속)
        wait_wave_end(page, timeout=90000)
        st = state(page)
        print("   after R1:", {k: st["me"][k] for k in ("k", "m", "l", "un", "bw", "sp")})
        assert st["phase"] == "play" and st["wa"] == 0 and st["rdy"] == 1 and st["me"]["bw"] >= 1
        assert st["me"]["k"] == 480 and st["me"]["un"] == 20, "원작 R1 공생충 480기 · 전사 병력 복귀 포함 20기 유지"
        assert st["me"]["m"] > 500, "전투 보상 자원 획득"
        assert st["me"]["tk"] == 1, "라운드 돌파 → 선택권 1장 적립"
        assert st["label"] == "Round 2"
        page.wait_for_timeout(800)
        shot(page, "14_after_round1")
        # 정비 시간 다음 라운드 예고 · 시작 버튼 재등장
        assert page.evaluate("() => !document.getElementById('btnStart').classList.contains('hidden')")
        assert "ROUND 2" in page.inner_text("#btnStart")
        page.click("#spd1"); page.wait_for_timeout(350)
        assert state(page)["me"]["sp"] == 1

        # ---- 🎲 정비 시간 추가 뽑기 (Round 1 돌파 후 · 다음 라운드 시작 전) ----
        print("7b) 정비 시간 추가 뽑기")
        st = state(page)
        m_before = st["me"]["m"]; u_before = st["me"]["un"]
        sec1_before = st["me"]["sec"][0]
        assert u_before == 20 and st["me"]["supm"] == 25, (u_before, st["me"]["supm"])   # 인구수 확장 Lv.1 → 25
        assert st["cards"] == ["재배치", "강제정리", "자동진행", "🎲 추가 뽑기"], st["cards"]
        assert page.evaluate("() => !HUD.el.cmdCard.querySelectorAll('.cmdBtn')[3].classList.contains('off')")
        assert "선택권 1" in page.evaluate("() => HUD.el.cmdCard.querySelectorAll('.cmdBtn')[3].querySelector('.cost').textContent")
        card_click(page, 3)      # 🎲 추가 뽑기 → 적립된 선택권 1장을 먼저 쓴다(미네랄 그대로) → 1구역 배치
        page.wait_for_function("() => G.me.units.length === 21", timeout=5000)
        st = state(page)
        assert st["me"]["m"] == m_before, (st["me"]["m"], m_before)
        assert st["me"]["tk"] == 0, "선택권 소진"
        assert st["me"]["sup"] == 21 and st["me"]["un"] == 21
        assert st["me"]["sec"][0] == sec1_before + 1, st["me"]["sec"]
        assert "추가 뽑기" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 섹터 지정(3구역) 추가 뽑기: 💠 유닛 선택 구역에서 대상 섹터를 고른 뒤 🎲 추가 뽑기
        switch_zone(page, "select")
        assert state(page)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 1구역"], state(page)["cards"]
        click_beacon(page, 3, 0)
        assert state(page)["gachaSec"] == 3
        assert "120미네랄" in page.evaluate("() => HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].querySelector('.cost').textContent")
        card_click(page, 0)      # 🎲 추가 뽑기 — 선택권 소진 후에는 미네랄 120
        page.wait_for_function("() => G.me.units.length === 22", timeout=5000)
        assert state(page)["me"]["sec"][2] >= 6, state(page)["me"]["sec"]
        shot(page, "14b_gacha_prep")
        assert state(page)["me"]["m"] == m_before - st["gachaCost"]
        switch_zone(page, "battle")

        # ---- TOP 10 랭킹 · 돌파 공지 ----
        print("8) TOP 10 랭킹 · 돌파 공지")
        page.wait_for_timeout(600)
        rank = page.evaluate("""() => ({ lb: G.lb.map(q => [q.n, q.b, q.me]), sp: document.getElementById('spTopList').innerText,
            ann: G.ann.map(a => a.msg), annText: document.getElementById('annList').innerText })""")
        print("   rank:", rank["lb"], "| ann:", rank["ann"][-1] if rank["ann"] else None)
        assert any(q[0] == "영빈" and q[1] >= 1 and q[2] for q in rank["lb"]), rank["lb"]
        assert "영빈" in rank["sp"] and "1" in rank["sp"]
        assert any("영빈" in m and "Round 1" in m for m in rank["ann"]), rank["ann"]
        assert "영빈" in rank["annText"]
        page.click("#btnRank"); page.wait_for_timeout(350)
        assert page.evaluate("() => document.getElementById('rankPanel').classList.contains('open')")
        shot(page, "15_rank_announce")
        page.click("#btnRank"); page.wait_for_timeout(250)

        # ---- 실시간 채팅 + 접속자 + 관전 (친구 클라이언트) ----
        print("9) 실시간 채팅 · 접속자 · 관전")
        ctx2 = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        friend = ctx2.new_page()
        hook(friend, "friend")
        friend.goto(BASE + "/?nick=친구", wait_until="load")
        friend.wait_for_timeout(900)
        join(friend, "친구")
        page.wait_for_function("() => (G.online || []).some(q => q.n === '친구')", timeout=6000)
        st = state(page)
        assert any(q["n"] == "친구" for q in page.evaluate("() => G.online")), "실시간 접속자 목록에 친구"
        assert page.evaluate("() => document.getElementById('onlineCount').textContent") == "2"
        assert "친구" in page.inner_text("#onlineList") and "친구" in page.inner_text("#spOnlineList")
        # 채팅 입력 중 단축키 가드: 입력칸에서 '1' 타이핑해도 구역 전환 안 됨
        page.click("#chatInput")
        page.keyboard.type("1")
        assert state(page)["zone"] == "battle", "채팅 입력 중 단축키 가드"
        page.fill("#chatInput", "")
        # Enter 전송 → 친구 수신
        page.fill("#chatInput", "5.0 3구역 화이팅 ㅋㅋ")
        page.keyboard.press("Enter")
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '5.0 3구역 화이팅 ㅋㅋ')", timeout=5000)
        friend.wait_for_function("() => (G.chat || []).some(m => m.m === '5.0 3구역 화이팅 ㅋㅋ')", timeout=5000)
        assert "5.0 3구역 화이팅 ㅋㅋ" in friend.inner_text("#chatList")
        # 친구 → 나
        friend.fill("#chatInput", "좋아 가자!")
        friend.click("#chatSend")
        page.wait_for_function("() => (G.chat || []).some(m => m.m === '좋아 가자!')", timeout=5000)
        assert "좋아 가자!" in page.inner_text("#chatList")
        # XSS 방지: textContent 렌더 (스크립트 실행 없음)
        cmd(page, {"t": "chat", "m": "<img src=x onerror=window.__xss=1>"})
        page.wait_for_function("() => (G.chat || []).some(m => m.m.includes('onerror'))", timeout=5000)
        page.wait_for_timeout(300)
        assert page.evaluate("() => window.__xss === undefined"), "XSS 실행 없음"
        assert page.evaluate("() => !document.querySelector('#chatList img')"), "채팅은 textContent 로만 렌더"
        shot(page, "16_chat_desktop")

        # 실시간 관전: 친구 닉네임 클릭
        page.click("#onlineList [data-wid]"); page.wait_for_timeout(1200)
        st = state(page)
        assert st["watch"] and st["watch"]["n"] == "친구", st["watch"]
        assert page.evaluate("() => !!G.specMe && G.specMe.n === '친구'")
        assert not page.evaluate("() => document.getElementById('specBar').classList.contains('hidden')")
        assert "친구" in page.inner_text("#specText")
        # 관전 중 내 조작 잠금 (서버 거부)
        cmd(page, {"t": "speed", "v": 2})
        page.wait_for_function("() => document.getElementById('toasts').innerText.includes('관전 중에는 조작할 수 없습니다')", timeout=4000)
        assert state(page)["me"]["sp"] == 1
        shot(page, "17_spectate_friend")
        page.click("#specBack"); page.wait_for_timeout(600)
        st = state(page)
        assert st["watch"] is None and not page.evaluate("() => !!G.specMe")
        assert page.evaluate("() => document.getElementById('specBar').classList.contains('hidden')")
        # 상황판 접속자 행 클릭으로도 관전 (친구 행)
        page.click("#spOnlineList [data-wid]"); page.wait_for_timeout(900)
        assert state(page)["watch"] and state(page)["watch"]["n"] == "친구"
        page.click("#specBack"); page.wait_for_timeout(500)
        assert state(page)["watch"] is None

        # ---- BGM · 음소거 토글 ----
        print("10) BGM · 음소거")
        assert page.evaluate("() => SFX.bgm()") is True
        page.click("#btnBgm"); page.wait_for_timeout(250)
        assert page.evaluate("() => SFX.bgm()") is False
        assert page.evaluate("() => !document.getElementById('btnBgm').classList.contains('on')")
        page.click("#btnBgm"); page.wait_for_timeout(250)
        assert page.evaluate("() => SFX.bgm()") is True
        page.click("#btnSound"); page.wait_for_timeout(200)
        assert page.evaluate("() => SFX.muted()") is True
        assert page.inner_text("#btnSound") == "🔇"
        page.click("#btnSound"); page.wait_for_timeout(200)
        assert page.evaluate("() => SFX.muted()") is False
        shot(page, "18_bgm_toggle")

        # ---- 새로고침 후 이어하기 (세이브 v9) ----
        print("11) 새로고침 → 이어하기 v10")
        sv = page.evaluate("() => JSON.parse(localStorage.getItem('sd_solo_v10') || 'null')")
        assert sv and sv["v"] == 10 and sv["picks"] == [1, 1, 1, 0], sv and sv.get("picks")
        assert sv["weapon"] == 1 and sv["special"] == 1 and sv["vital"] == 1 and sv["supply"] == 1 and sv["buff"] == 1 and sv["crit"] == 1
        assert len(sv["units"]) == 22, len(sv["units"])
        assert page.evaluate("() => localStorage.getItem('sd_solo_v9')") is None
        page.reload(wait_until="load")
        page.wait_for_timeout(1100)
        assert page.evaluate("() => !document.getElementById('continueBox').classList.contains('hidden')")
        assert "이어하기 (Round 2)" in page.inner_text("#continueBtn")
        shot(page, "19_lobby_continue")
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play' && G.me && G.me.units.length === 22", timeout=15000)
        page.wait_for_timeout(700)
        st = state(page)
        print("   restored:", {k: st["me"][k] for k in ("pk", "pkx", "un", "wp", "spx", "vit", "supl", "bf", "cr", "m")})
        assert st["me"]["pk"] == [1, 1, 1, 0] and st["me"]["pkx"] == 0
        assert st["me"]["un"] == 22 and st["me"]["sec"][1] == 5 and st["me"]["sec"][3] == 5 and sum(st["me"]["sec"]) == 22
        assert st["me"]["wp"] == 1 and st["me"]["cr"] == 1 and st["me"]["spx"] == 1 and st["me"]["vit"] == 1
        assert st["me"]["supl"] == 1 and st["me"]["bf"] == 1 and st["me"]["supm"] == 25
        assert st["stage"] == 2 and st["label"] == "Round 2" and st["rdy"] == 1
        assert st["zone"] == "battle"
        # Round 2 시작 버튼 → 웨이브 출발 확인
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive === 1 && G.me.monsters.length > 0", timeout=8000)
        assert state(page)["label"] == "Round 2"
        shot(page, "20_round2_wave")
        # 전투 중 추가 뽑기 거부
        m_wave = state(page)["me"]["m"]; u_wave = state(page)["me"]["un"]
        page.evaluate("() => G.doCommand({ k: 'gacha', sec: G.gachaSec })")
        page.wait_for_function("() => document.getElementById('toasts').innerText.includes('전투 중에는 추가 뽑기를 할 수 없습니다')", timeout=4000)
        assert state(page)["me"]["un"] == u_wave and state(page)["me"]["m"] == m_wave

        # ---- 도움말 ----
        page.click("#btnHelp"); page.wait_for_timeout(350)
        assert not page.evaluate("() => document.getElementById('helpOverlay').classList.contains('hidden')")
        help_txt = page.inner_text(".helpGrid")
        assert "1 / 2 / 3" in help_txt and "비콘" in help_txt and "업그레이드" in help_txt
        shot(page, "21_help")
        page.click("#helpClose"); page.wait_for_timeout(250)
        assert page.evaluate("() => document.getElementById('helpOverlay').classList.contains('hidden')")
        print("   desktop errors:", errors)
        assert not errors, errors[:5]
        ctx.close()
        ctx2.close()

        # ============================================================ 모바일 가로 844×390
        print("12) 모바일 가로 844×390")
        mctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        m = mctx.new_page()
        hook(m, "mobile")
        m.goto(BASE + "/?nick=모바일", wait_until="load")
        m.wait_for_timeout(900)
        tap_el(m, "#joinBtn")
        m.wait_for_function("() => G.phase === 'play'", timeout=15000)
        m.wait_for_timeout(900)
        mv = state(m)
        print("   mobile view:", mv["view"], "zone:", mv["zone"])
        assert mv["view"]["land"] is True and mv["view"]["rotated"] is False and mv["view"]["phone"] is True
        assert mv["zone"] == "battle"
        assert mv["cards"] == ["비콘 선택", "재배치", "강제정리", "자동진행"], mv["cards"]
        # 레일 구역 탭 표시 · 미니맵 숨김
        layout = m.evaluate("""() => {
            const vis = (id) => { const el = document.getElementById(id); if (!el) return null; const r = el.getBoundingClientRect();
                const cs = getComputedStyle(el); return (r.width > 1 && r.height > 1 && cs.display !== 'none') ? [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] : null; };
            return { tabs: [1].map(() => [...document.querySelectorAll('#cmdTabs .ctab')].map(b => [b.dataset.zone, Math.round(b.getBoundingClientRect().width), getComputedStyle(b).display !== 'none'])),
                     form: vis('formBar'), cards: vis('cmdCard'), tabZone: (G.zone), mini: vis('miniWrap'),
                     stage: vis('stage'), rail: (() => { const c = document.getElementById('console').getBoundingClientRect(); return [Math.round(c.left), Math.round(c.top), Math.round(c.width), Math.round(c.height)]; })(),
                     btnChat: vis('btnChat'), btnSound: vis('btnSound'), btnBgm: vis('btnBgm'), speed: vis('speedBar'), online: vis('onlineBar') };
        }""")
        print("   mobile layout:", layout)
        assert all(t[2] and t[1] >= 40 for t in layout["tabs"][0]), layout["tabs"]
        assert layout["form"] and layout["cards"] and layout["tabZone"] == "battle"
        assert layout["mini"] is None, "모바일 가로에서는 미니맵 숨김(구역 탭으로 전환)"
        assert layout["btnChat"] and layout["btnSound"] and layout["btnBgm"] and layout["online"]
        m.wait_for_timeout(2500)
        shot(m, "22_mobile_battle")
        # 구역 탭 탭 → 유닛 선택
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=select]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(650)
        assert state(m)["zone"] == "select"
        shot(m, "23_mobile_select")
        # 비콘 탭 선택 (1구역 세트 0: 화염 방화 소대)
        click_beacon(m, 1, 0, mobile=True)
        m.wait_for_function("() => G.me.pk[0] === 0 && G.me.units.length === 5", timeout=5000)
        assert state(m)["me"]["sec"] == [5, 0, 0, 0]
        assert state(m)["cards"] == ["드라군 방진", "기계화 소대", "다크 기습조", "뮤탈 폭격대"]
        shot(m, "24_mobile_pick1")
        # 카드 탭으로 2·3·4구역
        for idx, pk, n in ((0, 0, 10), (0, 0, 15), (0, 0, 20)):
            r = m.evaluate("(i) => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[i].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }", idx)
            m.touchscreen.tap(r[0], r[1])
            m.wait_for_function("(n) => G.me.units.length === n && G.me.pkx !== undefined", arg=n, timeout=5000)
            m.wait_for_timeout(350)
        stm = state(m)
        assert stm["me"]["pk"] == [0, 0, 0, 0] and stm["me"]["un"] == 20, (stm["me"]["pk"], stm["me"]["un"])
        m.wait_for_timeout(2600)         # 편성 완료 배너·토스트가 사라진 뒤
        # 업그레이드 구역 탭 → 건물 탭 → 업글 카드 탭
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=upgrade]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(650)
        assert state(m)["zone"] == "upgrade"
        shot(m, "25_mobile_upgrade")
        click_bld(m, 0, mobile=True)
        stm = state(m)
        assert stm["bld"] == 0 and stm["cards"] == ["공격력", "화력", "← 건물 목록"], stm["cards"]
        cmd(m, {"t": "grant", "m": 1000}); m.wait_for_timeout(400)
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1])
        m.wait_for_function("() => G.me.wp === 1", timeout=4000)
        shot(m, "26_mobile_upgrade_bought")
        # 🎲 모바일 정비 시간 추가 뽑기 — 인구 20/20 가득 → 인구 부족 안내 → 인구수 확장(25) → 대상 섹터(2구역) → 추가 뽑기
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=select]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(650)
        assert state(m)["zone"] == "select" and state(m)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 1구역"], state(m)["cards"]
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(500)
        assert "인구 부족" in m.inner_text("#toasts") and "업그레이드" in m.inner_text("#toasts"), m.inner_text("#toasts")
        assert state(m)["me"]["un"] == 20, "인구 부족으로 추가 뽑기 거부"
        # 🏛️ 업그레이드 → 프로토스 코어·파일런 → 인구수 확장 (20 → 25)
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=upgrade]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(600)
        click_bld(m, 3, mobile=True)
        assert state(m)["bld"] == 3 and state(m)["cards"] == ["인구수 확장", "보급 버프", "← 건물 목록"], state(m)["cards"]
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1])
        m.wait_for_function("() => G.me.supl === 1 && G.me.supm === 25", timeout=4000)
        # 💠 유닛 선택 → 🎯 대상 카드 탭(2구역) → 🎲 추가 뽑기
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=select]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(600)
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[1].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(450)
        assert state(m)["gachaSec"] == 2 and state(m)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 2구역"], (state(m)["gachaSec"], state(m)["cards"])
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1])
        m.wait_for_function("() => G.me.units.length === 21", timeout=5000)
        assert state(m)["me"]["sup"] == 21 and state(m)["me"]["sec"][1] == 6, state(m)["me"]["sec"]
        shot(m, "26b_mobile_gacha")
        # 💬 채팅 드로어: 닫힘 → 열기 → 전송 → 닫기
        assert m.evaluate("() => !document.getElementById('chatPanel').classList.contains('open')")
        tap_el(m, "#btnChat"); m.wait_for_timeout(450)
        assert m.evaluate("() => document.getElementById('chatPanel').classList.contains('open')")
        assert m.evaluate("() => HUD.chatVisible()")
        m.fill("#chatInput", "모바일 채팅 테스트")
        tap_el(m, "#chatSend"); m.wait_for_timeout(700)
        assert m.evaluate("() => (G.chat || []).some(c => c.m === '모바일 채팅 테스트')")
        shot(m, "27_mobile_chat")
        tap_el(m, "#chatClose"); m.wait_for_timeout(350)
        assert m.evaluate("() => !document.getElementById('chatPanel').classList.contains('open')")
        # 모바일 전체 선택 버튼 (전장으로 복귀)
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=battle]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(500)
        tap_el(m, "#btnSelectAll"); m.wait_for_timeout(350)
        assert len(state(m)["sel"]["ids"]) == 21
        shot(m, "28_mobile_select_all")
        print("   mobile errors:", [e for e in errors if e.startswith("[mobile]")])
        assert not [e for e in errors if e.startswith("[mobile]")], [e for e in errors if e.startswith("[mobile]")][:5]
        mctx.close()

        # ============================================================ 모바일 세로(390×844) → 90도 회전 폴백
        print("13) 모바일 세로 → 가로 회전 폴백")
        pctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
        p = pctx.new_page()
        hook(p, "portrait")
        p.goto(BASE + "/?nick=세로", wait_until="load")
        p.wait_for_timeout(800)
        tap_el(p, "#joinBtn")
        p.wait_for_function("() => G.phase === 'play'", timeout=15000)
        p.wait_for_timeout(900)
        pv = state(p)
        print("   portrait view:", pv["view"])
        assert pv["view"]["phone"] is True and pv["view"]["rotated"] is True and pv["view"]["land"] is True
        shot(p, "29_mobile_portrait_rot", rotate=True)
        pctx.close()

        print("ALL UI ERRORS:", errors)
        assert not errors, errors[:8]
        br.close()
    print("UI 테스트 통과 ✓")


if __name__ == "__main__":
    main()
