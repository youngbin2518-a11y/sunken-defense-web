"""헤드리스 크롬으로 실제 화면·조작을 검증한다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &      # 테스트용 grant/debug_stage 허용
  python3 tests/test_ui.py [base_url]

검증 항목
  - 로비 → 닉네임 입장 → 개인 스테이지 시작 (정비 대기 = 수동 시작)
  - 소용돌이 맵 전체 보기 · 4개 커맨드 탭(타워/유닛/뽑기/업글) · 유닛 상점 21종
  - 타워 건설 / 선택 / 진화 / 판매, 차단 타일 거부 안내
  - [▶ 스테이지 시작] 버튼 · Space 단축키 · 자동진행 토글
  - 유닛 구매·배치·선택(이름 표시) · 뽑기 · 탐지탑/전술 스캔
  - 스테이지 돌파 공지 · 새로고침 후 "이어하기" 복원 · TOP10
  - 상단 실시간 접속자/스테이지 현황 바
  - PC / 모바일 세로 / 모바일 가로 스크린샷 (물량 웨이브 + 유닛 진형 포함)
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
        me: G.me && {m: G.me.m, l: G.me.l, k: G.me.k, tw: Object.keys(G.me.towers).length,
                     un: (G.me.units || []).length, wp: G.me.wp, ad: G.me.ad, bw: G.me.bw, al: G.me.al,
                     rdy: G.me.rdy, sc: G.me.sc},
        lb: (G.lb || []).length, ann: (G.ann || []).length, online: (G.online || []).length,
        errs: window.__errors
    })""")


def tile_xy(page, gx, gy):
    p = page.evaluate("([wx,wy]) => Renderer.worldToScreen(wx,wy)", [gx * 32 + 16, gy * 32 + 16])
    r = page.evaluate("() => { const b = document.getElementById('game').getBoundingClientRect(); return {x:b.left, y:b.top}; }")
    return {"x": p["x"] + r["x"], "y": p["y"] + r["y"]}


def build_at(page, key, gx, gy):
    page.keyboard.press(key)
    p = tile_xy(page, gx, gy)
    page.mouse.click(p["x"], p["y"])
    page.wait_for_timeout(160)


def join(page, nick):
    page.fill("#nickInput", nick)
    page.click("#joinBtn")
    page.wait_for_function("() => G.phase === 'play'", timeout=12000)


def cmd(page, obj):
    page.evaluate("o => Net.send(o)", obj)


def near_tiles(page, limit=40, safe=False):
    return page.evaluate("""([limit, safe]) => {
        const out = [];
        const towers = new Set(Object.values(G.me.towers).map(t => Math.floor(t.x)+','+Math.floor(t.y)));
        const units = new Set((G.me.units||[]).map(u => Math.floor(u.x)+','+Math.floor(u.y)));
        const seen = new Set();
        const step = Math.max(2, Math.floor(G.path.length / Math.max(8, limit)));
        for (let i = 0; i < G.path.length && out.length < limit; i += step) {
            const bx = Math.floor(G.path[i][0]), by = Math.floor(G.path[i][1]);
            const cand = [[bx, by], [bx, by - 1], [bx, by + 1], [bx - 1, by], [bx + 1, by],
                          [bx - 1, by - 1], [bx + 1, by - 1], [bx - 1, by + 1], [bx + 1, by + 1]];
            for (const [x, y] of cand) {
                const k = x + ',' + y;
                if (x < 0 || y < 0 || x >= MAP.GX || y >= MAP.GY) continue;
                if (!G.buildable[y] || !G.buildable[y][x]) continue;
                if (towers.has(k) || units.has(k) || seen.has(k)) continue;
                if (safe && typeof pathExists === 'function' && !pathExists([x, y])) continue;
                seen.add(k); out.push([x, y]);
                break;
            }
        }
        return out;
    }""", [limit, safe])


