#!/usr/bin/env python3
"""v10 확인용 화면 — 마디 18·27의 도돌이표와 마지막 음표 간격(마디만 잘라 확대)."""
import sys
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8817/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/bogey-practice-web/shots"

serve_bogey.start(8817)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=4, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE, wait_until="load", timeout=20000)
    pg.click("#startBtn"); pg.wait_for_timeout(800)
    pg.screenshot(path=f"{OUT}/v10-360-practice.png")
    for pid in ["tpt1", "euph1", "tbn", "tuba"]:
        pg.click("#sumPill"); pg.wait_for_timeout(220)
        pg.click(".part[data-part='%s']" % pid); pg.wait_for_timeout(520)
        for bar in (27, 18):
            pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar)
            pg.wait_for_timeout(620)
            box = pg.evaluate("""(bar) => {
              const hls = document.querySelectorAll('#staffTrack .barhl');
              const h = hls[bar - 1].getBoundingClientRect();
              return { x: h.left, y: h.top - 6, w: h.width, h: h.height + 12 };
            }""", bar)
            pg.screenshot(path=f"{OUT}/v10-{pid}-bar{bar}.png",
                          clip={"x": max(0, box["x"] - 4), "y": max(0, box["y"]), "width": box["w"] + 10, "height": box["h"]})
    print("errors:", errs[:3])
    b.close()
