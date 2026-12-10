#!/usr/bin/env python3
"""v19(전)과 v20(후) 셋잇단 괄호를 같은 조건에서 찍어 위아래로 붙인다.
   결과: shots/v20-euph1-bar24-360x760.png 등"""
import os, sys, time, threading, functools, http.server, socketserver
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "shots")
OLD = "/workspace/_v19view"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"


def serve(root, port):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def shoot(b, base, part, bar, w, h, path, dsf=3):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dsf,
                        locale="ko-KR", is_mobile=(w < 400), has_touch=True)
    pg = ctx.new_page()

    def nocache(route):
        u = route.request.url
        route.continue_(url=u + ("&" if "?" in u else "?") + "cb=%d" % int(time.time() * 1000))
    pg.route("**/*.js*", nocache)
    pg.route("**/*.css*", nocache)
    pg.goto(base, wait_until="load")
    pg.click("#startBtn"); pg.wait_for_timeout(500)
    pg.click("#sumPill"); pg.wait_for_timeout(250)
    pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
    pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar); pg.wait_for_timeout(350)
    r = pg.evaluate("""() => { const w = document.querySelector('#staffWrap').getBoundingClientRect();
        return {x: w.left, y: w.top, w: w.width, h: w.height}; }""")
    pg.screenshot(path=path, clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
    ctx.close()


def stack(old, new, out, label_old="v19", label_new="v20"):
    a, bb = Image.open(old), Image.open(new)
    w = max(a.width, bb.width)
    bar = 46
    img = Image.new("RGB", (w, a.height + bb.height + bar * 2), "white")
    d = ImageDraw.Draw(img)
    d.text((10, 12), label_old + " — before (수평 괄호)", fill=(150, 30, 30))
    img.paste(a, (0, bar))
    d.text((10, bar + a.height + 12), label_new + " — after (빔 기울기를 따라 기움)", fill=(20, 90, 40))
    img.paste(bb, (0, bar * 2 + a.height))
    img.save(out)
    print("wrote", out, img.size)


if __name__ == "__main__":
    serve(OLD, 8816)
    cases = [("euph1", 24, 360, 760, "v20-euph1-bar24-360x760.png"),
             ("tbn", 24, 360, 760, "v20-tbn-bar24-360x760.png"),
             ("euph1", 24, 385, 162, "v20-euph1-bar24-385x162.png"),
             ("euph1", 26, 360, 760, "v20-euph1-bar26-360x760.png")]
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for part, bar, w, h, name in cases:
            o = os.path.join(OUT, "_old_" + name)
            n = os.path.join(OUT, "_new_" + name)
            shoot(b, "http://127.0.0.1:8816/index.html", part, bar, w, h, o)
            shoot(b, "http://127.0.0.1:8813/index.html", part, bar, w, h, n)
            stack(o, n, os.path.join(OUT, name))
            os.remove(o); os.remove(n)
        b.close()
