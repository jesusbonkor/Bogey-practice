#!/usr/bin/env python3
"""한 마디의 음 데이터와 그려진 SVG 요소 좌표(그 단만)를 출력."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import serve_bogey
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = """(bar) => {
  const part = window.__bogey.state.part;
  const ev = window.__bogey.scoreData.parts[part].bars[bar-1];
  const g = window.__bogey.staff.geo;
  const info = g.bars[bar-1];
  const sysTop = info.sys * g.sysH, sysBot = sysTop + g.sysH;
  const t = document.querySelector('#staffTrack');
  const svg = t.querySelector('svg');
  const out = [];
  svg.querySelectorAll('.nh, .stem, .beam, .flag, .rest, .acc, .dot, .stac, .tie, .ledger line').forEach(el => {
    const b = el.getBBox();
    const cy = b.y + b.height / 2, cx = b.x + b.width / 2;
    if (cy < sysTop || cy > sysBot) return;
    if (cx < info.x0 - 30 || cx > info.x1 + 6) return;
    out.push({tag: el.tagName, cls: el.getAttribute('class') || '',
              x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1),
              tr: el.getAttribute('transform') || ''});
  });
  return {part, sp: +g.sp.toFixed(2), staffTop: +info.staffTop.toFixed(1), midY: +info.midY.toFixed(1),
          x0: +info.x0.toFixed(1), x1: +info.x1.toFixed(1), sys: info.sys, events: ev, els: out};
}"""


def main():
    bar = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    part = sys.argv[2] if len(sys.argv) > 2 else "tpt1"
    port = 8841
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 360, "height": 760})
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        pg.click("#startBtn"); pg.wait_for_timeout(600)
        pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(400)
        r = pg.evaluate(JS, bar)
        b.close()
    print("part=%s bar=%d sys=%d sp=%.2f staffTop=%.1f midY=%.1f x %.1f..%.1f" % (
        r["part"], bar, r["sys"], r["sp"], r["staffTop"], r["midY"], r["x0"], r["x1"]))
    print("events:")
    for e in r["events"]:
        print("   ", e)
    print("elements:")
    for el in r["els"]:
        print("   %-7s %-6s x %6.1f y %6.1f w %5.1f h %5.1f %s" % (
            el["tag"], el["cls"], el["x"], el["y"], el["w"], el["h"], el["tr"]))


if __name__ == "__main__":
    main()
