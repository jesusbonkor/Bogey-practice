#!/usr/bin/env python3
"""v20 셋잇단 괄호 확대 그림 — 괄호 하나하나를 화면에서 잘라 4배로 찍는다."""
import os, sys, time
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "shots")
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

TRIPS = r"""
() => [...document.querySelectorAll('#staffTrack .trip')].map(g => {
  const r = g.getBoundingClientRect();
  return {x: r.left, y: r.top, w: r.width, h: r.height};
})
"""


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
        for w, h, tag in [(360, 760, "360x760"), (385, 162, "385x162")]:
            for part, bar in [("euph1", 24), ("tbn", 24), ("euph1", 26), ("tbn", 26)]:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=4,
                                    locale="ko-KR", is_mobile=(w < 400), has_touch=True)
                pg = ctx.new_page()
                _nocache(pg)
                pg.goto(BASE, wait_until="load")
                pg.click("#startBtn")
                pg.wait_for_timeout(500)
                pg.click("#sumPill"); pg.wait_for_timeout(250)
                pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
                pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar)
                pg.wait_for_timeout(350)
                for i, r in enumerate(pg.evaluate(TRIPS)):
                    cx, cy = r["x"] + r["w"] / 2, r["y"] + r["h"] / 2
                    if not (0 < cx < w and 0 < cy < h):
                        continue
                    pad = r["h"] * 1.6 + 12
                    box = {"x": max(0, r["x"] - pad), "y": max(0, r["y"] - r["h"] * 0.9),
                           "width": min(w, r["w"] + 2 * pad),
                           "height": min(h, r["h"] * 3.2)}
                    pg.screenshot(path=os.path.join(OUT, f"v20zoom-{tag}-{part}-bar{bar}-{i}.png"), clip=box)
                ctx.close()
        b.close()


if __name__ == "__main__":
    main()
