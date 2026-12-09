import os, sys
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8821/index.html"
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
    bar = sys.argv[1] if len(sys.argv) > 1 else '1'
    parts = sys.argv[2:] or ['tpt1', 'euph1', 'tuba']
    tag = sys.argv[1]
    serve_bogey.start(8821)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 420, "height": 900}, device_scale_factor=3, locale="ko-KR")
        pg = ctx.new_page()
        goto(pg, BASE)
        pg.click("#startBtn")
        pg.wait_for_timeout(800)
        for pid in parts:
            pg.click("#sumPill")
            pg.wait_for_timeout(250)
            pg.click(".part[data-part='%s']" % pid)
            pg.wait_for_timeout(450)
            pg.evaluate("() => window.__bogey.staffPlace(%s)" % bar)
            pg.wait_for_timeout(350)
            el = pg.query_selector("#staffWrap")
            el.screenshot(path="%s/z8-%s-by%s.png" % (OUT, pid, tag))
        b.close()


if __name__ == '__main__':
    main()
