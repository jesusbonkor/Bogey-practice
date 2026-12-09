#!/usr/bin/env python3
"""글리프 기준점 조사 — glyphs.js 각 글리프의 bbox(오선 칸 단위)를 잰다."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import serve_bogey
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = """() => {
  const G = window.BOGEY_GLYPHS;
  const out = {};
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('width','400'); svg.setAttribute('height','400');
  document.body.appendChild(svg);
  for (const k in G) {
    const g = document.createElementNS('http://www.w3.org/2000/svg','g');
    g.setAttribute('transform','scale(0.001,-0.001)');
    const p = document.createElementNS('http://www.w3.org/2000/svg','path');
    p.setAttribute('d', G[k]);
    g.appendChild(p); svg.appendChild(g);
    const b = p.getBBox();
    out[k] = {x0: +(b.x).toFixed(1), x1: +(b.x+b.width).toFixed(1),
              y0: +(b.y).toFixed(1), y1: +(b.y+b.height).toFixed(1)};
    svg.removeChild(g);
  }
  return out;
}"""


def main():
    port = 8831
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        r = pg.evaluate(JS)
        b.close()
    # path 좌표는 y가 위로(+) 증가. 오선 한 칸=250 → 칸 단위로 환산해 출력
    for k, v in r.items():
        print("%-14s x %7.3f .. %7.3f   y %7.3f .. %7.3f  (sp)" % (
            k, v["x0"] / 250, v["x1"] / 250, -v["y1"] / 250, -v["y0"] / 250))


if __name__ == "__main__":
    main()
