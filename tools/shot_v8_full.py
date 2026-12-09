import os, sys
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/bogey-practice-web/shots"


def goto(pg, url):
    for i in range(4):
        try:
            return pg.goto(url, wait_until="load", timeout=15000)
        except Exception:
            try:
                pg.goto("about:blank")
            except Exception:
                pass
            pg.wait_for_timeout(200)


def main():
    port = 8823
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for (w, h, name) in [(360, 760, "360"), (390, 844, "390")]:
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
            pg = ctx.new_page()
            goto(pg, "http://127.0.0.1:%d/index.html" % port)
            pg.click("#startBtn")
            pg.wait_for_timeout(800)
            pg.screenshot(path="%s/v8-%s-practice.png" % (OUT, name))
            pg.click("#sumPill")
            pg.wait_for_timeout(300)
            pg.click(".part[data-part='tbn']")
            pg.wait_for_timeout(500)
            pg.evaluate("() => window.__bogey.staffPlace(19)")
            pg.wait_for_timeout(400)
            pg.screenshot(path="%s/v8-%s-tbn.png" % (OUT, name))
            ctx.close()
        b.close()


if __name__ == '__main__':
    main()
