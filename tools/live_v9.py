import sys
sys.path.insert(0, '/workspace/work/bogey-practice-web')
from playwright.sync_api import sync_playwright

URL = "https://jesusbonkor.github.io/Bogey-practice/index.html?v=9"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/bogey-practice-web/shots"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=3, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(URL, wait_until="load", timeout=60000)
    pg.click("#startBtn")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{OUT}/live-v9-360-practice.png")
    pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/live-v9-360-staff.png")
    # 트롬본 · 유포늄1 셋잇단
    pg.click("#sumPill"); pg.wait_for_timeout(300)
    pg.click(".part[data-part='tbn']"); pg.wait_for_timeout(600)
    pg.screenshot(path=f"{OUT}/live-v9-360-tbn.png")
    pg.click("#sumPill"); pg.wait_for_timeout(300)
    pg.click(".part[data-part='euph1']"); pg.wait_for_timeout(600)
    pg.evaluate("() => window.__bogey.staffPlace(20)")
    pg.wait_for_timeout(500)
    pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/live-v9-euph1-bar20.png")
    info = pg.evaluate("""() => {
      const S = window.__bogey.scoreData, out = [];
      for (const pid in S.parts) {
        S.parts[pid].bars.forEach((bar, i) => {
          let t = 0; bar.forEach(it => t += it[2]);
          if (Math.abs(t - 16) > 0.02) out.push([pid, i + 1, +t.toFixed(2)]);
        });
      }
      return { bad: out.slice(0, 5), n: out.length,
               ver: [...document.querySelectorAll('script')].map(s => s.src).filter(s => s.indexOf('?v=') > 0).map(s => s.split('?v=')[1]) };
    }""")
    print("live bar-sum problems:", info["n"], info["bad"])
    print("live asset versions:", info["ver"])
    print("console errors:", errs[:3])
    b.close()
