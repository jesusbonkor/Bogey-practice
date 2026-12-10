#!/usr/bin/env python3
"""배포본(v20) 실제 확인 — 라이브 페이지에서 괄호 기울기가 음표 윤곽을 따라가는지, 겹침 0·잘림 0."""
import os, sys
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://jesusbonkor.github.io/Bogey-practice/"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
JS = """() => {
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const sp = window.__bogey.staff.geo.sp;
  const B = el => { const r = el.getBBox(); return {x0:r.x,x1:r.x+r.width,y0:r.y,y1:r.y+r.height}; };
  const ov = (a,b) => Math.min(a.x1,b.x1)-Math.max(a.x0,b.x0) > 0.05 && Math.min(a.y1,b.y1)-Math.max(a.y0,b.y0) > 0.05;
  const others = [];
  ['.stem','.beam','.nh','.ledger','.bl','.rest','.dot','.acc','.mark','.ending','.dyn','.bar-no'].forEach(s =>
    svg.querySelectorAll(s).forEach(el => others.push({k:s,b:B(el)})));
  let hits = [], n = 0, clip = 0, rows = [];
  svg.querySelectorAll('.trip').forEach(g => {
    n++;
    const t = g.querySelector('text'), bt = B(t), sys = g.closest('.sys');
    const x0 = +g.dataset.x0, y0 = +g.dataset.y0, x1 = +g.dataset.x1, y1 = +g.dataset.y1;
    const slope = +g.dataset.slope;
    const nh = [...sys.querySelectorAll('.nh')].map(B)
      .filter(q => { const cx = (q.x0 + q.x1) / 2; return cx > x0 + sp*0.4 && cx < x1 - sp*0.4; })
      .sort((a,b) => a.x0 - b.x0).map(q => (q.y0 + q.y1)/2);
    const rise = nh.length > 1 ? nh[nh.length-1] - nh[0] : 0;
    rows.push({bar: sys.dataset.bars, slope: +slope.toFixed(3), riseSp: +(rise/sp).toFixed(2),
               okDir: Math.abs(rise) < sp*0.4 ? Math.abs(slope) < 0.005 : Math.sign(slope) === Math.sign(rise)});
    others.forEach(o => { if (ov(bt,o.b)) hits.push({k:o.k}); });
    g.querySelectorAll('path').forEach(p => others.forEach(o => { if (ov(B(p),o.b)) hits.push({k:o.k,kind:'path'}); }));
    if (bt.y0 < 0 || bt.y1 > svg.viewBox.baseVal.height) clip++;
  });
  const src = [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')).join(',');
  return {v: (src.match(/v=(\\d+)/) || [])[1], sp: +sp.toFixed(2), trips: n, hits: hits.length,
          hs: hits.slice(0,6), clip: clip, rows: rows, okDir: rows.every(r => r.okDir)};
}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for w, h, tag in [(360, 760, "360x760"), (385, 162, "385x162")]:
        for part in ["euph1", "tbn", "tuba"]:
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR",
                                is_mobile=(w < 400), has_touch=True)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE, wait_until="load", timeout=30000)
            pg.click("#startBtn"); pg.wait_for_timeout(500)
            pg.click("#sumPill"); pg.wait_for_timeout(250)
            pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
            d = pg.evaluate(JS)
            print(tag, part, {k: d.get(k) for k in ("v", "sp", "trips", "hits", "clip", "okDir")},
                  d.get("rows"), d.get("hs"), errs[:2])
            ctx.close()
    b.close()
