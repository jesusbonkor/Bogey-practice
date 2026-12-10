#!/usr/bin/env python3
"""v20 셋잇단 괄호 기울기 실측 — 괄호 양끝 기울기·음표 윤곽·잉크 여유를 SVG 좌표로 잰다.
   (getBBox 는 요소 자기 좌표계이므로, 루트 SVG 좌표로 옮겨서 비교한다.)"""
import os, sys, time
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = r"""
() => {
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const geo = window.__bogey.staff.geo, sp = geo.sp;
  const root = svg.getScreenCTM().inverse();
  function B(el) {
    const r = el.getBBox(), m = root.multiply(el.getScreenCTM());
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    [[r.x, r.y], [r.x + r.width, r.y], [r.x, r.y + r.height], [r.x + r.width, r.y + r.height]].forEach(([x, y]) => {
      const p = new DOMPoint(x, y).matrixTransform(m);
      x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
    });
    return {x0, x1, y0, y1};
  }
  const ov = (a, b) => Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 0.05 &&
                        Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 0.05;
  const SELS = ['.stem', '.beam', '.nh', '.ledger', '.bl', '.rest', '.dot', '.acc', '.mark', '.ending', '.dyn', '.bar-no', '.marc', '.stac', '.tie'];
  const others = [];
  SELS.forEach(s => svg.querySelectorAll(s).forEach(el => others.push({k: s, b: B(el)})));
  const nhsAll = [...svg.querySelectorAll('.nh')].map(el => ({el, b: B(el)}));
  const vb = svg.viewBox.baseVal;
  const trips = [...svg.querySelectorAll('.trip')].map(grp => {
    const txt = grp.querySelector('text');
    const bt = B(txt);
    const m = root.multiply(grp.getScreenCTM());
    const x0 = +grp.dataset.x0, x1 = +grp.dataset.x1, y0 = +grp.dataset.y0, y1 = +grp.dataset.y1;
    const slope = +grp.dataset.slope;
    const p0 = new DOMPoint(x0, y0).matrixTransform(m), p1 = new DOMPoint(x1, y1).matrixTransform(m);
    // 같은 단 안에서, 괄호 폭 안에 중심이 있는 음표 머리들
    const sys = grp.closest('.sys');
    const notes = nhsAll.filter(q => sys && q.el.closest('.sys') === sys)
                        .map(q => q.b)
                        .filter(n => { const cx = (n.x0 + n.x1) / 2; return cx > p0.x - 1 && cx < p1.x + 1; })
                        .sort((a, b) => a.x0 - b.x0);
    const cy = notes.map(n => (n.y0 + n.y1) / 2);
    const cx = notes.map(n => +((n.x0 + n.x1) / 2).toFixed(1));
    const cyR = cy.map(v => +v.toFixed(1));
    const rise = cy.length > 1 ? cy[cy.length - 1] - cy[0] : 0;
    let minGap = 1e9;
    notes.forEach(n => {
      const cx = (n.x0 + n.x1) / 2;
      const yl = p0.y + (slope * (p1.y - p0.y < 0 ? -1 : 1)) * 0 + (p1.y - p0.y) * ((cx - p0.x) / (p1.x - p0.x));
      const g = (n.y0 - yl) / sp;
      if (g < minGap) minGap = g;
    });
    let hits = 0, hs = [];
    [...grp.querySelectorAll('path')].map(B).forEach(p => others.forEach(o => {
      if (ov(p, o.b)) { hits++; if (hs.length < 3) hs.push(o.k); }
    }));
    others.forEach(o => { if (ov(bt, o.b)) { hits++; if (hs.length < 3) hs.push('text:' + o.k); } });
    const topSp = +((Math.min(p0.y, p1.y) - bt.height / 2 - bt.y0 + bt.height / 2) - 0).toFixed(1);
    // 오선 맨 윗줄과 괄호(tick 끝포함) 사이 틈
    const sl = sys ? [...sys.querySelectorAll('.sl line')].map(l => B(l)) : [];
    const staffTop = sl.length ? Math.min(...sl.map(l => l.y0)) : null;
    const lowY = Math.max(p0.y, p1.y) + 0.5 * sp;
    const staffGapSp = staffTop === null ? null : +((staffTop - lowY) / sp).toFixed(2);
    return {x0: +p0.x.toFixed(1), x1: +p1.x.toFixed(1), y0: +p0.y.toFixed(1), y1: +p1.y.toFixed(1),
            dy: +(p1.y - p0.y).toFixed(1), slope: +slope.toFixed(3),
            notes: notes.length, riseSp: +(rise / sp).toFixed(2),
            nx: cx, ny: cyR, txtX: +((bt.x0 + bt.x1) / 2).toFixed(1),
            minGapSp: +minGap.toFixed(2), staffGapSp, hits, hs,
            txtY: +bt.y0.toFixed(1), txtTop: +bt.y0.toFixed(1)};
  });
  return {sp: +sp.toFixed(2), inkTop: +geo.inkTop.toFixed(2), inkBot: +geo.inkBot.toFixed(2),
          sysH: +geo.sysH.toFixed(1), n: trips.length, vbH: +vb.height.toFixed(1), trips};
}
"""


def _nocache(pg):
    def h(route):
        u = route.request.url
        route.continue_(url=u + ("&" if "?" in u else "?") + "cb=%d" % int(time.time() * 1000))
    pg.route("**/*.js*", h)
    pg.route("**/*.css*", h)


def main():
    sys.path.insert(0, HERE)
    import serve_bogey
    serve_bogey.start(8813)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for w, h in [(360, 760), (500, 235), (385, 162)]:
            for part in ["euph1", "tbn", "tuba", "tpt1"]:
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
                print(f"== {w}x{h} {part}: sp={d.get('sp')} ink={d.get('inkTop')}..{d.get('inkBot')} vbH={d.get('vbH')} n={d.get('n')}")
                for t in d.get("trips", []):
                    print("   ", t)
                if errs:
                    print("   ERROR", errs[:3])
                ctx.close()
        b.close()


if __name__ == "__main__":
    main()