def showcase(page, stage, units, towers, wait_ms=5200):
    """디버그 grant + 다양한 상점 유닛/타워 배치 + 대량 웨이브 시작 (스크린샷용)."""
    cmd(page, {"t": "grant", "m": 9000, "g": 4000, "civ": 30})
    cmd(page, {"t": "debug_stage", "n": stage})
    page.wait_for_timeout(400)
    tiles = near_tiles(page, len(units) + len(towers) + 6)
    ti = 0
    for key in units:
        if ti >= len(tiles):
            break
        x, y = tiles[ti]
        ti += 1
        cmd(page, {"t": "summon", "k": key, "x": x, "y": y})
        page.wait_for_timeout(35)
    page.wait_for_timeout(300)
    tiles2 = near_tiles(page, len(towers) + 8, safe=True)
    for i, key in enumerate(towers):
        if i >= len(tiles2):
            break
        x, y = tiles2[i]
        cmd(page, {"t": "build", "k": key, "x": x, "y": y})
        page.wait_for_timeout(45)
    page.wait_for_timeout(600)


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

        # ---- 입장 (대기실 없이 바로 시작 / 정비 대기 상태) ----
        join(page, "영빈")
        page.wait_for_timeout(700)
        st0 = state(page)
        print("   시작:", st0)
        assert st0["stage"] == 1 and st0["me"]["tw"] == 0, st0
        assert st0["rdy"] == 1 and st0["wa"] == 0, "첫 시작은 수동 시작(정비 대기)이어야 함"
        assert page.is_visible("#btnStart"), "스테이지 시작 버튼이 보여야 함"
        assert page.is_visible("#btnAuto"), "자동진행 토글이 보여야 함"
        # 상단 접속자 현황 바
        bar = page.inner_text("#onlineBar")
        print("   접속자 바:", bar.replace("\n", " "))
        assert "영빈" in bar and "S1" in bar, bar
        shot(page, "02_battle_start")

        # ---- 맵 전체가 보이도록 카메라가 맞춰졌는지 ----
        fit_ok = page.evaluate("""() => {
            const b = document.getElementById('game').getBoundingClientRect();
            const fit = Math.min(b.width / MAP.ZW, b.height / MAP.ZH);
            return { z: Renderer.zoom(), fit, cw: b.width, ch: b.height };
        }""")
        print("   카메라:", fit_ok)
        assert fit_ok["z"] >= fit_ok["fit"] * 0.96, fit_ok
        assert fit_ok["z"] <= fit_ok["fit"] * 1.05, fit_ok

        # ---- 자동진행 토글 (기본 OFF) ----
        assert st0["auto"] == 0
        page.click("#btnAuto")
        page.wait_for_timeout(350)
        assert page.evaluate("() => G.auto") == 1, "자동진행 토글 ON 실패"
        page.click("#btnAuto")
        page.wait_for_timeout(350)
        assert page.evaluate("() => G.auto") == 0, "자동진행 토글 OFF 실패"
        # 정비 대기 중에는 40초를 기다려도 웨이브가 시작되지 않는다 (자동 OFF)
        page.wait_for_timeout(1200)
        assert state(page)["wa"] == 0

        # ---- 타워 건설 (소용돌이 통로 위에 지어 미로 꼬기) ----
        base_path = page.evaluate("() => (G.path || []).length")
        for (key, gx, gy) in [("q", 6, 2), ("q", 8, 2), ("q", 10, 2), ("q", 12, 2), ("w", 14, 2)]:
            build_at(page, key, gx, gy)
        page.keyboard.press("Escape")
        page.evaluate("() => HUD.setTab('build')")
        st1 = state(page)
        path_len = page.evaluate("() => (G.path || []).length")
        print("   건설 후:", st1, "경로", base_path, "→", path_len)
        assert st1["me"]["tw"] >= 4, "타워가 건설되지 않음"
        assert st1["me"]["m"] < st0["me"]["m"], "미네랄 차감 없음"
        assert path_len >= base_path, "경로 계산 실패"
        shot(page, "03_built")

        # ---- 길 막기 시도 (거부 안내) ----
        block_tile = page.evaluate("""() => {
            for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
                if (!G.buildable[y] || !G.buildable[y][x]) continue;
                if (G.myTowersAt.has(x+','+y) || G.myUnitsAt.has(x+','+y)) continue;
                if (!pathExists([x,y])) return [x,y];
            }
            return null;
        }""")
        print("   막는 타일:", block_tile)
        assert block_tile, "차단 타일 후보 없음"
        cmd(page, {"t": "grant", "m": 300})     # 테스트용 (SUNKEN_DEBUG=1) — 막힘 안내 확인용 자금
        page.wait_for_timeout(350)
        page.evaluate("() => HUD.setTab('build')")
        page.keyboard.press("q")
        p2 = tile_xy(page, block_tile[0], block_tile[1])
        page.mouse.click(p2["x"], p2["y"])
        page.wait_for_timeout(350)
        page.keyboard.press("Escape")
        hint_txt = page.inner_text("#toasts")
        print("   차단 안내:", hint_txt.replace("\n", " | ")[:80])
        assert "막힙니다" in hint_txt, hint_txt
        shot(page, "03b_blocked_hint")

        # ---- 유닛 상점 탭 (21종 · 스크롤 그리드) ----
        page.evaluate("() => HUD.setTab('shop')")
        page.wait_for_timeout(450)
        shop_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        shop_scroll = page.evaluate("() => document.getElementById('cmdCard').classList.contains('scroll')")
        print("   상점 버튼:", shop_btns, "· 스크롤:", shop_scroll)
        assert shop_btns >= 20, shop_btns
        assert shop_scroll, "유닛 상점은 스크롤 그리드여야 함"
        shot(page, "03c_shop")

        # ---- 첫 유닛 구매 & 선택 (이름 표시 + 유닛 응답음) ----
        ut = near_tiles(page, 4)
        assert ut, "유닛 배치 타일 없음"
        cmd(page, {"t": "summon", "k": "marine", "x": ut[0][0], "y": ut[0][1]})
        page.wait_for_timeout(500)
        assert state(page)["me"]["un"] >= 1, "유닛 구매 실패"
        up = tile_xy(page, ut[0][0], ut[0][1])
        page.mouse.click(up["x"], up["y"])
        page.wait_for_timeout(350)
        sel_name = page.inner_text("#selName")
        print("   선택한 유닛:", sel_name)
        assert "마린" in sel_name, sel_name
        shot(page, "03d_unit_selected")

        # ---- 뽑기 탭 ----
        page.evaluate("() => HUD.setTab('gacha')")
        page.wait_for_timeout(400)
        gacha_btns = page.evaluate("() => document.querySelectorAll('#cmdCard .cmdBtn').length")
        assert gacha_btns >= 4, gacha_btns
        shot(page, "03e_gacha")
        page.evaluate("() => HUD.setTab('build')")

        # ---- [▶ 스테이지 시작] 버튼으로 스테이지 1 시작 ----
        assert state(page)["wa"] == 0
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        assert state(page)["stage"] == 1
        page.wait_for_timeout(5200)
        shot(page, "04_wave_monsters")
        st2 = state(page)
        print("   전투:", st2)
        assert st2["wa"] == 1

        # ---- 스테이지 돌파 → 정비 대기로 멈춤 + 공지 + 랭킹 ----
        page.wait_for_function("() => (G.me && G.me.bw >= 1) || G.stage >= 2", timeout=180000)
        page.wait_for_timeout(600)
        st_c = state(page)
        print("   돌파:", st_c)
        assert st_c["rdy"] == 1 and st_c["wa"] == 0, "클리어 후 정비 대기로 멈춰야 함"
        assert page.is_visible("#btnStart"), "클리어 후 시작 버튼이 다시 보여야 함"
        shot(page, "05_after_stage1")
        print("   공지:", page.inner_text("#annBanner"))

        # ---- 타워 선택/진화 ----
        page.evaluate("() => HUD.setTab('build')")
        p = tile_xy(page, 6, 2)
        page.mouse.click(p["x"], p["y"])
        page.wait_for_timeout(300)
        print("   선택:", page.inner_text("#selName"))
        assert "성큰" in page.inner_text("#selName")
        page.keyboard.press("a")
        page.wait_for_timeout(400)
        shot(page, "06_upgrade_select")

        # ---- Space 단축키로 다음 스테이지 시작 ----
        st_before = state(page)
        if st_before["rdy"] == 1:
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
        assert st3["me"]["tw"] >= 2, "복원된 타워 없음"
        assert st3["rdy"] == 1 and st3["wa"] == 0, "이어하기 후에도 정비 대기여야 함"
        shot(page, "08_restored")

        # ---- TOP10 패널 + 접속자 현황 ----
        lb = page.evaluate("() => G.lb")
        print("   TOP10:", lb[:3])
        assert len(lb) >= 1, "랭킹이 비어 있음"
        shot(page, "09_rank_panel")

        # ---- 쇼케이스: 다양한 스타1 유닛 구매·배치 + 대량 웨이브 (물량 막기) ----
        showcase(page,
                 stage=16,
                 units=["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                        "zergling", "hydralisk", "lurker", "mutalisk", "guardian", "torrasque", "kerrigan",
                        "zealot", "dragoon", "hightemplar", "darktemplar", "archon", "reaver", "battlecruiser",
                        "marine", "hydralisk", "tank", "reaver", "hightemplar", "archon", "marine"],
                 towers=["sunken", "cannon", "tank", "lurker", "detector", "sunken", "cannon", "sunken"])
        st_s = state(page)
        print("   쇼케이스 준비:", st_s)
        assert st_s["me"]["un"] >= 20, st_s["me"]["un"]
        assert st_s["me"]["tw"] >= 8, st_s["me"]["tw"]
        shot(page, "16_showcase_units_ready")
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(5600)
        shot(page, "17_showcase_swarm")
        # 23스테이지 가디언 떼(대량 공중) 한 번 더
        page.evaluate("() => { Save.write(G, true); }")
        page.wait_for_timeout(300)
        cmd(page, {"t": "debug_stage", "n": 23})
        page.wait_for_timeout(400)
        page.click("#btnStart")
        page.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        page.wait_for_timeout(4800)
        shot(page, "18_showcase_swarm2")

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
        m.wait_for_timeout(700)
        mfit = m.evaluate("""() => {
            const b = document.getElementById('game').getBoundingClientRect();
            return { z: Renderer.zoom(), fit: Math.min(b.width / MAP.ZW, b.height / MAP.ZH),
                     cx: Renderer.camX, cy: Renderer.camY, mw: MAP.ZW, mh: MAP.ZH };
        }""")
        print("   모바일 카메라(세로):", mfit)
        assert mfit["z"] >= mfit["fit"] * 0.96, "모바일 세로에서 맵 전체가 보여야 함"
        assert m.tap and m.is_visible("#btnStart"), "모바일 시작 버튼"
        shot(m, "11_mobile_play")
        # 세로에서 건설 (탭)
        m.evaluate("() => G.doCommand({k:'build', key:'sunken', label:'성큰', hot:'Q', type:0})")
        tp = tile_xy(m, 10, 2)
        m.touchscreen.tap(tp["x"], tp["y"])
        m.wait_for_timeout(700)
        m.evaluate("() => { G.buildMode = null; HUD.hint(''); }")
        m.wait_for_timeout(150)
        shot(m, "12_mobile_built")
        print("   모바일 건설:", m.evaluate("() => ({tw: Object.keys(G.me.towers).length})"))
        # 모바일 쇼케이스: 유닛 구매·배치 + 물량 웨이브
        showcase(m,
                 stage=16,
                 units=["marine", "firebat", "vulture", "goliath", "tank", "ghost", "rayner",
                        "zergling", "hydralisk", "mutalisk", "guardian", "kerrigan",
                        "zealot", "dragoon", "hightemplar", "archon", "reaver", "battlecruiser",
                        "marine", "hydralisk", "tank", "reaver", "marine"],
                 towers=["sunken", "cannon", "tank", "detector", "sunken", "cannon"])
        m.tap("#btnStart")
        m.wait_for_function("() => G.waveActive && G.me.rem > 0", timeout=15000)
        m.wait_for_timeout(5400)
        shot(m, "13_mobile_swarm")
        # 랭킹 토글
        m.tap("#btnRank")
        m.wait_for_timeout(500)
        shot(m, "14_mobile_rank")
        print("   모바일:", m.evaluate("() => ({phase:G.phase, tw: Object.keys(G.me.towers).length, un:(G.me.units||[]).length, rankOpen: document.getElementById('rankPanel').classList.contains('open'), online:(G.online||[]).length})"))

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
