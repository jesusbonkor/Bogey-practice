#!/usr/bin/env python3
"""음악 진행 검수 — 예비박·도돌이·점프·총보 쪽 따라가기·메트로놈."""
import sys
import time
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
        pg = b.new_page(viewport={"width": 360, "height": 760})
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

        # ── 오선 파트보: 데이터 정합성(모든 마디가 16분음표 16칸을 빈틈·겹침 없이 채움)
        bad = pg.evaluate("""() => {
            const S = window.__bogey.scoreData, out = [];
            for (const pid in S.parts) {
                const bars = S.parts[pid].bars;
                for (let i = 0; i < bars.length; i++) {
                    let t = 0, sum = 0;
                    for (const it of bars[i]) {
                        if (it[1] !== t) out.push([pid, i + 1, 'gap', it[1], t]);
                        t += it[2]; sum += it[2];
                    }
                    if (sum !== 16) out.push([pid, i + 1, 'sum', sum]);
                }
            }
            return out.slice(0, 8);
        }""")
        say("파트보 데이터: 44마디 × 6파트가 4박을 정확히 채움", not bad, bad)

        # ── 재생을 따라 재생선이 움직이고 단이 자동으로 넘어감
        def wait_until(js, ms=12000, step=150):
            t0 = time.time()
            while (time.time() - t0) * 1000 < ms:
                if pg.evaluate(js):
                    return True
                pg.wait_for_timeout(step)
            return False

        pg.evaluate("() => window.__bogey.stop(true)")
        pg.wait_for_timeout(150)
        pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = false; g.state.repeat = true;
            document.querySelector('.part[data-part=\\"tpt1\\"]').click();
            g.state.tempo = 1; g.ui_tempo && g.ui_tempo();
            g.buildEvents(); g.start(1); }""")
        pg.wait_for_timeout(600)
        a = pg.evaluate("() => window.__bogey.score()")
        pg.wait_for_timeout(900)
        b2 = pg.evaluate("() => window.__bogey.score()")
        say("재생선이 한 마디 안에서 오른쪽으로 움직임",
            a["bar"] == 1 and b2["bar"] == 1 and b2["playhead"][0] > a["playhead"][0] + 2,
            (a["bar"], a["playhead"][0], b2["playhead"][0]))
        ok = wait_until("() => window.__bogey.score().bar >= 3")
        c = pg.evaluate("() => window.__bogey.score()")
        say("2마디 지나면 다음 단으로 자동 넘김", ok and c["sys"] == 1 and "-" in c["transform"],
            (c["bar"], c["sys"], c["transform"]))
        say("지금 마디가 파트보에서 강조됨", c["onIndex"] == c["bar"] - 1, (c["onIndex"], c["bar"]))
        pg.screenshot(path="/workspace/work/bogey-practice-web/shots/score-playing.png")

        # ── 도돌이: 18마디 뒤 3마디로 돌아가면 파트보도 그 단으로
        pg.evaluate("""() => { const g = window.__bogey; g.stop(true); g.state.countIn = false;
            g.state.tempo = 1; g.buildEvents(); g.start(18); }""")
        ok = wait_until("() => window.__bogey.score().bar === 3")
        r = pg.evaluate("() => window.__bogey.score()")
        say("도돌이(18→3) 때 파트보도 3마디 단으로 되돌아감",
            ok and r["bar"] == 3 and r["sys"] == 1 and r["onIndex"] == 2, (r["bar"], r["sys"], r["onIndex"]))
        pg.evaluate("() => window.__bogey.stop(true)")

        say("콘솔 오류 없음", not errs, errs[:3])
        b.close()
    print("\n" + ("모두 통과" if not fails else f"실패 {len(fails)}건:\n- " + "\n- ".join(fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
