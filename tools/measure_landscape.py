#!/usr/bin/env python3
"""v16 가로 모드 측정: 오른쪽 단 줄끼리 겹치는지, 단추가 화면 밖으로 나가는지, 글자가 잘리는지."""
import os, sys, json

_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright
from tools.measure_buttons import SCALE_JS, MEASURE_JS  # noqa

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"

LAND_JS = """
() => {
  const R = s => { const el = document.querySelector(s); if (!el) return null;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return {l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom),
            w: Math.round(r.width), h: Math.round(r.height),
            sw: el.scrollWidth, cw: el.clientWidth, fs: cs.fontSize, disp: cs.display}; };
  const btn = id => { const el = document.getElementById(id); if (!el) return null;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return {id, t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right),
            sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight,
            fs: cs.fontSize, txt: el.textContent.trim().slice(0, 14)}; };
  const rect = el => { const r = el.getBoundingClientRect();
    return {l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom),
            sw: el.scrollWidth, cw: el.clientWidth, txt: el.textContent.trim().slice(0, 12), fs: getComputedStyle(el).fontSize}; };
  return {
    vw: innerWidth, vh: innerHeight, docW: document.documentElement.scrollWidth,
    docH: document.documentElement.scrollHeight,
    topbar: R('.topbar'), tabs: R('.tabs'), jump: R('.jump-row'), trans: R('.transport'),
    sheet: R('.sheet'), staff: R('#staffWrap'), sum: R('#sumPill'), nowMode: R('.now-mode'),
    btns: ['playBtn','stopBtn','repeatBtn','metroBtn'].map(btn),
    tabsEls: [...document.querySelectorAll('.tab')].map(rect),
    jumpEls: [...document.querySelectorAll('.jump')].map(rect),
    transEls: [...document.querySelectorAll('.transport button')].map(rect)
  };
}
"""


def overlap(a, b):
    if not a or not b:
        return 0
    ox = min(a["r"], b["r"]) - max(a["l"], b["l"])
    oy = min(a["b"], b["b"]) - max(a["t"], b["t"])
    return ox if (ox > 0 and oy > 0) else 0


def main():
    import serve_bogey
    serve_bogey.start(8813)
    bad_total = 0
    cases = [(480, 260), (500, 270), (568, 320), (640, 360), (740, 360), (400, 250)]
    for (w, h) in cases:
        for k in (1.0, 1.35):
            ctxs = None
            with sync_playwright() as p:
                b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
                pg = ctx.new_page()
                pg.goto(BASE, wait_until="load", timeout=20000)
                pg.wait_for_timeout(250)
                pg.click("#startBtn")
                pg.wait_for_timeout(700)
                if k != 1.0:
                    pg.evaluate(SCALE_JS, k)
                    pg.wait_for_timeout(200)
                d = pg.evaluate(LAND_JS)
                tag = f"{w}x{h} x{k}"
                probs = []
                for pair in (("topbar", "tabs"), ("tabs", "jump"), ("jump", "trans"), ("topbar", "jump"), ("tabs", "trans")):
                    ov = overlap(d[pair[0]], d[pair[1]])
                    if ov > 1:
                        probs.append(f"겹침 {pair[0]}~{pair[1]} {ov}px")
                # 오른쪽 단 요소끼리 (탭·점프·재생)
                groups = {"tabs": d["tabsEls"], "jump": d["jumpEls"], "trans": d["transEls"]}
                for gname, els in groups.items():
                    for e in els:
                        if e["b"] > d["vh"] + 1 or e["t"] < -1 or e["r"] > d["vw"] + 1 or e["l"] < -1:
                            probs.append(f"{gname} 화면밖 '{e['txt']}' {e['l']},{e['t']}..{e['r']},{e['b']} vp {d['vw']}x{d['vh']}")
                        if e["sw"] > e["cw"] + 1:
                            probs.append(f"{gname} 잘림 '{e['txt']}' {e['sw']}>{e['cw']} fs={e['fs']}")
                for bt in d["btns"]:
                    if bt["b"] > d["vh"] + 1 or bt["t"] < -1:
                        probs.append(f"{bt['id']} 화면밖 b={bt['b']} vh={d['vh']}")
                    if bt["sw"] > bt["cw"] + 1:
                        probs.append(f"{bt['id']} 잘림 {bt['sw']}>{bt['cw']} fs={bt['fs']} '{bt['txt']}'")
                    if bt["sh"] > bt["ch"] + 1:
                        probs.append(f"{bt['id']} 세로잘림 {bt['sh']}>{bt['ch']}")
                if d["sum"]["sw"] > d["sum"]["cw"] + 1:
                    probs.append(f"sum-pill 잘림 {d['sum']['sw']}>{d['sum']['cw']}")
                if d["docW"] > d["vw"] or d["docH"] > d["vh"]:
                    probs.append(f"문서넘침 {d['docW']}x{d['docH']} > {d['vw']}x{d['vh']}")
                if d["sheet"] and d["sheet"]["w"] < 0.70 * d["vw"]:
                    probs.append(f"악보폭 {d['sheet']['w']}/{d['vw']}={d['sheet']['w']/d['vw']*100:.1f}%")
                if d["staff"] and d["staff"]["h"] < 175:
                    probs.append(f"악보높이 {d['staff']['h']}")
                print(f"\n== {tag} rail={d['tabs']['w'] if False else ''} sheet={d['sheet']['w']}x{d['sheet']['h']} "
                      f"staff={d['staff']['h']} tabs[t={d['tabs']['t']},b={d['tabs']['b']}] "
                      f"jump[t={d['jump']['t']},b={d['jump']['b']}] trans[t={d['trans']['t']},b={d['trans']['b']}] "
                      f"prob={len(probs)}")
                for x in probs:
                    print("   !", x)
                bad_total += len(probs)
                if k == 1.0 and w in (500, 568, 640):
                    os.makedirs(os.path.join(HERE, "shots", "_measure"), exist_ok=True)
                    pg.screenshot(path=os.path.join(HERE, "shots", "_measure", f"land-{w}x{h}.png"))
                b.close()
    print("\n문제 %d건" % bad_total)
    return 0 if bad_total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
