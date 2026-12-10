#!/usr/bin/env python3
"""배포본(v20) 라이브 화면 — 24·26마디 셋잇단 괄호를 폰 크기로 찍는다."""
import os, sys
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "shots")
BASE = "https://jesusbonkor.github.io/Bogey-practice/"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for w, h in [(360, 760), (385, 162)]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=3, locale="ko-KR",
                            is_mobile=(w < 400), has_touch=True)
        pg = ctx.new_page()
        pg.goto(BASE, wait_until="load", timeout=30000)
        pg.click("#startBtn"); pg.wait_for_timeout(600)
        pg.click("#sumPill"); pg.wait_for_timeout(250)
        pg.click(".part[data-part='euph1']"); pg.wait_for_timeout(600)
        for bar in (24, 26):
            pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar); pg.wait_for_timeout(350)
            r = pg.evaluate("""() => { const w = document.querySelector('#staffWrap').getBoundingClientRect();
                return {x: w.left, y: w.top, w: w.width, h: w.height}; }""")
            pg.screenshot(path=os.path.join(OUT, f"v20live-{w}x{h}-euph1-bar{bar}.png"),
                          clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
        ctx.close()
    b.close()
print("done")
