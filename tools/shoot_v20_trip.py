#!/usr/bin/env python3
"""v20 셋잇단 확인용 그림 — 20·24·26마디를 세로/가로 화면에서 찍는다."""
import os, sys, time
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "shots")
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"


def _nocache(pg):
    def h(route):
        u = route.request.url
        route.continue_(url=u + ("&" if "?" in u else "?") + "cb=%d" % int(time.time() * 1000))
    pg.route("**/*.js*", h)
    pg.route("**/*.css*", h)


def main():
    sys.path.insert(0, HERE)
    import serve_bogey
    serve_bogey.start(8813)
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for w, h, tag in [(360, 760, "360x760"), (500, 235, "500x235"), (385, 162, "385x162")]:
            for part in ["euph1", "tbn", "tuba"]:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=3,
                                    locale="ko-KR", is_mobile=(w < 400), has_touch=True)
                pg = ctx.new_page()
                _nocache(pg)
                pg.goto(BASE, wait_until="load")
                pg.click("#startBtn")
                pg.wait_for_timeout(500)
                pg.click("#sumPill"); pg.wait_for_timeout(250)
                pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
                for bar in (20, 24, 26):
                    pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar)
                    pg.wait_for_timeout(320)
                    r = pg.evaluate("""() => { const w = document.querySelector('#staffWrap').getBoundingClientRect();
                        return {x: w.left, y: w.top, w: w.width, h: w.height}; }""")
                    pg.screenshot(path=os.path.join(OUT, f"v20f-{tag}-{part}-bar{bar}.png"),
                                  clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
                ctx.close()
        b.close()


if __name__ == "__main__":
    main()
