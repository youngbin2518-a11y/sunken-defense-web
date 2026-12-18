"""헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목 (개인 물량막기)
  - 로비: 종족 선택 없음(닉네임만) → 입장 → 개인 라운드 시작 (정비 대기 = 수동 시작)
  - 소용돌이 맵 전체 보기 · 커맨드 탭 4개(뽑기/유닛/업글/관리) · 기본 탭 = 뽑기
  - 뽑기(일반/고급/영웅) → 플랫폼 타일 자동 배치 · 유닛 상점 21종
  - 적 트랙 타일 배치 거부(통로) vs 밝은 플랫폼 타일 배치 · 선택 · 재배치 · 판매
  - 업그레이드(공격력/방어력/공속) · [▶ 스테이지 시작] · Space 단축키 · 자동진행 토글
  - 웨이브 격퇴 → 돌파 공지 · 새로고침 후 "이어하기" 복원 · TOP10 · 접속자 바
  - 모바일 세로: 라벨 1줄(줄바꿈 없음) · 힌트/자동진행 버튼 겹침 없음 · 스크린샷
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "screenshots")
CHROME = "/workspace/tmp/cft/chrome-headless-shell-linux64/chrome-headless-shell"
LIBDIR = "/workspace/tmp/libs/root/usr/lib/x86_64-linux-gnu"
os.makedirs(SHOT, exist_ok=True)

errors = []


def hook(page, tag):
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"[{tag}] console.error: {m.text}") if m.type == "error" else None)


def shot(page, name):
    page.screenshot(path=os.path.join(SHOT, name + ".png"))
    print("   shot:", name)


def state(page):
    return page.evaluate("""() => ({
        phase: G.phase, stage: G.stage, prep: G.prep, wa: G.waveActive, rdy: G.rdy, auto: G.auto,
        me: G.me && {m: G.me.m, l: G.me.l, lm: G.me.lm, k: G.me.k, un: (G.me.units || []).length,
                     wp: G.me.wp, ar: G.me.ar, ad: G.me.ad, bw: G.me.bw, al: G.me.al,
                     rdy: G.me.rdy, rem: G.me.rem},
        lb: (G.lb || []).length, ann: (G.ann || []).length, online: (G.online || []).length,
        tab: HUD.tab, errs: window.__errors
    })""")


def tile_xy(page, gx, gy):
    p = page.evaluate("([wx,wy]) => Renderer.worldToScreen(wx,wy)", [gx * 32 + 16, gy * 32 + 16])
    r = page.evaluate("() => { const b = document.getElementById('game').getBoundingClientRect(); return {x:b.left, y:b.top}; }")
    return {"x": p["x"] + r["x"], "y": p["y"] + r["y"]}


def click_tile(page, gx, gy):
    p = tile_xy(page, gx, gy)
    page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(180)


def join(page, nick):
    page.fill("#nickInput", nick)
    page.click("#joinBtn")
    page.wait_for_function("() => G.phase === 'play'", timeout=12000)


def cmd(page, obj):
    page.evaluate("o => Net.send(o)", obj)


def platform_tiles(page, limit=40, near=None):
    """경로 가까이 있는 빈 배치 플랫폼 타일 목록."""
    return page.evaluate("""([limit, near]) => {
        const towers = new Set();
        const units = new Set((G.me.units || []).map(u => Math.floor(u.x) + ',' + Math.floor(u.y)));
        const out = [], seen = new Set();
        const path = G.path || [];
        for (let i = 0; i < path.length && out.length < limit; i += 2) {
            const bx = Math.floor(path[i][0]), by = Math.floor(path[i][1]);
            const cand = [[bx, by - 1], [bx, by + 1], [bx - 1, by], [bx + 1, by],
                          [bx - 1, by - 1], [bx + 1, by - 1], [bx - 1, by + 1], [bx + 1, by + 1]];
            for (const [x, y] of cand) {
                const k = x + ',' + y;
                if (x < 0 || y < 0 || x >= MAP.GX || y >= MAP.GY) continue;
                if (!G.buildable[y] || !G.buildable[y][x]) continue;
                if (units.has(k) || towers.has(k) || seen.has(k)) continue;
                seen.add(k); out.push([x, y]);
                break;
            }
        }
        return out;
    }""", [limit, near])


def showcase(page, stage, units, wait_ms=5200):
    """디버그 grant + 다양한 유닛 배치 + 대량 웨이브 시작 (스크린샷용)."""
    cmd(page, {"t": "grant", "m": 30000, "civ": 30})
    cmd(page, {"t": "debug_stage", "n": stage})
    page.wait_for_timeout(400)
    tiles = platform_tiles(page, len(units) + 4)
    ti = 0
    for key in units:
        if ti >= len(tiles):
            break
        x, y = tiles[ti]
        ti += 1
        cmd(page, {"t": "summon", "k": key, "x": x, "y": y})
        page.wait_for_timeout(35)
    page.wait_for_timeout(700)


def main():
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBDIR
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu", "--mute-audio"], env=env)
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        hook(page, "desktop")
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        page.goto(BASE + "/?nick=영빈", wait_until="load")
        page.wait_for_timeout(1200)
        shot(page, "01_lobby")
        # 로비: 종족 선택 UI 제거 · 타이틀 = 개인 물량막기
        title = page.title()
        assert "물량막기" in title, title
        assert page.evaluate("() => !document.getElementById('raceRow') && !document.getElementById('colorRow')"), "종족 선택 UI 제거 확인"
        assert page.evaluate("() => document.body.innerText.includes('개인 물량막기')")

        # ---- 입장 (정비 대기 상태) ----
        join(page, "영빈")
        page.wait_for_timeout(800)
        page.wait_for_function("() => ART.spritesReady()", timeout=8000)
        assert page.evaluate("() => ['zergling','marine','battlecruiser','kerrigan','tank','lurker','hero_archon'].every(k => ART.hasSprite(k))" ), "원작 스프라이트 로드 확인"
        assert page.evaluate("() => !document.getElementById('hudGas')"), "가스 표시 제거 확인"
        st0 = state(page)
        print("   시작:", st0)
        assert st0["stage"] == 1 and st0["me"]["un"] == 0, st0
        assert st0["rdy"] == 1 and st0["wa"] == 0, "첫 시작은 수동 시작(정비 대기)이어야 함"
        assert st0["me"]["l"] == 1000 and st0["me"]["lm"] == 1000, "생명 건물 HP 1000"
        assert st0["tab"] == "gacha", "기본 탭은 뽑기(메인)여야 함"
        assert page.is_visible("#btnStart") and page.is_visible("#btnAuto")
        bar = page.inner_text("#onlineBar")
        print("   접속자 바:", bar.replace("\n", " "))
        assert "영빈" in bar and "S1" in bar, bar
        # 접속자 바는 STAGE 배지 바로 아래 (#stage 내부) 에 위치
        pos = page.evaluate(r"""() => {
            const b = document.getElementById('stageBadge').getBoundingClientRect();
            const o = document.getElementById('onlineBar').getBoundingClientRect();
            const st = document.getElementById('stage').getBoundingClientRect();
            const rb = document.getElementById('resBar').getBoundingClientRect();
            const card = document.getElementById('cmdCard').getBoundingClientRect();
            const wrap = document.getElementById('cmdWrap').getBoundingClientRect();
            const min = document.getElementById('hudMin').getBoundingClientRect();
            const civ = document.getElementById('hudCiv').getBoundingClientRect();
            const life = document.getElementById('hudLife').getBoundingClientRect();
            return { inStage: document.getElementById('stage').contains(document.getElementById('onlineBar')),
                     badgeBottom: b.bottom, barTop: o.top, barLeft: o.left, stageLeft: st.left, stageBottom: st.bottom,
                     barBottom: o.bottom, resInWrap: document.getElementById('cmdWrap').contains(document.getElementById('resBar')),
                     resBottom: rb.bottom, cardTop: card.top, resTop: rb.top, wrapTop: wrap.top,
                     minVisible: min.width > 0 && min.height > 0, civVisible: civ.width > 0 && civ.height > 0,
                     lifeVisible: life.width > 0 && life.height > 0, gasGone: !document.getElementById('hudGas'),
                     resText: document.getElementById('resBar').innerText.replace(/[ \t\n]+/g, ' ').trim() };
        }""")
        print("   UI 배치:", pos)
        assert pos["inStage"] and pos["barTop"] >= pos["badgeBottom"] - 1 and pos["barTop"] - pos["badgeBottom"] <= 14, ("접속자 바가 STAGE 배지 바로 아래", pos)
        assert pos["barBottom"] <= pos["stageBottom"], pos
        assert pos["resInWrap"] and pos["resBottom"] <= pos["cardTop"] + 1 and pos["resTop"] >= pos["wrapTop"] - 1, ("자원 바가 커맨드 카드 바로 위", pos)
        assert pos["minVisible"] and pos["civVisible"] and pos["lifeVisible"] and pos["gasGone"], pos
        assert "가스" not in pos["resText"], pos["resText"]
        shot(page, "02_battle_start")

        # ---- 맵 전체가 보이도록 카메라 ----
        fit_ok = page.evaluate("""() => {
            const b = document.getElementById('game').getBoundingClientRect();
            return { z: Renderer.zoom(), fit: Math.min(b.width / MAP.ZW, b.height / MAP.ZH), cw: b.width, ch: b.height };
        }""")
        print("   카메라:", fit_ok)
        assert fit_ok["z"] >= fit_ok["fit"] * 0.96 and fit_ok["z"] <= fit_ok["fit"] * 1.05, fit_ok

        # ---- 자동진행 토글 (기본 OFF) ----
        assert st0["auto"] == 0
        page.click("#btnAuto"); page.wait_for_timeout(350)
        assert page.evaluate("() => G.auto") == 1
        page.click("#btnAuto"); page.wait_for_timeout(350)
        assert page.evaluate("() => G.auto") == 0
        page.wait_for_timeout(900)
        assert state(page)["wa"] == 0

        # ---- 커맨드 탭 4개: 뽑기 / 유닛 / 업글 / 관리 ----
        tabs = page.evaluate("() => [...document.querySelectorAll('#cmdTabs .ctab')].map(b => b.textContent.trim())")
        print("   탭:", tabs)
        assert tabs == ["뽑기", "유닛", "업글", "관리"], tabs
        gacha_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        assert gacha_btns == 3, gacha_btns
        shot(page, "03_gacha_tab")

        # ---- 뽑기(메인): grant 후 영웅 뽑기 → 플랫폼 자동 배치 ----
        cmd(page, {"t": "grant", "m": 900})
        page.wait_for_timeout(350)
        st_g = state(page)
        assert page.inner_text("#hudMin").strip() == str(st_g["me"]["m"]), ("하단 자원 바 미네랄 표시", page.inner_text("#hudMin"), st_g["me"]["m"])
        page.click("#cmdCard .cmdBtn:nth-child(3)")   # 영웅 뽑기
        page.wait_for_timeout(600)
        st_g2 = state(page)
        print("   뽑기:", st_g["me"]["m"], "→", st_g2["me"]["un"], "기")
        assert st_g2["me"]["un"] >= 1, "뽑기로 유닛이 배치되어야 함"
        assert st_g2["me"]["m"] < st_g["me"]["m"], "뽑기 비용 차감"
        placed_ok = page.evaluate("""() => (G.me.units || []).every(u => G.buildable[Math.floor(u.y)][Math.floor(u.x)])""")
        assert placed_ok, "뽑기 유닛은 밝은 플랫폼 타일에만 배치"

        # ---- 유닛 상점 탭 (21종 스크롤 그리드) + 배치 (트랙 거부 / 플랫폼 성공) ----
        page.evaluate("() => HUD.setTab('shop')")
        page.wait_for_timeout(400)
        shop_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        shop_scroll = page.evaluate("() => document.getElementById('cmdCard').classList.contains('scroll')")
        print("   상점:", shop_btns, "· 스크롤:", shop_scroll)
        assert shop_btns >= 20 and shop_scroll
        cmd(page, {"t": "grant", "m": 4000})
        page.wait_for_timeout(350)
        st_b = state(page)
        # 첫 번째 상점 카드(저글링 35) 선택 → 플랫폼 타일 (10,1) 클릭
        page.click("#cmdCard .cmdBtn:nth-child(1)")
        page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'unit'")
        click_tile(page, 10, 1)
        page.wait_for_timeout(400)
        st_b2 = state(page)
        assert st_b2["me"]["un"] == st_b["me"]["un"] + 1, "플랫폼 타일 배치 실패"
        assert st_b["me"]["m"] - 36 <= st_b2["me"]["m"] <= st_b["me"]["m"] - 34, "저글링 비용 차감"
        shot(page, "03_built")

        # ---- 적 이동 통로(트랙) 타일 배치 거부 ----
        page.click("#cmdCard .cmdBtn:nth-child(1)")
        page.wait_for_timeout(200)
        click_tile(page, 13, 2)
        page.wait_for_timeout(350)
        hint_txt = page.inner_text("#toasts")
        print("   통로 배치 안내:", hint_txt.replace("\n", " | ")[:90])
        assert "통로" in hint_txt, hint_txt
        assert state(page)["me"]["un"] == st_b2["me"]["un"], "트랙 타일에는 배치되면 안 됨"
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)

        # ---- 유닛 선택 (이름 표시) ----
        click_tile(page, 10, 1)
        page.wait_for_timeout(300)
        sel_name = page.inner_text("#selName")
        print("   선택한 유닛:", sel_name)
        assert "저글링" in sel_name, sel_name
        shot(page, "03d_unit_selected")

        # ---- 재배치 (M → 빈 플랫폼 타일) ----
        before = page.evaluate("() => G.me.units.map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        page.keyboard.press("m")
        page.wait_for_timeout(200)
        assert page.evaluate("() => G.buildMode && G.buildMode.kind === 'move'")
        click_tile(page, 11, 1)
        page.wait_for_timeout(400)
        after = page.evaluate("() => G.me.units.map(u => [u.id, Math.floor(u.x), Math.floor(u.y)])")
        assert [11, 1] in [[a[1], a[2]] for a in after], after
        shot(page, "03e_moved")

        # ---- 판매 (60% 환급) ----
        click_tile(page, 11, 1)
        page.wait_for_timeout(250)
        m_before = state(page)["me"]["m"]
        un_before = state(page)["me"]["un"]
        page.keyboard.press("s")
        page.wait_for_timeout(450)
        st_s = state(page)
        assert st_s["me"]["un"] == un_before - 1, "판매로 유닛 제거"
        assert st_s["me"]["m"] >= m_before + 20, "판매 60% 환급"
        print("   판매: 유닛", un_before, "→", st_s["me"]["un"], "· 미네랄 +", st_s["me"]["m"] - m_before)

        # ---- 업글 탭: 공격력 / 방어력 / 공속 ----
        page.evaluate("() => HUD.setTab('upg')")
        page.wait_for_timeout(350)
        upg_btns = page.evaluate("() => [...document.querySelectorAll('#cmdCard .cmdBtn .lb')].map(e => e.textContent)")
        print("   업글:", upg_btns)
        assert upg_btns == ["공격력", "방어력", "공속"], upg_btns
        cmd(page, {"t": "grant", "m": 2000})
        page.wait_for_timeout(300)
        for i in (1, 2, 3):
            page.click(f"#cmdCard .cmdBtn:nth-child({i})")
            page.wait_for_timeout(280)
        st_u = state(page)
        print("   업글 적용:", st_u["me"]["wp"], st_u["me"]["ar"], st_u["me"]["ad"])
        assert st_u["me"]["wp"] == 1 and st_u["me"]["ar"] == 1 and st_u["me"]["ad"] == 1
        shot(page, "03f_upgrades")

        # ---- [▶ 스테이지 시작] 버튼으로 스테이지 1 시작 → 유닛이 적 격퇴 ----
        assert state(page)["wa"] == 0
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(5200)
        shot(page, "04_wave_monsters")

        # ---- 스테이지 돌파 → 정비 대기로 멈춤 + 공지 + 랭킹 ----
        page.wait_for_function("() => (G.me && G.me.bw >= 1) || G.stage >= 2", timeout=180000)
        page.wait_for_timeout(700)
        st_c = state(page)
        print("   돌파:", st_c)
        assert st_c["rdy"] == 1 and st_c["wa"] == 0, "클리어 후 정비 대기로 멈춰야 함"
        assert page.is_visible("#btnStart")
        shot(page, "05_after_stage1")
        print("   공지:", page.inner_text("#annBanner"))
        assert "돌파" in page.inner_text("#annBanner"), "돌파 공지"

        # ---- Space 단축키로 다음 스테이지 시작 ----
        if state(page)["rdy"] == 1:
            page.keyboard.press("Space")
            page.wait_for_function("() => G.waveActive", timeout=8000)
            print("   Space 시작 OK — stage", page.evaluate("() => G.stage"))

        # ---- 새로고침 후 이어하기 ----
        page.evaluate("() => Save.write(G, true)")
        page.wait_for_timeout(300)
        page.reload(wait_until="load")
        page.wait_for_timeout(1400)
        shot(page, "07_lobby_continue")
        cont = page.inner_text("#continueBtn")
        print("   이어하기 버튼:", cont)
        assert "이어하기" in cont, cont
        page.click("#continueBtn")
        page.wait_for_function("() => G.phase === 'play'", timeout=12000)
        page.wait_for_timeout(900)
        st3 = state(page)
        print("   복원:", st3)
        assert st3["me"]["un"] >= 1, "복원된 유닛 없음"
        assert st3["rdy"] == 1 and st3["wa"] == 0, "이어하기 후에도 정비 대기여야 함"
        shot(page, "08_restored")

        # ---- TOP10 패널 ----
        lb = page.evaluate("() => G.lb")
        print("   TOP10:", lb[:3])
        assert len(lb) >= 1, "랭킹이 비어 있음"
        shot(page, "09_rank_panel")

        # ---- 쇼케이스: 21종 3D 유닛 배치 + 대량 웨이브 ----
        showcase(page,
                 stage=16,
                 units=["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                        "zergling", "hydralisk", "lurker", "mutalisk", "guardian", "torrasque", "kerrigan",
                        "zealot", "dragoon", "hightemplar", "darktemplar", "archon", "reaver", "battlecruiser",
                        "marine", "hydralisk", "tank", "reaver", "hightemplar", "archon", "marine"])
        st_s = state(page)
        print("   쇼케이스 준비:", st_s)
        assert st_s["me"]["un"] >= 20, st_s["me"]["un"]
        shot(page, "16_showcase_units_ready")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(5600)
        shot(page, "17_showcase_swarm")
        # 23스테이지 가디언 떼 한 번 더
        page.evaluate("() => { Save.write(G, true); }")
        page.wait_for_timeout(300)
        cmd(page, {"t": "debug_stage", "n": 23})
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(4800)
        shot(page, "18_showcase_swarm2")
        # 확대 시안(3D 유닛 클로즈업)
        page.evaluate("() => { for (let i = 0; i < 5; i++) Renderer.zoomAt(700, 80, -10); Renderer.camX = 300; Renderer.camY = 70; }")
        page.wait_for_timeout(400)
        shot(page, "_zoom_showcase")

        # ---- 모바일 세로 ----
        mctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True,
                              user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/159 Mobile Safari/537.36")
        m = mctx.new_page()
        hook(m, "mobile-portrait")
        m.goto(BASE + "/?nick=모바일", wait_until="load")
        m.wait_for_timeout(1100)
        shot(m, "10_mobile_lobby")
        m.fill("#nickInput", "모바일")
        m.tap("#joinBtn")
        m.wait_for_function("() => G.phase === 'play'", timeout=12000)
        m.wait_for_timeout(800)
        mfit = m.evaluate("""() => {
            const b = document.getElementById('game').getBoundingClientRect();
            return { z: Renderer.zoom(), fit: Math.min(b.width / MAP.ZW, b.height / MAP.ZH), tab: HUD.tab };
        }""")
        print("   모바일 카메라(세로):", mfit)
        assert mfit["z"] >= mfit["fit"] * 0.96, "모바일 세로에서 맵 전체가 보여야 함"
        assert mfit["tab"] == "gacha"
        assert m.is_visible("#btnStart")
        mpos = m.evaluate(r"""() => {
            const b = document.getElementById('stageBadge').getBoundingClientRect();
            const o = document.getElementById('onlineBar').getBoundingClientRect();
            const rb = document.getElementById('resBar').getBoundingClientRect();
            const card = document.getElementById('cmdCard').getBoundingClientRect();
            const st = document.getElementById('stage').getBoundingClientRect();
            return { inStage: document.getElementById('stage').contains(document.getElementById('onlineBar')),
                     badgeBottom: b.bottom, barTop: o.top, barRight: o.right, stageRight: st.right, barBottom: o.bottom,
                     resBottom: rb.bottom, cardTop: card.top, resRight: rb.right, stageBottom: st.bottom,
                     resText: document.getElementById('resBar').innerText.replace(/[ \t\n]+/g, ' ').trim(),
                     gas: !!document.getElementById('hudGas') };
        }""")
        print("   모바일 UI 배치:", mpos)
        assert mpos["inStage"] and mpos["barTop"] >= mpos["badgeBottom"] - 1 and mpos["barTop"] - mpos["badgeBottom"] <= 14, mpos
        assert mpos["barRight"] <= mpos["stageRight"] + 1 and mpos["barBottom"] <= mpos["stageBottom"], mpos
        assert mpos["resBottom"] <= mpos["cardTop"] + 1 and mpos["resRight"] <= mpos["stageRight"], mpos
        assert not mpos["gas"] and "가스" not in mpos["resText"], mpos
        shot(m, "11_mobile_play")

        # 모바일 UI 검증: 라벨 1줄(줄바꿈 없음) · 힌트/자동진행 버튼 겹침 없음
        lab = m.evaluate("""() => {
            const out = [];
            document.querySelectorAll('.selGrid span, .selGrid b').forEach(e => {
                const r = e.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) out.push({ t: e.textContent.trim(), h: Math.round(r.height), sw: e.scrollWidth, cw: Math.round(r.width) });
            });
            return out;
        }""")
        print("   모바일 라벨:", lab)
        for q in lab:
            assert q["h"] <= 16, ("라벨이 1줄을 넘음", q)
            assert q["sw"] <= q["cw"] + 2, ("라벨 글자 잘림", q)
        # 힌트 표시 상태에서 자동진행 버튼과 겹치지 않아야 함
        m.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        m.wait_for_timeout(300)
        ov = m.evaluate("""() => {
            const a = document.getElementById('btnAuto').getBoundingClientRect();
            const h = document.getElementById('buildHint').getBoundingClientRect();
            const inter = !(a.right <= h.left || h.right <= a.left || a.bottom <= h.top || h.bottom <= a.top);
            return { inter, auto: [a.left, a.top, a.right, a.bottom], hint: [h.left, h.top, h.right, h.bottom], hintOn: document.getElementById('buildHint').classList.contains('on') };
        }""")
        print("   모바일 겹침 검사:", ov)
        assert ov["hintOn"], "힌트가 표시되어야 함"
        assert not ov["inter"], ("힌트와 자동진행 버튼이 겹침", ov)
        shot(m, "11b_mobile_hint")
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")

        # 모바일 건설(배치): 상점에서 저글링 선택 → 플랫폼 타일 탭
        m.evaluate("() => { Net.send({t:'grant', m:2000}); }")
        m.wait_for_timeout(350)
        m.evaluate("() => HUD.setTab('shop')")
        m.wait_for_timeout(300)
        m.evaluate("() => G.doCommand({k:'summon', key:'marine'})")
        tp = tile_xy(m, 10, 1)
        m.touchscreen.tap(tp["x"], tp["y"])
        m.wait_for_timeout(700)
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")
        m.wait_for_timeout(150)
        shot(m, "12_mobile_built")
        print("   모바일 배치:", m.evaluate("() => ({un: (G.me.units || []).length})"))
        assert m.evaluate("() => (G.me.units || []).length") >= 1

        # 모바일 뽑기 탭 확인
        m.tap("#cmdTabs .ctab[data-tab='gacha']")
        m.wait_for_timeout(300)
        shot(m, "12b_mobile_gacha")

        # 모바일 쇼케이스: 유닛 구매·배치 + 물량 웨이브
        showcase(m,
                 stage=16,
                 units=["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                        "zergling", "hydralisk", "mutalisk", "guardian", "kerrigan",
                        "zealot", "dragoon", "hightemplar", "archon", "reaver", "battlecruiser",
                        "marine", "hydralisk", "tank", "reaver", "marine"])
        m.tap("#btnStart")
        m.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        m.wait_for_timeout(5400)
        shot(m, "13_mobile_swarm")
        # 랭킹 토글
        m.tap("#btnRank")
        m.wait_for_timeout(500)
        shot(m, "14_mobile_rank")
        print("   모바일:", m.evaluate("() => ({phase:G.phase, un:(G.me.units||[]).length, rankOpen: document.getElementById('rankPanel').classList.contains('open'), online:(G.online||[]).length})"))

        # ---- 가로 모바일 ----
        lctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True)
        l = lctx.new_page()
        hook(l, "mobile-landscape")
        l.goto(BASE + "/?nick=가로", wait_until="load")
        l.wait_for_timeout(900)
        shot(l, "15_mobile_landscape_lobby")
        l.fill("#nickInput", "가로")
        l.tap("#joinBtn")
        l.wait_for_timeout(2500)
        shot(l, "15_mobile_landscape_play")

        print("== 오류 ==")
        for e in errors[:20]:
            print("  ", e)
        print("총 오류:", len(errors))
        br.close()
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
