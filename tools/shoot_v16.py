#!/usr/bin/env python3
"""v16 그림 확인: 표지·음량·총보 화면을 여러 크기에서 찍는다."""
import os, sys

_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(HERE, "shots", "_measure")


def main():
    import serve_bogey
    serve_bogey.start(8813)
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for (w, h, tag) in [(280, 560, "p280"), (360, 640, "p360"), (500, 270, "l500x270"), (640, 360, "l640")]:
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
            pg = ctx.new_page()
            pg.goto(BASE, wait_until="load", timeout=20000)
            pg.wait_for_timeout(500)
            pg.screenshot(path=f"{OUT}/{tag}-cover.png")
            pg.click("#startBtn")
            pg.wait_for_timeout(800)
            pg.screenshot(path=f"{OUT}/{tag}-practice.png")
            for tab in ("mix", "score"):
                pg.click(f'.tab[data-tab="{tab}"]')
                pg.wait_for_timeout(500)
                pg.screenshot(path=f"{OUT}/{tag}-{tab}.png")
            pg.click('.tab[data-tab="practice"]')
            pg.wait_for_timeout(300)
            pg.click("#sumPill")
            pg.wait_for_timeout(400)
            pg.screenshot(path=f"{OUT}/{tag}-sheet.png")
            ctx.close()
        b.close()
    print("done")


if __name__ == "__main__":
    main()
