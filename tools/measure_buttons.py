#!/usr/bin/env python3
"""v16 측정용: 여러 화면 폭·글자 배율에서 단추가 잘리는지 잰다.

삼성 인터넷의 '글자 크기'는 페이지의 모든 글자를 배율로 키운다. 여기서는 각 요소의
계산된 font-size에 배율을 곱해 같은 상황을 만든 뒤, 단추마다
scrollWidth <= clientWidth 인지 확인한다.
"""
import os, sys, json

_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

SCALE_JS = """
(k) => {
  const els = [...document.querySelectorAll('body *')];
  const snap = els.map(el => [el, parseFloat(getComputedStyle(el).fontSize)]);
  snap.forEach(([el, fs]) => {
    if (!fs) return;
    el.style.setProperty('font-size', (fs * k).toFixed(2) + 'px', 'important');
  });
  return els.length;
}
"""

# 모든 보이는 단추·알약·탭·점프
MEASURE_JS = """
() => {
  const out = [];
  const sels = '.tab, .jump, .transport button, #sumPill, .play-btn, .stop-btn, .tg, .part, .mode, .tempo, .pg-btn, .zoom-btn, .mix-btns button, .mix-reset, .set-close, .set-done, .now-part, .now-bar, .mark-tag, .topbar-t, .set-label';
  document.querySelectorAll(sels).forEach(el => {
    if (el.closest('[hidden]')) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) return;
    out.push({
      sel: el.className || el.id,
      txt: (el.textContent || '').trim().slice(0, 18),
      sw: el.scrollWidth, cw: el.clientWidth,
      sh: el.scrollHeight, ch: el.clientHeight,
      fs: cs.fontSize, w: Math.round(r.width), h: Math.round(r.height),
      clipX: el.scrollWidth > el.clientWidth + 1,
      clipY: el.scrollHeight > el.clientHeight + 1 && cs.overflow === 'hidden',
      right: Math.round(r.right), vw: window.innerWidth
    });
  });
  const de = document.documentElement;
  return {vw: window.innerWidth, vh: window.innerHeight,
          docW: de.scrollWidth, docH: de.scrollHeight, items: out};
}
"""


def main(sizes, scales, shot_dir=None, only=None):
    import serve_bogey
    serve_bogey.start(8813)
    problems = 0
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for (w, h) in sizes:
            for k in scales:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
                pg = ctx.new_page()
                pg.goto(BASE, wait_until="load", timeout=20000)
                pg.wait_for_timeout(300)
                pg.click("#startBtn")
                pg.wait_for_timeout(700)
                if k != 1.0:
                    pg.evaluate(SCALE_JS, k)
                    pg.wait_for_timeout(250)
                res = pg.evaluate(MEASURE_JS)
                bad = [i for i in res["items"] if i["clipX"] or i["clipY"]]
                tag = f"{w}x{h} x{k}"
                flag = "" if (not bad and res["docW"] <= res["vw"]) else "  <<< 문제"
                print(f"\n== {tag} docW={res['docW']} vw={res['vw']} docH={res['docH']} vh={res['vh']} "
                      f"buttons={len(res['items'])} bad={len(bad)}{flag}")
                for i in bad:
                    print(f"   CLIP {i['sel']} '{i['txt']}' sw={i['sw']}>cw={i['cw']} fs={i['fs']} w={i['w']}")
                if res["docW"] > res["vw"]:
                    print(f"   DOC OVERFLOW {res['docW']} > {res['vw']}")
                problems += len(bad) + (1 if res["docW"] > res["vw"] else 0)
                if shot_dir:
                    os.makedirs(shot_dir, exist_ok=True)
                    pg.screenshot(path=os.path.join(shot_dir, f"m-{w}x{h}-x{k}.png"))
                ctx.close()
        b.close()
    print("\n문제 %d건" % problems)
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sizes = [(280, 560), (320, 560), (360, 640)]
    scales = [1.0, 1.35, 1.5]
    if len(sys.argv) > 1 and sys.argv[1] == "land":
        sizes = [(500, 280), (568, 320), (640, 360)]
    sys.exit(main(sizes, scales, shot_dir=os.path.join(HERE, "shots", "_measure")))
