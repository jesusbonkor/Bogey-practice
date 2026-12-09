#!/usr/bin/env python3
"""겹침 진단 — 마디 18·27·44의 마지막 음표 잉크와 마디줄/도돌이표 잉크의 간격 (SVG 좌표)."""
import sys, json
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8816/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

JS = """() => {
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  const sr = svg.getBoundingClientRect();
  const vb = svg.viewBox.baseVal;
  const sc = sr.width / vb.width;
  const ux = (r) => (r.left - sr.left) / sc;       // client→user x
  const rig = (r) => (r.right - sr.left) / sc;
  const uy = (r) => (r.top - sr.top) / sc;
  const out = { sp: +sp.toFixed(3), scale: +sc.toFixed(4), bars: [] };
  [18, 27, 44].forEach(bar => {
    const info = geo.bars[bar - 1];
    const sysTop = info.sys * geo.sysH, sysBot = sysTop + geo.sysH;
    const els = [...svg.querySelectorAll('.nh, .dot, .rest, .acc, .stem, .flag, .stac, .marc, .tie, .beam, .bl')];
    let noteRight = -1e9, noteRightKind = '';
    let blLeft = 1e9, blRight = -1e9;
    els.forEach(e => {
      const r = e.getBoundingClientRect();
      if (!r.width && !r.height) return;
      const top = uy(r);
      if (top < sysTop || top > sysBot) return;         // 다른 단(같은 x 대의 다른 마디)은 건너뜀
      const cls = e.getAttribute('class') || '';
      // 이 마디 오른쪽 끝에 선 마디줄(도돌이표·끝마디줄)만
      if (cls === 'bl' && Math.abs(rig(r) - info.x1) < 1.6) { blLeft = Math.min(blLeft, ux(r)); blRight = Math.max(blRight, rig(r)); return; }
      // 이 마디 안의 잉크만
      if (ux(r) >= info.x0 - 0.5 && rig(r) <= info.x1 + 0.5) {
        if (rig(r) > noteRight) { noteRight = rig(r); noteRightKind = cls; }
      }
    });
    out.bars.push({ bar: bar, x0: +info.x0.toFixed(1), x1: +info.x1.toFixed(1), usable: +info.usable.toFixed(1),
      noteRight: +noteRight.toFixed(2), kind: noteRightKind,
      blLeft: blLeft < 1e8 ? +blLeft.toFixed(2) : null, blRight: blRight > -1e8 ? +blRight.toFixed(2) : null,
      marginSp: blLeft < 1e8 ? +((blLeft - noteRight) / sp).toFixed(2) : null });
  });
  return out;
}"""

serve_bogey.start(8816)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 360, "height": 760}, device_scale_factor=2, locale="ko-KR")
    pg = ctx.new_page()
    pg.goto(BASE, wait_until="load", timeout=20000)
    pg.click("#startBtn")
    pg.wait_for_timeout(700)
    for pid in ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]:
        pg.click("#sumPill"); pg.wait_for_timeout(180)
        pg.click(".part[data-part='%s']" % pid); pg.wait_for_timeout(420)
        print(pid, json.dumps(pg.evaluate(JS), ensure_ascii=False))
    b.close()
