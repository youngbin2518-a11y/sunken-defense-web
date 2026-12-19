"""5.0 3구역 개편 — 헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (개인 물량막기 5.0 · 3구역: ⚔️ 방어 전장 / 💠 유닛 선택 비콘 / 🏛️ 업그레이드 건물)
  - 로비(5.0 · 원작 A2.3 hell 23라운드 규칙 안내) → 입장(정비 대기) · 상단 HUD(Round 1 / Final 23 · 킬 · 미네랄 · 인구 0/20 · HP 1000 · 배속) · 구역 배지
  - 3개 구역 전환: 사이드 구역 탭(⚔️/💠/🏛️) · 키보드 1/2/3 · Tab · 미니맵 3패널 클릭 → 카메라 즉시 전환
  - ⚔️ 76×70 대확장 전장(10칸 통로 · 10×10 코너 섹터 · 2×2 유닛) 카메라 스크롤: 기본 줌(데스크톱 34~40타일 폭 / 모바일 가로 26~32타일 폭) · 미니맵 클릭·드래그 · 방향키/WASD 팬 ·
      Space+드래그 · 중간버튼 드래그 · 휠 줌(방향 반전: 위로=축소 · 아래로=확대 · 미세한 2.5% 속도) · 핀치(벌리면 확대) · 1~4구역 칩 섹터 점프 · 미니맵 뷰포트 프레임 · select/upgrade 는 fitView
  - 전투 화면 흔들림(shake) 0 — Renderer.addShake 를 불러도 카메라가 흔들리지 않는다
  - 모바일 터치 유닛 이동(2×2 슬롯): 탭 선택 → 이동 가능 빈 슬롯 초록 하이라이트 · 선택 유닛 드래그 앤 드롭(카메라 팬보다 우선) · 빈 바닥 10px 드래그 = 카메라 팬
  - 미니맵: ⚔️ 방어 전장(아군/적/코어) · 💠 유닛 선택 1|2·3|4(선택 상태 ✓/▶) · 🏛️ 업그레이드 건물 4동
  - 💠 유닛 선택 구역: 1|2/3|4 초록 패드 + 파란 비콘 16개(구역별 4세트 × 5기) · 1→2→3→4 순서 강제 · 중복/순서 위반 거부
  - 비콘 클릭(캔버스) / 커맨드 카드 세트 클릭으로 4회 편성 → 20기·섹터 5/5/5/5 배치 · 편성 완료 후 5번째 선택 거부
  - 🏛️ 업그레이드 건물 구역: 건물 4동(테란 아머리·에볼루션 챔버·사이언스 퍼실리티·프로토스 코어·파일런) 클릭 → 커맨드 카드 2종 업글 + 뒤로
  - 전투 보상 자원으로 업글 구매(비용 차감·레벨 상승) · 상점 소환 없음
  - 🎲 정비 시간 추가 뽑기(도박): Round 1 돌파 후~다음 라운드 시작 전 · 라운드 돌파마다 선택권 적립(1장 우선 사용, 없으면 미네랄 120) ·
       섹터 선택(비콘/🎯 대상 카드/구역 칩) · 인구 부족 안내(라운드 돌파 +2 자동 확장) → Round 1 돌파 후 선택권 추가 뽑기 성공 · 전투 중 거부
  - ⚔️ 방어 전장: PC RTS 드래그 박스 선택 · 우클릭 이동 · 적 우클릭 일점사 · 전체 선택 · 배속 1x/2x/3x
  - Round 1 시작 → 통로 행군·교전·돌파(보상) → 새로고침 후 이어하기(v13 · 2×2 슬롯/편성/유닛/4분류×공·방 8업글 복원)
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
                     up: Object.assign({}, G.me.up || {}),
                     sup: G.me.sup, supm: G.me.supm, sp: G.me.sp, blk: G.me.blk, pc: G.me.pc,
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


def touch_drag(page, cdp, x0, y0, x1, y1, steps=6, hold=30):
    """CDP 터치 드래그 — pointerType 'touch' 로 실제 손가락 드래그를 보낸다."""
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 0}]})
    for k in range(1, steps + 1):
        x = x0 + (x1 - x0) * k / steps
        y = y0 + (y1 - y0) * k / steps
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y, "id": 0}]})
        page.wait_for_timeout(hold)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(120)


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


def wait_wave_end(page, timeout=260000):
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
                   "🎲 추가 뽑기 · 선택권 1장", "라운드를 돌파할 때마다 +2 자동 확장", "20→45", "11,680기+", "A2.3 hell", "23라운드",
                   "4종족/분류", "저그 공격력", "프로토스 공격력", "테란 보병 공격력", "테란 기계 공격력",
                   "scenario.chk", "2방", "3방", "4~5초",
                   "업그레이드 건물", "전투 보상", "Round 1 ~ Final 23", "실시간 채팅", "TOP 10", "실시간 관전",
                   "76×70 대확장", "10칸 폭 통로", "10×10 섹터", "2×2 타일 4칸", "최대 동시 150기", "위로 스크롤=축소"):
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
        # 배틀 카메라: 76×70 대확장 전장을 축소하지 않고 기본 줌(데스크톱 약 34~40타일 폭)으로 시작 — 코어/4구역 중심
        bz = page.evaluate("""() => { const cv = document.getElementById('game');
            const o = View.layoutOffset(cv), a = Renderer.worldToScreen(0, 0), b = Renderer.worldToScreen(MAP.ZW, MAP.ZH);
            const e = Renderer.worldToScreen((MAP.EXIT[0] + 0.5) * 32, (MAP.EXIT[1] + 0.5) * 32);
            return { ow: cv.offsetWidth, oh: cv.offsetHeight, ox: o.x, oy: o.y, ax: o.x + a.x, ay: o.y + a.y, bx: o.x + b.x, by: o.y + b.y,
                     ex: o.x + e.x, ey: o.y + e.y, gx: MAP.GX, gy: MAP.GY, span: Renderer.tileSpan(),
                     cam: [Renderer.camX, Renderer.camY], zone: Renderer.zone }; }""")
        print("   battle view:", {k: round(v, 1) if isinstance(v, float) else v for k, v in bz.items()})
        assert bz["zone"] == "battle"
        assert (bz["gx"], bz["gy"]) == (76, 70)
        assert 34 <= bz["span"] <= 40, ("데스크톱 기본 줌 타일 폭 34~40", bz["span"])
        assert abs(bz["cam"][0] - 35 * 32) < 2 and abs(bz["cam"][1] - 35 * 32) < 2, ("처음엔 4구역·코어 중심 (35,35)", bz["cam"])
        assert bz["ax"] < bz["ox"] or bz["bx"] > bz["ox"] + bz["ow"], "맵 전체를 한 화면에 축소하지 않는다(스크롤)"
        assert bz["ox"] < bz["ex"] < bz["ox"] + bz["ow"] and bz["ey"] > bz["oy"] + 30, "코어가 캔버스 안·상단 HUD 아래"
        # 미니맵에 현재 카메라 뷰포트 프레임이 전장 패널 대비 축소된 사각형으로 그려지는지 (픽셀 검사 대신 viewRect 좌표 검사)
        vr0 = page.evaluate("() => Renderer.viewRect()")
        assert vr0["w"] < 76 * 32 and vr0["h"] < 70 * 32, "뷰포트가 전장보다 작다(스크롤)"
        # 전투 화면 흔들림 제거 — addShake 를 세게 불러도 카메라·shake() 가 그대로다
        assert page.evaluate("() => Renderer.shake() === 0")
        shk = page.evaluate("""() => { Renderer.addShake(1.0); Renderer.addShake(0.5);
            return { shake: Renderer.shake(), cx: Renderer.camX, cy: Renderer.camY }; }""")
        assert shk["shake"] == 0 and abs(shk["cx"] - bz["cam"][0]) < 1e-6 and abs(shk["cy"] - bz["cam"][1]) < 1e-6, shk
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
        assert abs(sel_cam[0] - (80 + 12) * 32) < 2, sel_cam       # 선택 구역 중앙 (80..103 타일 · fitView)
        assert abs(sel_cam[1] - 12 * 32) < 90, sel_cam     # 상단 HUD 아래 세로 중앙 보정
        sel_fit = page.evaluate("() => { const a = Renderer.worldToScreen(80 * 32, 0), b = Renderer.worldToScreen(104 * 32, 24 * 32); return [a.x, b.x, Renderer.zoom()]; }")
        assert sel_fit[0] > -4 and sel_fit[1] < page.evaluate("() => document.getElementById('game').offsetWidth") + 4, ("select fitView", sel_fit)
        assert 16 == page.evaluate("() => { let n = 0; for (let s = 1; s <= 4; s++) for (let j = 0; j < 4; j++) { const bp = beaconPos(s, j); if (Renderer.zoneAtWorld(bp.x, bp.y) === 'select') n++; } return n; }")
        shot(page, "03_select_zone")
        # 키보드 3 → 업그레이드, 1 → 방어, Tab → 다음 구역
        page.keyboard.press("3"); page.wait_for_timeout(420)
        assert state(page)["zone"] == "upgrade"
        up_cam = state(page)["cam"]
        assert abs(up_cam[0] - (80 + 6) * 32) < 2, up_cam       # 업그레이드 구역 중앙 (80..91 타일 · fitView)
        assert abs(up_cam[1] - (28 + 6) * 32) < 60, up_cam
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
        # ---- ⚔️ 76×70 확장 전장 카메라 스크롤 (미니맵 클릭·드래그 · 방향키/WASD · 휠 · Space+드래그 · 중간버튼 드래그 · 1~4구역 칩) ----
        print("3b) 카메라 스크롤 · 미니맵 드래그 · 구역 칩 점프")
        page.keyboard.press("1"); page.wait_for_timeout(420)
        assert state(page)["zone"] == "battle"
        # 1) 미니맵 방어 전장 패널 클릭 → 그 위치로 카메라 즉시 이동
        mm = page.evaluate("""() => { const mc = document.getElementById('minimap'); const r = mc.getBoundingClientRect();
            const P = MINI_PANELS.battle; return { l: r.left, t: r.top, sx: r.width / mc.width, sy: r.height / mc.height, P }; }""")
        def mini_pt(fx, fy):
            return (mm["l"] + (mm["P"]["x"] + mm["P"]["w"] * fx) * mm["sx"], mm["t"] + (mm["P"]["y"] + mm["P"]["h"] * fy) * mm["sy"])
        p1 = mini_pt(0.08, 0.08)      # 왼쪽 위 = 입구/1구역 근처
        page.mouse.click(p1[0], p1[1]); page.wait_for_timeout(320)
        c_in = state(page)["cam"]
        print("   minimap click cam:", c_in)
        assert state(page)["zone"] == "battle"
        assert c_in[0] < 20 * 32 and c_in[1] < 12 * 32, ("미니맵 클릭 → 왼쪽 위로 이동", c_in)
        # 2) 미니맵 드래그 → 계속 이동
        p2 = mini_pt(0.90, 0.86)
        page.mouse.move(p1[0], p1[1]); page.mouse.down()
        page.mouse.move((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, steps=5)
        page.mouse.move(p2[0], p2[1], steps=5); page.mouse.up(); page.wait_for_timeout(320)
        c_drag = state(page)["cam"]
        print("   minimap drag cam:", c_drag)
        assert c_drag[0] > 45 * 32 and c_drag[1] > 35 * 32, ("미니맵 드래그 → 오른쪽 아래로", c_drag)
        # 3) 키보드 팬: 방향키 ← / WASD A (왼쪽으로)
        c0 = state(page)["cam"]
        page.keyboard.down("ArrowLeft"); page.wait_for_timeout(420); page.keyboard.up("ArrowLeft"); page.wait_for_timeout(120)
        c_arrow = state(page)["cam"]
        assert c_arrow[0] < c0[0] - 40, ("방향키 팬", c0, c_arrow)
        page.keyboard.down("w"); page.wait_for_timeout(420); page.keyboard.up("w"); page.wait_for_timeout(120)
        c_w = state(page)["cam"]
        assert c_w[1] < c_arrow[1] - 40, ("WASD 팬", c_arrow, c_w)
        # 4) 휠 줌 — 방향 반전(위로 스크롤 = 축소 · 아래로 스크롤 = 확대) + 미세 감도(×0.975 / ×1.025)
        zt0 = page.evaluate("() => Renderer.zoom()")
        cvr = page.evaluate("() => { const r = document.getElementById('game').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        page.mouse.move(cvr[0], cvr[1]); page.mouse.wheel(0, -400); page.wait_for_timeout(250)
        zt1 = page.evaluate("() => Renderer.zoom()")
        assert zt1 < zt0 * 0.98 and abs(zt1 / zt0 - 0.975) < 0.005, ("휠 위로 = 축소(×0.975, 미세 감도)", zt0, zt1, zt1 / zt0)
        page.mouse.wheel(0, -400); page.wait_for_timeout(250)
        zt1b = page.evaluate("() => Renderer.zoom()")
        assert abs(zt1b / zt1 - 0.975) < 0.008, ("휠 위로 두 번째도 ×0.975", zt1, zt1b)
        page.mouse.wheel(0, 400); page.wait_for_timeout(250)
        zt2 = page.evaluate("() => Renderer.zoom()")
        assert zt2 > zt1b * 1.02 and abs(zt2 / zt1b - 1.025) < 0.005, ("휠 아래로 = 확대(×1.025, 미세 감도)", zt1b, zt2, zt2 / zt1b)
        page.mouse.wheel(0, 400); page.wait_for_timeout(250)
        zt3 = page.evaluate("() => Renderer.zoom()")
        assert abs(zt3 / zt2 - 1.025) < 0.008, ("휠 아래로 두 번째도 ×1.025", zt2, zt3)
        # 5) Space + 좌드래그 = 카메라 이동 (박스 선택 아님) · 중간버튼 드래그 = 카메라 이동
        c0 = state(page)["cam"]
        page.keyboard.down(" "); page.mouse.move(cvr[0], cvr[1]); page.mouse.down()
        page.mouse.move(cvr[0] - 120, cvr[1] - 60, steps=6); page.mouse.up(); page.keyboard.up(" "); page.wait_for_timeout(250)
        c_sp = state(page)["cam"]
        assert abs(c_sp[0] - c0[0]) > 40 or abs(c_sp[1] - c0[1]) > 20, ("Space+드래그 팬", c0, c_sp)
        assert state(page)["sel"] is None, "Space+드래그는 박스 선택이 아니다"
        c1 = state(page)["cam"]
        page.mouse.move(cvr[0], cvr[1]); page.mouse.down(button="middle")
        page.mouse.move(cvr[0] + 130, cvr[1] + 50, steps=6); page.mouse.up(button="middle"); page.wait_for_timeout(250)
        c_mid = state(page)["cam"]
        assert abs(c_mid[0] - c1[0]) > 40 or abs(c_mid[1] - c1[1]) > 20, ("중간버튼 드래그 팬", c1, c_mid)
        # 6) 1~4구역 칩 클릭 → 해당 섹터 중심으로 부드럽게 점프 (전투 구역일 때)
        page.click("#fm1"); page.wait_for_timeout(120)
        assert page.evaluate("() => Renderer.tweening") is True, "칩 클릭 = 부드러운 카메라 점프(트윈)"
        page.wait_for_timeout(520)
        c_sec1 = state(page)["cam"]
        print("   chip 1 cam:", c_sec1)
        assert c_sec1[0] > 50 * 32 and c_sec1[1] < 16 * 32, ("1구역 칩 → 우상단 섹터", c_sec1)
        assert state(page)["zone"] == "battle", "전투 구역에서 칩 클릭은 구역 전환이 아니라 카메라 점프"
        shot(page, "04b_battle_camera_sec1")

        # ---- 💠 유닛 선택: 순서 위반 거부 → 1구역 비콘 클릭 → 2·3·4구역 카드 선택 ----
        print("4) 유닛 선택 비콘 4회 편성")
        switch_zone(page, "select")
        assert state(page)["zone"] == "select"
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
        assert st["bld"] == 0 and st["cards"] == ["테란 기계 공격력", "테란 기계 방어력", "← 건물 목록"], st["cards"]
        assert page.evaluate("() => HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].classList.contains('off')")
        card_click(page, 0)        # 자원 0 → 서버 거부(오류 토스트)
        page.wait_for_timeout(350)
        assert state(page)["me"]["up"]["terran_mech_atk"] == 0 and "부족" in page.inner_text("#toasts"), page.inner_text("#toasts")
        # 전투 보상 자원 지급(디버그) → 분류별 공/방 업글 구매
        cmd(page, {"t": "grant", "m": 3000})
        page.wait_for_timeout(450)
        assert state(page)["me"]["m"] == 3000
        card_click(page, 0)        # 테란 기계 공격력 Lv.1 (85)
        page.wait_for_function("() => G.me.up.terran_mech_atk === 1", timeout=4000)
        st = state(page)
        assert st["me"]["m"] == 2915 and st["me"]["up"]["terran_mech_atk"] == 1, st["me"]
        card_click(page, 1)        # 테란 기계 방어력 Lv.1 (75)
        page.wait_for_function("() => G.me.up.terran_mech_def === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2840
        shot(page, "09_upgrade_bought")
        # 뒤로 → 다른 건물(사이언스 퍼실리티) → 테란 보병 공/방
        card_click(page, 2)
        assert state(page)["bld"] == -1
        card_click(page, 2)        # 3번째 건물 = 사이언스 퍼실리티
        st = state(page)
        assert st["bld"] == 2 and st["cards"] == ["테란 보병 공격력", "테란 보병 방어력", "← 건물 목록"], st["cards"]
        card_click(page, 1)        # 테란 보병 방어력 Lv.1 (75)
        page.wait_for_function("() => G.me.up.terran_bio_def === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2765
        # 건물 클릭으로도 선택: 에볼루션 챔버(1) → 저그 공/방
        click_bld(page, 1)
        st = state(page)
        assert st["bld"] == 1 and st["cards"] == ["저그 공격력", "저그 방어력", "← 건물 목록"], st["cards"]
        card_click(page, 1)        # 저그 방어력 Lv.1 (75)
        page.wait_for_function("() => G.me.up.zerg_def === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2690
        # 프로토스 코어·파일런(3) → 프로토스 공/방
        click_bld(page, 3)
        st = state(page)
        assert st["bld"] == 3 and st["cards"] == ["프로토스 공격력", "프로토스 방어력", "← 건물 목록"], st["cards"]
        card_click(page, 0)
        page.wait_for_function("() => G.me.up.protoss_atk === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2605
        card_click(page, 1)        # 프로토스 방어력 Lv.1 (75)
        page.wait_for_function("() => G.me.up.protoss_def === 1", timeout=4000)
        assert state(page)["me"]["m"] == 2530
        # 하단 HUD 8종 레벨 표시(hudZA/ZD/PA/PD/BA/BD/MA/MD) · 인구 자동 확장은 아직 20/20
        assert page.inner_text("#hudMA") == "Lv.1" and page.inner_text("#hudMD") == "Lv.1"
        assert page.inner_text("#hudBD") == "Lv.1" and page.inner_text("#hudZD") == "Lv.1"
        assert page.inner_text("#hudPA") == "Lv.1" and page.inner_text("#hudPD") == "Lv.1"
        assert state(page)["me"]["supm"] == 20
        shot(page, "10_upgrade_all_buildings")

        # ---- ⚔️ 방어 전장: RTS 조작 ----
        print("6) 방어 전장 RTS 조작")
        switch_zone(page, "battle")
        st = state(page)
        assert st["zone"] == "battle" and st["cards"] == ["재배치", "강제정리", "자동진행", "🎲 추가 뽑기"], st["cards"]
        assert page.evaluate("() => !document.getElementById('btnStart').classList.contains('hidden')")
        # 전체 선택 (PC 단축키 A — 모바일은 #btnSelectAll 버튼)
        page.keyboard.press("f"); page.wait_for_timeout(300)
        assert len(state(page)["sel"]["ids"]) == 20
        page.screenshot(path=os.path.join(SHOT, "11_all_selected.png"))
        page.keyboard.press("f"); page.wait_for_timeout(250)
        assert state(page)["sel"] is None
        # 좌드래그 박스 선택: 1구역(오른쪽 위 x 66..75, y 0..9 — 10×10) — 먼저 칩으로 1구역 카메라 점프
        page.click("#fm1"); page.wait_for_timeout(620)
        a = client_xy_world(page, 66.0, 0.0); b = client_xy_world(page, 76.0, 10.0)
        page.mouse.move(a["x"], a["y"]); page.mouse.down()
        page.mouse.move((a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2, steps=4)
        page.mouse.move(b["x"], b["y"], steps=4); page.mouse.up()
        page.wait_for_timeout(320)
        sel = state(page)["sel"]
        assert sel and len(sel["ids"]) == 5, sel
        # 우클릭 이동: 1구역 빈 2×2 슬롯으로 (슬롯 앵커는 짝수 정렬)
        free = page.evaluate("""() => { const used = new Set(); for (const u of (G.me.units || [])) used.add((Math.round(u.x) - 1) + ',' + (Math.round(u.y) - 1));
            const out = []; for (let y = 0; y < 10; y += 2) for (let x = 66; x < 76; x += 2) { const b = G.buildable;
              if (b[y] && b[y][x] && b[y][x + 1] && b[y + 1] && b[y + 1][x + 1] && !used.has(x + ',' + y)) out.push([x, y]); }
            return out; }""")
        assert free, "1구역 빈 슬롯"
        tx, ty = free[0]
        before_pos = {u[0]: (u[2], u[3]) for u in state(page)["units"] if u[0] in sel["ids"]}
        right_click_world(page, tx + 1.0, ty + 1.0)      # 슬롯 중심(ax+1, ay+1)
        page.wait_for_function("""([tx, ty]) => (G.me.units || []).some(u => Math.round(u.x) - 1 === tx && Math.round(u.y) - 1 === ty)""",
                               arg=[tx, ty], timeout=4000)
        after_pos = {u[0]: (u[2], u[3]) for u in state(page)["units"] if u[0] in sel["ids"]}
        assert before_pos != after_pos
        assert list(after_pos[sel["ids"][0]]) == [tx + 1, ty + 1], ("슬롯 중심(ax+1, ay+1)에 선다", after_pos[sel["ids"][0]], [tx + 1, ty + 1])
        shot(page, "12_units_selected_moved")
        page.click("#fm4"); page.wait_for_timeout(620)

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
        # 적 일점사 (우클릭): 확장 전장에서는 미니맵으로 적 위치로 카메라를 먼저 옮긴다 (1x 로 정밀 조준 후 다시 3x)
        page.click("#spd1"); page.wait_for_timeout(300)
        mon = page.evaluate("""() => { const m = (G.me.monsters || [])[0]; if (!m) return null;
            return [m.id, m.dispX != null ? m.dispX : m.x, m.dispY != null ? m.dispY : m.y]; }""")
        if mon:
            mp = page.evaluate("""([mx, my]) => { const mc = document.getElementById('minimap'); const r = mc.getBoundingClientRect(); const P = MINI_PANELS.battle;
                const fx = Math.max(0, Math.min(1, mx / MAP.GX)), fy = Math.max(0, Math.min(1, my / MAP.GY));
                return [r.left + (P.x + P.w * fx) * r.width / mc.width, r.top + (P.y + P.h * fy) * r.height / mc.height]; }""", [mon[1], mon[2]])
            page.mouse.click(mp[0], mp[1]); page.wait_for_timeout(250)
            mon = page.evaluate("""() => { const m = (G.me.monsters || [])[0]; if (!m) return null;
                return [m.id, m.dispX != null ? m.dispX : m.x, m.dispY != null ? m.dispY : m.y]; }""")
            sel_ids = state(page)["sel"]["ids"] if state(page)["sel"] else []
            if mon and sel_ids:
                right_click_world(page, mon[1], mon[2])
                page.wait_for_timeout(450)
                focused = [u for u in state(page)["units"] if u[0] in sel_ids and u[4]]
                assert focused, ("일점사 지정", mon, state(page)["sel"])
        page.click("#fm4"); page.wait_for_timeout(500)      # 전투 화면은 코어/4구역으로 복귀
        page.click("#spd3"); page.wait_for_timeout(300)
        shot(page, "13_wave_combat")
        # 돌파 대기 (3x 배속)
        wait_wave_end(page, timeout=260000)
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
        assert u_before == 20 and st["me"]["supm"] == 22, (u_before, st["me"]["supm"])   # Round 1 돌파 → 자동 +2 (20→22)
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

        # ---- 새로고침 후 이어하기 (세이브 v13) ----
        print("11) 새로고침 → 이어하기 v13")
        sv = page.evaluate("() => JSON.parse(localStorage.getItem('sd_solo_v13') || 'null')")
        assert sv and sv["v"] == 13 and sv["picks"] == [1, 1, 1, 0], sv and sv.get("picks")
        for k in ("terran_mech_atk", "terran_mech_def", "terran_bio_def", "zerg_def", "protoss_atk", "protoss_def"):
            assert sv[k] == 1, (k, sv.get(k))
        assert sv["zerg_atk"] == 0 and sv["terran_bio_atk"] == 0
        assert all(k not in sv for k in ("weapon", "armor", "adrenal", "crit", "vital", "special", "buff", "luck", "supply"))
        assert len(sv["units"]) == 22, len(sv["units"])
        assert all(row[1] % 2 == 0 and row[2] % 2 == 0 for row in sv["units"]), ("저장 좌표는 2×2 슬롯 앵커", sv["units"][:3])
        assert page.evaluate("() => localStorage.getItem('sd_solo_v12') === null")
        page.reload(wait_until="load")
        page.wait_for_timeout(1100)
        assert page.evaluate("() => !document.getElementById('continueBox').classList.contains('hidden')")
        assert "이어하기 (Round 2)" in page.inner_text("#continueBtn")
        shot(page, "19_lobby_continue")
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play' && G.me && G.me.units.length === 22", timeout=15000)
        page.wait_for_timeout(700)
        st = state(page)
        print("   restored:", {k: st["me"][k] for k in ("pk", "pkx", "un", "up", "sup", "supm", "m")})
        assert st["me"]["pk"] == [1, 1, 1, 0] and st["me"]["pkx"] == 0
        assert st["me"]["un"] == 22 and st["me"]["sec"][1] == 5 and st["me"]["sec"][3] == 5 and sum(st["me"]["sec"]) == 22
        up_r = st["me"]["up"]
        assert up_r["terran_mech_atk"] == 1 and up_r["terran_mech_def"] == 1 and up_r["terran_bio_def"] == 1
        assert up_r["zerg_def"] == 1 and up_r["protoss_atk"] == 1 and up_r["protoss_def"] == 1
        assert up_r["zerg_atk"] == 0 and up_r["terran_bio_atk"] == 0
        assert st["me"]["supm"] == 22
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
        assert "방향키 / WASD" in help_txt and "미니맵" in help_txt and "드래그 앤 드롭" in help_txt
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
        mspan = m.evaluate("() => Renderer.tileSpan()")
        print("   mobile battle tile span:", round(mspan, 1), "zoom", round(m.evaluate("() => Renderer.zoom()"), 3))
        assert 26 <= mspan <= 32, ("모바일 가로 기본 줌 타일 폭 26~32", mspan)
        assert abs(m.evaluate("() => Renderer.camX") - 35 * 32) < 2 and abs(m.evaluate("() => Renderer.camY") - 35 * 32) < 2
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
        assert stm["bld"] == 0 and stm["cards"] == ["테란 기계 공격력", "테란 기계 방어력", "← 건물 목록"], stm["cards"]
        cmd(m, {"t": "grant", "m": 1000}); m.wait_for_timeout(400)
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1])
        m.wait_for_function("() => G.me.up.terran_mech_atk === 1", timeout=4000)
        # 다른 건물(프로토스 코어·파일런) 카드도 새 공/방 체계 확인
        click_bld(m, 3, mobile=True)
        assert state(m)["bld"] == 3 and state(m)["cards"] == ["프로토스 공격력", "프로토스 방어력", "← 건물 목록"], state(m)["cards"]
        shot(m, "26_mobile_upgrade_bought")
        # 🎲 모바일 정비 시간 추가 뽑기 — 편성 직후 인구 20/20 가득 → 인구 부족 안내(라운드 돌파 +2 자동 확장) → 거부
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=select]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(650)
        assert state(m)["zone"] == "select" and state(m)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 1구역"], state(m)["cards"]
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(500)
        assert "인구 부족" in m.inner_text("#toasts") and "라운드를 돌파하면 최대 인구수가 +2" in m.inner_text("#toasts"), m.inner_text("#toasts")
        assert state(m)["me"]["un"] == 20, "인구 부족으로 추가 뽑기 거부"
        # ⚔️ 방어 전장 → 3x → Round 1 돌파 (화염 방화 소대 파이어뱃이 공생충을 2방에 정리) → 최대 인구 22 자동 확장 · 선택권 +1
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=battle]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(600)
        tap_el(m, "#spd3"); m.wait_for_timeout(300)
        tap_el(m, "#btnStart"); m.wait_for_timeout(400)
        m.wait_for_function("() => G.waveActive === 1 && G.me.monsters.length > 0", timeout=10000)
        wait_wave_end(m, timeout=180000)
        stm = state(m)
        print("   mobile after R1:", {k: stm["me"][k] for k in ("k", "m", "un", "tk", "sup", "supm")}, stm["label"])
        assert stm["label"] == "Round 2" and stm["rdy"] == 1 and stm["me"]["un"] == 20, stm
        assert stm["me"]["supm"] == 22 and stm["me"]["tk"] == 1 and stm["me"]["k"] == 480
        tap_el(m, "#spd1"); m.wait_for_timeout(250)
        # 💠 유닛 선택 → 🎯 대상 카드 탭(2구역) → 🎲 추가 뽑기 (선택권 1장 우선 사용)
        r = m.evaluate("() => { const b = document.querySelector('#cmdTabs .ctab[data-zone=select]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(600)
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[1].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1]); m.wait_for_timeout(450)
        assert state(m)["gachaSec"] == 2 and state(m)["cards"] == ["🎲 추가 뽑기", "🎯 대상: 2구역"], (state(m)["gachaSec"], state(m)["cards"])
        r = m.evaluate("() => { const b = HUD.el.cmdCard.querySelectorAll('.cmdBtn')[0].getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        m.touchscreen.tap(r[0], r[1])
        m.wait_for_function("() => G.me.units.length === 21", timeout=5000)
        assert state(m)["me"]["sup"] == 21 and state(m)["me"]["sec"][1] == 6 and state(m)["me"]["tk"] == 0, state(m)["me"]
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
        tap_el(m, "#btnSelectAll"); m.wait_for_timeout(300)
        assert state(m)["sel"] is None
        # ---- 📱 모바일 터치 유닛 이동 — 탭 선택 → 이동 칸 초록 하이라이트 → 드래그 앤 드롭 · 빈 바닥 10px 드래그 = 카메라 팬 ----
        print("12b) 모바일 터치 유닛 선택·드래그 이동 · 카메라 스크롤")
        mcdp = mctx.new_cdp_session(m)
        # 1~4구역 칩 탭 = 해당 섹터로 카메라 점프 (전투 구역)
        tap_el(m, "#fm2"); m.wait_for_timeout(750)
        cam_sec2 = state(m)["cam"]
        print("   mobile chip 2 cam:", cam_sec2)
        assert state(m)["zone"] == "battle"
        assert cam_sec2[0] < 24 * 32 and cam_sec2[1] > 38 * 32, ("모바일 구역 칩 → 2구역(왼쪽 아래)", cam_sec2)
        # 2구역 유닛 탭 → 선택 + 이동 가능 빈 슬롯 하이라이트
        u2 = m.evaluate("""() => { const u = (G.me.units || []).find(u => G.smap[Math.round(u.y) - 1][Math.round(u.x) - 1] === 2); return u ? [u.id, u.x, u.y, u.key] : null; }""")
        assert u2, "2구역 유닛"
        up = client_xy_world(m, u2[1], u2[2])
        m.touchscreen.tap(up["x"], up["y"]); m.wait_for_timeout(350)
        selm = state(m)["sel"]
        assert selm and selm["ids"] == [u2[0]], ("모바일 유닛 탭 선택", selm, u2)
        hint = m.evaluate("() => { const i = Renderer.moveHintInfo(G); return i ? { secs: i.secs, empty: i.tiles.filter(t => t.kind === 'empty').length, swap: i.tiles.filter(t => t.kind === 'swap').length, slot: i.slot, sample: i.tiles[0] } : null; }")
        print("   mobile move hint:", hint)
        assert hint and hint["secs"] == [2] and hint["empty"] > 0 and hint["slot"] == 2, ("선택 유닛 섹터 2×2 슬롯 하이라이트", hint)
        assert all(t[0] % 2 == 0 and t[1] % 2 == 0 for t in m.evaluate("() => Renderer.moveHintInfo(G).tiles.map(t => [t.x, t.y])")), "슬롯 앵커는 짝수 정렬"
        shot(m, "28b_mobile_tap_select_highlight")
        # 2) 빈 슬롯 탭 = 이동 (기존 방식 유지) — 슬롯 중심(ax+1, ay+1)을 탭
        tgt1 = m.evaluate("() => { const i = Renderer.moveHintInfo(G); const t = i.tiles.find(t => t.kind === 'empty'); return [t.x, t.y]; }")
        tp1 = client_xy_world(m, tgt1[0] + 1.0, tgt1[1] + 1.0)
        m.touchscreen.tap(tp1["x"], tp1["y"]); m.wait_for_timeout(650)
        moved1 = m.evaluate("""([id]) => { const u = (G.me.units || []).find(u => u.id === id); return u ? [Math.round(u.x) - 1, Math.round(u.y) - 1] : null; }""", [u2[0]])
        assert moved1 == tgt1, ("모바일 빈 슬롯 탭 이동", tgt1, moved1)
        assert m.evaluate("""([id]) => { const u = (G.me.units || []).find(u => u.id === id); return [u.x, u.y]; }""", [u2[0]]) == [tgt1[0] + 1, tgt1[1] + 1], "유닛 중심 = 슬롯 중심(ax+1, ay+1)"
        # 3) 선택된 유닛 위에서 바로 드래그 = 드래그 앤 드롭 (카메라 스크롤보다 우선)
        src = client_xy_world(m, moved1[0] + 1.0, moved1[1] + 1.0)
        tgt2 = m.evaluate("""([sx, sy]) => { const i = Renderer.moveHintInfo(G); const t = i.tiles.find(t => t.kind === 'empty' && Math.abs(t.x - sx) + Math.abs(t.y - sy) >= 2); return t ? [t.x, t.y] : null; }""", moved1)
        assert tgt2, "드래그 목표 빈 슬롯"
        dst = client_xy_world(m, tgt2[0] + 1.0, tgt2[1] + 1.0)
        cam_before = state(m)["cam"]
        touch_drag(m, mcdp, src["x"], src["y"], dst["x"], dst["y"], steps=7, hold=35)
        m.wait_for_timeout(650)
        moved2 = m.evaluate("""([id]) => { const u = (G.me.units || []).find(u => u.id === id); return u ? [Math.round(u.x) - 1, Math.round(u.y) - 1] : null; }""", [u2[0]])
        cam_after = state(m)["cam"]
        print("   mobile drag-drop:", moved1, "→", moved2, "cam", cam_before, "→", cam_after)
        assert moved2 == tgt2, ("모바일 유닛 드래그 앤 드롭 이동", tgt2, moved2)
        assert abs(cam_after[0] - cam_before[0]) < 1.5 and abs(cam_after[1] - cam_before[1]) < 1.5, ("유닛을 끌 때는 카메라 스크롤이 일어나지 않는다", cam_before, cam_after)
        shot(m, "28c_mobile_drag_drop")
        # 4) 빈 바닥 드래그(10px 이상) = 카메라 스크롤 · 10px 미만 탭은 선택 해제
        floor = m.evaluate("() => { const cv = document.getElementById('game'); const o = View.layoutOffset(cv); return View.layoutToClient(o.x + cv.offsetWidth * 0.5, o.y + Math.min(cv.offsetHeight * 0.45, 170)); }")
        m.touchscreen.tap(floor["x"], floor["y"]); m.wait_for_timeout(300)
        cam_b0 = state(m)["cam"]
        touch_drag(m, mcdp, floor["x"], floor["y"], floor["x"] - 70, floor["y"] + 24, steps=6, hold=30)
        m.wait_for_timeout(350)
        cam_b1 = state(m)["cam"]
        print("   mobile floor drag cam:", cam_b0, "→", cam_b1)
        assert abs(cam_b1[0] - cam_b0[0]) > 25 or abs(cam_b1[1] - cam_b0[1]) > 10, ("빈 바닥 10px 이상 드래그 = 카메라 팬", cam_b0, cam_b1)
        shot(m, "28d_mobile_camera_pan")
        # 5) 두 손가락 핀치 — 벌리면 확대 · 오므리면 축소(자연 방향 유지) · 핀치 변화량 0.25배(휠 1.025/0.975의 1/4)
        def touch_pinch(r0, r1, cx0=422, cy0=200, steps=4):
            mcdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": cx0 - r0, "y": cy0, "id": 1}, {"x": cx0 + r0, "y": cy0, "id": 2}]})
            for k in range(1, steps + 1):
                rr = r0 + (r1 - r0) * k / steps
                mcdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": cx0 - rr, "y": cy0, "id": 1}, {"x": cx0 + rr, "y": cy0, "id": 2}]})
                m.wait_for_timeout(45)
            mcdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            m.wait_for_timeout(180)
        mz0 = m.evaluate("() => Renderer.zoom()")
        touch_pinch(60, 140)
        mz1 = m.evaluate("() => Renderer.zoom()")
        print("   mobile pinch zoom:", round(mz0, 4), "→", round(mz1, 4))
        assert mz1 > mz0 * 1.02, ("핀치 벌리면 확대(자연 방향)", mz0, mz1)
        touch_pinch(140, 60)
        mz2 = m.evaluate("() => Renderer.zoom()")
        print("   mobile pinch zoom out:", round(mz1, 4), "→", round(mz2, 4))
        assert mz2 < mz1 * 0.98, ("핀치 오므리면 축소", mz1, mz2)
        # 핀치 1회 이벤트 배율 = 1.025^(0.25) ≈ 1.00625 — 터치 포인터 2개가 각각 pointermove 를 보내므로 4스텝 = 최대 8회 줌 스텝
        assert mz1 / mz0 <= 1.025 ** 2.4 + 1e-3, ("핀치 확대가 0.25배 완만(×1.025^(8×0.25)) 이내", mz1 / mz0)
        assert 1.025 ** 1.0 <= mz1 / mz0 < 1.025 ** 2.2, ("핀치 확대 반응(0.25배 감도 확인)", mz1 / mz0)
        assert 0.95 < mz2 / mz1 < 0.995, ("핀치 축소 반응(0.25배 감도 확인)", mz2 / mz1)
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
