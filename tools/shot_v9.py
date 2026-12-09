import os, sys
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8822/index.html"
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
    """v9: 360px 화면 + 마디별 오선 캡처(인쇄본 대조용)."""
    serve_bogey.start(8822)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        # 360px 휴대폰 (보통 글씨)
        ctx = b.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=3, locale="ko-KR")
        pg = ctx.new_page()
        goto(pg, BASE)
        pg.screenshot(path=f"{OUT}/v9-360-cover.png", full_page=False)
        pg.click("#startBtn")
        pg.wait_for_timeout(900)
        pg.screenshot(path=f"{OUT}/v9-360-practice.png", full_page=False)
        el = pg.query_selector("#staffWrap")
        el.screenshot(path=f"{OUT}/v9-360-tpt1-staff.png")
        # 트롬본
        pg.click("#sumPill"); pg.wait_for_timeout(250)
        pg.click(".part[data-part='tbn']"); pg.wait_for_timeout(500)
        pg.screenshot(path=f"{OUT}/v9-360-tbn.png", full_page=False)
        pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v9-360-tbn-staff.png")
        # 유포늄1 셋잇단 마디(20)
        pg.click("#sumPill"); pg.wait_for_timeout(250)
        pg.click(".part[data-part='euph1']"); pg.wait_for_timeout(500)
        pg.evaluate("() => window.__bogey.staffPlace(20)")
        pg.wait_for_timeout(400)
        pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v9-euph1-bar20-trip.png")
        # 마디별 대조용: 트럼펫1 1~5마디
        pg.click("#sumPill"); pg.wait_for_timeout(250)
        pg.click(".part[data-part='tpt1']"); pg.wait_for_timeout(400)
        for bar in (1, 3, 5, 7, 9, 11, 13, 15, 17, 19):
            pg.evaluate("() => window.__bogey.staffPlace(%d)" % bar)
            pg.wait_for_timeout(300)
            pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v9-cmp-tpt1-b%d.png" % bar)
        print("done")
        b.close()


if __name__ == '__main__':
    main()
