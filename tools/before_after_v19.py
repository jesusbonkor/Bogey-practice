#!/usr/bin/env python3
"""v18(전)과 v19(후) 셋잇단 그림을 같은 조건에서 나란히 찍는다."""
import os, sys, time, threading, functools, http.server, socketserver
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "shots")
V18 = "/workspace/_v18view"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"


def serve(root, port):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def shoot(b, base, tag, part, bar, w, h, name):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=3,
                        locale="ko-KR", is_mobile=(w < 400), has_touch=True)
    pg = ctx.new_page()
    def nocache(route):
        u = route.request.url
        route.continue_(url=u + ("&" if "?" in u else "?") + "cb=%d" % int(time.time() * 1000))
    pg.route("**/*.js*", nocache); pg.route("**/*.css*", nocache)
    pg.goto(base, wait_until="load")
    pg.click("#startBtn"); pg.wait_for_timeout(500)
    pg.click("#sumPill"); pg.wait_for_timeout(250)
    pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
    pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar); pg.wait_for_timeout(350)
    r = pg.evaluate("""() => { const w = document.querySelector('#staffWrap').getBoundingClientRect();
        return {x: w.left, y: w.top, w: w.width, h: w.height}; }""")
    pg.screenshot(path=os.path.join(OUT, name), clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
    ctx.close()


if __name__ == "__main__":
    serve(V18, 8816)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for part, bar, w, h, tag in [("euph1", 24, 360, 760, "360x760"), ("tbn", 24, 360, 760, "360x760"),
                                     ("euph1", 24, 385, 162, "385x162")]:
            shoot(b, "http://127.0.0.1:8816/index.html", "v18", part, bar, w, h, f"v18-before-{tag}-{part}-bar{bar}.png")
            shoot(b, "http://127.0.0.1:8813/index.html", "v19", part, bar, w, h, f"v19-after-{tag}-{part}-bar{bar}.png")
        b.close()
