#!/usr/bin/env python3
"""배포본(GitHub Pages) 검수 — 실제 주소에서 파트보가 바르게 그려지는지."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "shots")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
URL = "https://jesusbonkor.github.io/Bogey-practice/index.html"

STEM_JS = """() => {
  const t = document.querySelector('#staffTrack');
  const sp = window.__bogey.staff.geo.sp, dx = sp * 0.60 * 0.92;
  const stems = [...t.querySelectorAll('.stem')].map(l => ({
    x: +l.getAttribute('x1'), y1: +l.getAttribute('y1'), y2: +l.getAttribute('y2')}));
  let checked = 0, wrong = 0;
  t.querySelectorAll('.nh').forEach(e => {
    const cx = +e.getAttribute('cx'), cy = +e.getAttribute('cy');
    const cand = stems.filter(s => Math.abs(Math.abs(s.x - cx) - dx) <= 0.8 &&
                                   Math.abs(Math.abs(s.y1 - cy) - sp * 0.48 * 0.49) <= 1.5);
    if (!cand.length) return;
    checked++;
    if (!cand.some(s => (s.y2 > s.y1) === (s.x < cx))) wrong++;
  });
  return {checked, wrong, notes: t.querySelectorAll('.nh').length,
          beams: t.querySelectorAll('rect.beam').length,
          vers: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')).join(',')};
}"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 360, "height": 760}, device_scale_factor=2)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(URL, wait_until="load", timeout=45000)
        pg.wait_for_timeout(1200)
        pg.click("#startBtn")
        pg.wait_for_timeout(1200)
        a = pg.evaluate(STEM_JS)
        pg.locator("#staffWrap").screenshot(path=os.path.join(OUT, "live-v6-360-staff.png"))
        pg.screenshot(path=os.path.join(OUT, "live-v6-360.png"))
        pg.click(".part[data-part='tbn']")
        pg.wait_for_timeout(700)
        b2 = pg.evaluate(STEM_JS)
        pg.locator("#staffWrap").screenshot(path=os.path.join(OUT, "live-v6-360-tbn.png"))
        b.close()
    print("tpt1:", json.dumps(a, ensure_ascii=False))
    print("tbn :", json.dumps(b2, ensure_ascii=False))
    print("errors:", errs[:5])


if __name__ == "__main__":
    main()
