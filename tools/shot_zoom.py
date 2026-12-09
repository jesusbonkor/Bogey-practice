#!/usr/bin/env python3
"""파트보 확대 캡처 (한 단·한 마디 확대) — 눈으로 확인용.

usage: python3 tools/shot_zoom.py <접두사> [part] [bar] [sysIndex]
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
    prefix = sys.argv[1] if len(sys.argv) > 1 else "zoom"
    part = sys.argv[2] if len(sys.argv) > 2 else "tpt1"
    bar = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    port = 8835
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 360, "height": 760}, device_scale_factor=6)
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        pg.click("#startBtn")
        pg.wait_for_timeout(600)
        pg.click(".part[data-part='%s']" % part)
        pg.wait_for_timeout(400)
        pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar)
        pg.wait_for_timeout(300)
        box = pg.evaluate("""() => { const r = document.querySelector('#staffWrap').getBoundingClientRect();
            const g = window.__bogey.staff.geo; const b = g.bars[%d];
            return {x: r.left, y: r.top, w: r.width, h: g.sysH}; }""" % (bar - 1))
        pg.screenshot(path=os.path.join(OUT, "%s-%s-b%d.png" % (prefix, part, bar)),
                      clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": min(box["h"], 760 - box["y"])})
        b.close()


if __name__ == "__main__":
    main()
