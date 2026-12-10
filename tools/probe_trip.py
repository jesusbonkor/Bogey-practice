#!/usr/bin/env python3
"""셋잇단 '3' 실측 — SVG 사용자 좌표(getBBox)로 .trip 이 기둥·빔·음표와 겹치는지."""
import os, sys
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = """
() => {
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const g = window.__bogey.staff.geo, sp = g.sp;
  const B = el => { const r = el.getBBox(); return {x0: r.x, x1: r.x + r.width, y0: r.y, y1: r.y + r.height}; };
  const barOf = b => { for (const q of g.bars) if (b.x0 >= q.x0 - 4 && b.x1 <= q.x1 + 4) return q.bar; return -1; };
  const staffOf = b => { for (const q of g.bars) if (b.x0 >= q.x0 - 4 && b.x1 <= q.x1 + 4) return q.staffTop; return null; };
  const trips = [...svg.querySelectorAll('.trip')];
  const others = [];
  ['.stem', '.beam', '.nh', '.ledger', '.bl', '.rest', '.dot', '.acc', '.mark', '.ending', '.dyn'].forEach(sel => {
    [...svg.querySelectorAll(sel)].forEach(el => others.push({k: sel, b: B(el)}));
  });
  const ov = (a, b) => Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 0.05 &&
                        Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 0.05;
  const hits = [];
  const info = trips.map((grp, i) => {
    const txt = grp.querySelector('text'), paths = [...grp.querySelectorAll('path')];
    const bt = B(txt);
    others.forEach(o => { if (ov(bt, o.b)) hits.push({bar: barOf(bt), k: o.k, kind: 'text', t: [+bt.x0.toFixed(1), +bt.y0.toFixed(1), +bt.x1.toFixed(1), +bt.y1.toFixed(1)], o: [+o.b.x0.toFixed(1), +o.b.y0.toFixed(1), +o.b.x1.toFixed(1), +o.b.y1.toFixed(1)]}); });
    paths.forEach(p => { const bp = B(p); others.forEach(o => { if (ov(bp, o.b)) hits.push({bar: barOf(bp), k: o.k, kind: 'path'}); }); });
    // 자기 괄호와 '3' 은 서로 겹치면 안 된다
    paths.forEach(p => { if (ov(B(p), bt)) hits.push({bar: barOf(bt), k: 'own-path', kind: 'text'}); });
    const st = staffOf(bt);
    return {bar: barOf(bt), txt: bt, '3': txt.textContent,
            topSp: st === null ? null : +((bt.y0 - st) / sp).toFixed(2),
            botSp: st === null ? null : +((bt.y1 - st) / sp).toFixed(2),
            wSp: +((bt.x1 - bt.x0) / sp).toFixed(2), hSp: +((bt.y1 - bt.y0) / sp).toFixed(2)};
  });
  const vb = svg.viewBox.baseVal;
  const clipped = info.filter(q => q.txt.y0 < 0 || q.txt.y1 > vb.height);
  return {sp: +sp.toFixed(2), sysH: +g.sysH.toFixed(1), slots: g.slots, inkTop: +g.inkTop.toFixed(2),
          inkBot: +g.inkBot.toFixed(2), fit: +g.fitSp.toFixed(2), n: trips.length,
          hits: hits.length, hs: hits.slice(0, 12), clipped: clipped.length, info};
}
"""


def _nocache(pg):
    """개발 중 캐시된 옛 JS를 쓰지 않게 — 모든 ?v= 요청에 임의 꼬리를 붙인다."""
    import time as _t
    def h(route):
        u = route.request.url
        route.continue_(url=u + ("&cb=%d" % int(_t.time() * 1000) if "?" in u else "?cb=%d" % int(_t.time() * 1000)))
    pg.route("**/*.js*", h)
    pg.route("**/*.css*", h)


def main():
    sys.path.insert(0, HERE)
    import serve_bogey
    serve_bogey.start(8813)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for part in ["euph1", "tbn", "tuba", "tpt1"]:
            for w, h in [(360, 760), (500, 235), (385, 162)]:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=3,
                                    locale="ko-KR", is_mobile=(w < 400), has_touch=True)
                pg = ctx.new_page()
                _nocache(pg)
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.goto(BASE, wait_until="load")
                pg.click("#startBtn")
                pg.wait_for_timeout(500)
                pg.click("#sumPill"); pg.wait_for_timeout(250)
                pg.click(".part[data-part='%s']" % part); pg.wait_for_timeout(500)
                d = pg.evaluate(JS)
                print(part, w, h, {k: d.get(k) for k in ("sp", "sysH", "slots", "inkTop", "inkBot", "fit", "n", "hits", "clipped")})
                if d.get("hs"):
                    print("   hits", d["hs"])
                for q in d.get("info", []):
                    print("    ", q)
                if errs:
                    print("   ERROR", errs[:3])
                ctx.close()
        b.close()


if __name__ == "__main__":
    main()
