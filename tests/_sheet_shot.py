"""멀티프레임 모션 시트 캡처 — static/dev_anim.html 을 헤드리스 크롬으로 찍는다. (로컬 서버 필요)

  SUNKEN_DEBUG=1 python3 app.py &
  python3 tests/_sheet_shot.py [base_url]

결과: screenshots/24_anim_frames.png  (★ = 실제 리마스터 SCR 다프레임, 나머지 = 8프레임 메시 워프)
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


def main():
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBDIR
    errors = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME,
                                args=["--no-sandbox", "--disable-gpu", "--mute-audio"], env=env)
        ctx = br.new_context(viewport={"width": 1480, "height": 1180}, device_scale_factor=1.5)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console.error: {m.text}") if m.type == "error" else None)
        page.goto(BASE + "/static/dev_anim.html", wait_until="load")
        page.wait_for_function("() => window.__animSheetReady", timeout=40000)
        info = page.evaluate("""() => {
            const o = {};
            for (const k of ART.sheetKeys()) o[k] = { n: (ART.animFrames(k) || []).length, real: ART.usesSheet(k) };
            return o;
        }""")
        print("   실제 리마스터 프레임 시트:", info)
        print("   오류:", errors[:3] if errors else 0)
        page.screenshot(path=os.path.join(SHOT, "24_anim_frames.png"))
        print("   shot: 24_anim_frames")
        br.close()
    assert not errors, errors
    assert all(v["real"] and v["n"] >= 4 for v in info.values()), info


if __name__ == "__main__":
    main()
