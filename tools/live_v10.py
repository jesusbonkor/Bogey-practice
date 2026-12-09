#!/usr/bin/env python3
"""배포본 v10 검수 — 실제 주소에서 도돌이 기본·전체 반복 버튼·18/27마디 도돌이표 간격."""
import sys, time
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright

URL = "https://jesusbonkor.github.io/Bogey-practice/index.html?v=10"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/bogey-practice-web/shots"

GAP_JS = """() => {
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  const sr = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal;
  const sc = sr.width / vb.width;
  const ux = r => (r.left - sr.left) / sc, rig = r => (r.right - sr.left) / sc, uy = r => (r.top - sr.top) / sc;
  const out = [];
  [18, 27].forEach(bar => {
    const info = geo.bars[bar - 1], sysTop = info.sys * geo.sysH, sysBot = sysTop + geo.sysH;
    let nr = -1e9, kind = '', bl = 1e9;
    svg.querySelectorAll('.nh, .dot, .rest, .acc, .stem, .flag, .stac, .marc, .tie, .beam, .bl').forEach(e => {
      const r = e.getBoundingClientRect(); if (!r.width && !r.height) return;
      const t = uy(r); if (t < sysTop || t > sysBot) return;
      const c = e.getAttribute('class') || '';
      if (c === 'bl') { if (Math.abs(rig(r) - info.x1) < 1.6) bl = Math.min(bl, ux(r)); return; }
      if (ux(r) >= info.x0 - 0.5 && rig(r) <= info.x1 + 0.5) { if (rig(r) > nr) { nr = rig(r); kind = c; } }
    });
    out.push({ bar: bar, marginSp: +((bl - nr) / sp).toFixed(2), kind: kind });
  });
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=3, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console " + m.text) if m.type == "error" else None)
    pg.goto(URL, wait_until="load", timeout=60000)
    pg.wait_for_timeout(800)
    print("title:", pg.title())
    pg.click("#startBtn"); pg.wait_for_timeout(1200)
    print("button:", pg.evaluate("() => [document.querySelector('#repeatNum').textContent.trim(), document.querySelector('#repeatBtn').className]"))
    print("form:", pg.evaluate("() => [window.__bogey.formBars().length, window.__bogey.P.passLen, window.__bogey.state.repeatCount]"))
    pg.screenshot(path=f"{OUT}/live-v10-360-practice.png")
    seq = []
    for _ in range(4):
        pg.click("#repeatBtn"); pg.wait_for_timeout(140)
        seq.append(pg.evaluate("() => document.querySelector('#repeatNum').textContent.trim()"))
    print("cycle:", seq)
    gaps = []
    for pid in ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]:
        pg.click("#sumPill"); pg.wait_for_timeout(200)
        pg.click(".part[data-part='%s']" % pid); pg.wait_for_timeout(450)
        gaps += pg.evaluate(GAP_JS)
    print("gaps:", gaps, "min:", min(g["marginSp"] for g in gaps))
    # 회차 이음매 (44마디 → 2회차 1마디)
    pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = false; g.state.tempo = 1;
        g.state.repeatCount = 2; g.buildEvents(); g.start(44); }""")
    t0 = time.time(); ok = False
    while time.time() - t0 < 8:
        if pg.evaluate("() => window.__bogey.roundAt(window.__bogey.A.ctx.currentTime) === 1"):
            ok = True; break
        pg.wait_for_timeout(150)
    pg.wait_for_timeout(320)
    print("round2:", ok, pg.evaluate("() => [document.querySelector('#repeatNum').textContent.trim(), window.__bogey.curBar(), window.__bogey.P.on]"))
    pg.evaluate("() => window.__bogey.stop(true)")
    print("errors:", errs[:5])
    b.close()
