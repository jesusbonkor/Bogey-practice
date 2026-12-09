#!/usr/bin/env python3
"""파트보 DOM 점검 — 음자리표·기둥·빔 좌표를 수치로 확인."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import serve_bogey
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = """() => {
  const t = document.querySelector('#staffTrack');
  const svg = t.querySelector('svg');
  const out = {svgW: svg.clientWidth, svgH: svg.clientHeight, viewBox: svg.getAttribute('viewBox'),
               wrapW: document.querySelector('#staffWrap').clientWidth,
               wrapH: document.querySelector('#staffWrap').clientHeight,
               clefs: [], sysH: window.__bogey.staff.geo.sysH, sp: window.__bogey.staff.geo.sp};
  t.querySelectorAll('.clef').forEach(c => {
    const b = c.getBBox();
    out.clefs.push({tr: c.getAttribute('transform'), y: +b.y.toFixed(1), h: +b.height.toFixed(1), x: +b.x.toFixed(1)});
  });
  return out;
}"""


def main():
    port = 8833
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 360, "height": 760})
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        pg.click("#startBtn")
        pg.wait_for_timeout(700)
        r = pg.evaluate(JS)
        b.close()
    print(json.dumps(r, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
