#!/usr/bin/env python3
"""파트보 확대 스크린샷 — 360px 폭에서 트럼펫1·트롬본 악보를 잘라 저장.

usage: python3 tools/shot_staff.py <접두사> [port]
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import serve_bogey
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "shots")


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "v6"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8825
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 360, "height": 760}, device_scale_factor=3)
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        pg.click("#startBtn")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(OUT, prefix + "-360-full.png"))
        for part, name in (("tpt1", "tpt1"), ("tbn", "tbn")):
            pg.click(".part[data-part='%s']" % part)
            pg.wait_for_timeout(500)
            pg.evaluate("() => window.__bogey.staffPlace(1)")
            pg.wait_for_timeout(200)
            pg.locator("#staffWrap").screenshot(path=os.path.join(OUT, "%s-360-%s.png" % (prefix, name)))
            # 둘째 단(음역이 넓은 곳)도 따로
            pg.evaluate("() => window.__bogey.staffPlace(5)")
            pg.wait_for_timeout(200)
            pg.locator("#staffWrap").screenshot(path=os.path.join(OUT, "%s-360-%s-sys3.png" % (prefix, name)))
        b.close()
    print("saved to", OUT)


if __name__ == "__main__":
    main()
