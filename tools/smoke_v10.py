#!/usr/bin/env python3
"""v10 손검사 — 도돌이 기본 고정·전체 반복 1/2/3/계속 버튼·회차 이음매."""
import sys, time
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8815/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

serve_bogey.start(8815)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": 360, "height": 760}, device_scale_factor=2, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console " + m.text) if m.type == "error" else None)
    pg.goto(BASE, wait_until="load", timeout=20000)
    pg.click("#startBtn")
    pg.wait_for_timeout(700)
    print("button:", pg.evaluate("() => [document.querySelector('#repeatNum').textContent, document.querySelector('#repeatBtn').className, document.querySelector('#repeatBtn').getAttribute('aria-pressed')]"))
    print("formBars:", pg.evaluate("() => window.__bogey.formBars().length"))
    print("state:", pg.evaluate("() => ({rc: window.__bogey.state.repeatCount, bars: window.__bogey.P.bars.length, passLen: window.__bogey.P.passLen})"))
    # cycle
    for i in range(5):
        pg.click("#repeatBtn")
        pg.wait_for_timeout(120)
        print("after click", i + 1, pg.evaluate("() => [window.__bogey.state.repeatCount, document.querySelector('#repeatNum').textContent, document.querySelector('#repeatBtn').className]"))
    pg.screenshot(path="/workspace/work/bogey-practice-web/shots/smoke-v10-btn.png")

    # 회차 이음매: 마지막 마디(44)에서 2회 재생 시작
    pg.evaluate("""() => { const g = window.__bogey; g.state.countIn=false; g.state.tempo=1; g.state.repeatCount=2;
        g.buildEvents(); g.start(44); }""")
    t0 = time.time()
    trace = []
    while time.time() - t0 < 4.2:
        trace.append(pg.evaluate("() => { const g=window.__bogey; return [g.roundAt(g.A.ctx.currentTime), g.P.round, g.curBar(), document.querySelector('#repeatNum').textContent]; }"))
        pg.wait_for_timeout(120)
    seen = []
    for t in trace:
        if not seen or seen[-1] != t:
            seen.append(t)
    for s in seen:
        print("trace", s)
    print("stopAt-startT:", pg.evaluate("() => +(window.__bogey.P.stopAt - window.__bogey.P.startT).toFixed(2)"), "expect", round(67 * 4 * 60 / 112, 2))
    pg.screenshot(path="/workspace/work/bogey-practice-web/shots/smoke-v10-round2.png")
    pg.evaluate("() => window.__bogey.stop(true)")
    print("errors:", errs[:5])
    b.close()
