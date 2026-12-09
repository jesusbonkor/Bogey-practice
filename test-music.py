#!/usr/bin/env python3
"""음악 진행 검수 — 예비박·도돌이·점프·총보 쪽 따라가기·메트로놈."""
import sys
from playwright.sync_api import sync_playwright
import serve_bogey

BASE = "http://127.0.0.1:8814/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
fails = []

def say(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    if not cond: fails.append(name)

def goto(pg, url):
    for i in range(4):
        try: return pg.goto(url, wait_until="load", timeout=15000)
        except Exception:
            try: pg.goto("about:blank")
            except Exception: pass
            pg.wait_for_timeout(200)

def main():
    serve_bogey.start(8814)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
        pg = b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        goto(pg, BASE); pg.click("#startBtn"); pg.wait_for_timeout(350)

        # 전체 길이 = 66마디 × 4박
        r = pg.evaluate("""() => { const g=window.__bogey; g.state.countIn=false; g.buildEvents();
            g.start(1); const d=g.P.stopAt-g.P.startT; g.stop(true);
            return {dur:d, bars:g.P.bars.length}; }""")
        say("반복 형식 전체 길이 66마디", r["bars"] == 66, r["bars"])
        say("전체 길이 ≈ 141.4초", abs(r["dur"] - 66 * 4 * 60 / 112) < 0.25, round(r["dur"], 2))

        # 예비박: countIn 켜면 첫 소리가 4박 뒤
        r = pg.evaluate("""() => { const g=window.__bogey; g.state.countIn=true; g.buildEvents(); g.start(1);
            const lead=g.P.startT-g.A.ctx.currentTime; g.stop(true);
            return +lead.toFixed(2); }""")
        say("예비박 4박(≈2.14초)+여유", 2.0 < r < 2.6, r)

        # 도돌이: 18마디 다음은 3마디
        r = pg.evaluate("""() => { const g=window.__bogey; g.state.countIn=false; g.buildEvents();
            const bs=g.P.bars; return {i17:bs[17], i18:bs[18], i19:bs[19], e:bs[bs.length-1]}; }""")
        say("A 도돌이 18→3", r["i17"] == 18 and r["i18"] == 3, r)
        say("마지막 마디 44", r["e"] == 44, r)

        # 점프 → 총보 쪽 따라가기
        pg.click(".jump[data-label='B']"); pg.wait_for_timeout(700)
        pg.click(".tab[data-tab='score']"); pg.wait_for_timeout(700)
        r = pg.evaluate("""() => ({pg: document.querySelector('#pgText').textContent,
            img: document.querySelector('#scoreImg').getAttribute('src'),
            now: document.querySelector('#scoreNow').textContent})""")
        say("재생 중 총보가 지금 쪽(3쪽)으로 따라감", r["pg"].startswith("3 /") and "page-3" in r["img"] and "지금" in r["now"], r)

        # 메트로놈 켜기
        pg.click(".tab[data-tab='practice']"); pg.wait_for_timeout(200)
        pg.click("#metroBtn"); pg.wait_for_timeout(120)
        say("메트로놈 토글 켜짐", pg.evaluate("()=>window.__bogey.state.metro") == True,
            pg.evaluate("()=>document.querySelector('#metroBtn').className"))

        # 빠르기 변경 중 재생 유지
        pg.evaluate("()=>window.__bogey.stop(true)"); pg.wait_for_timeout(150)
        pg.click("#playBtn"); pg.wait_for_timeout(1500)
        before = pg.evaluate("()=>({on:window.__bogey.P.on, bar:window.__bogey.curBar()})")
        pg.click(".tempo[data-tempo='0.75']"); pg.wait_for_timeout(1200)
        after = pg.evaluate("()=>({on:window.__bogey.P.on, bar:window.__bogey.curBar(), bd:window.__bogey.beatDur()})")
        say("빠르기 바꿔도 계속 재생", before["on"] and after["on"], (before, after))
        say("빠르기 바꾼 뒤 그 자리에서 이어짐", abs((after["bar"] or 0) - (before["bar"] or 0)) <= 3, (before["bar"], after["bar"]))

        pg.evaluate("()=>window.__bogey.stop(true)")
        # 뮤트가 재생 중 즉시 반영되는지 (버스 게인)
        pg.evaluate("()=>{const g=window.__bogey; g.state.mode='all'; g.state.mute.tpt1=true; g.applyMix();}")
        pg.wait_for_timeout(250)
        g = pg.evaluate("()=>window.__bogey.A.bus.tpt1.gain.value")
        pg.evaluate("()=>{window.__bogey.state.mute.tpt1=false; window.__bogey.applyMix();}")
        say("음소거 즉시 반영", g < 0.001, g)

        say("콘솔 오류 없음", not errs, errs[:3])
        b.close()
    print("\n" + ("모두 통과" if not fails else f"실패 {len(fails)}건:\n- " + "\n- ".join(fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
