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

        # ── 도돌이·1번/2번 괄호: 인쇄 총보(‖:3 · :‖18 / 1.18 · 2.19 ‖:20 · :‖27 / 1.27 · 2.28)와 같은 순서인지
        order = pg.evaluate("() => window.__bogey.formBars()")
        expect = (list(range(1, 3)) + list(range(3, 19)) + list(range(3, 18)) + [19] +
                  list(range(20, 28)) + list(range(20, 27)) + [28] + list(range(29, 45)))
        say("재생 순서가 인쇄본 도돌이·1·2번 괄호와 정확히 같음(66마디)", order == expect,
            [i for i, (a, b) in enumerate(zip(order, expect)) if a != b][:5])
        say("1번 괄호(18) 뒤 3마디로 되돌아감", order[order.index(18) + 1] == 3, order[16:21])
        say("1번 괄호(27) 뒤 20마디로 되돌아감", order[order.index(27) + 1] == 20, order[33:38])
        say("1번 괄호는 첫 회차에만, 2번 괄호는 두 번째에만",
            order.count(18) == 1 and order.count(19) == 1 and order.count(27) == 1 and order.count(28) == 1,
            (order.count(18), order.count(19), order.count(27), order.count(28)))
        rp = pg.evaluate("() => ({s: window.__bogey.scoreData.repeatStarts, e: window.__bogey.scoreData.repeatEnds, e1: window.__bogey.scoreData.ending1, e2: window.__bogey.scoreData.ending2})")
        say("파트보 도돌이표 위치 = 인쇄본(‖:3·20, :‖18·27)", rp["s"] == [3, 20] and rp["e"] == [18, 27], rp)
        say("파트보 1·2번 괄호 위치 = 인쇄본(18/19, 27/28)", rp["e1"] == [18, 27] and rp["e2"] == [19, 28], rp)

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
        pg.click("#sumPill"); pg.wait_for_timeout(200)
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
                        // 셋잇단은 1.333칸이라 반올림 오차가 남는다 → 0.01칸까지 허용
                        if (Math.abs(it[1] - t) > 0.01) out.push([pid, i + 1, 'gap', it[1], +t.toFixed(3)]);
                        t += it[2]; sum += it[2];
                    }
                    if (Math.abs(sum - 16) > 0.01) out.push([pid, i + 1, 'sum', +sum.toFixed(3)]);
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
        pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = false; g.state.repeatCount = 1;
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

        # ── 전체 연습 반복(회차): 1회차가 끝나면 이음매 없이 2회차 1마디로
        print("\n== 전체 연습 반복(회차) ==")
        pg.evaluate("""() => { const g = window.__bogey; g.stop(true); g.state.countIn = false;
            g.state.tempo = 1; g.state.metro = false; g.state.repeatCount = 2;
            g.buildEvents(); g.start(44); }""")
        r = pg.evaluate("""() => ({ rounds: window.__bogey.P.rounds,
            len: +(window.__bogey.P.stopAt - window.__bogey.P.startT).toFixed(2),
            label: document.querySelector('#repeatNum').textContent.trim() })""")
        say("2회 재생 = 1회차 1마디 + 2회차 66마디(67마디)",
            r["rounds"] == 2 and abs(r["len"] - 67 * 4 * 60 / 112) < 0.2, r)
        ok = wait_until("() => window.__bogey.roundAt(window.__bogey.A.ctx.currentTime) === 1", 7000)
        pg.wait_for_timeout(320)
        c = pg.evaluate("""() => ({ on: window.__bogey.P.on, bar: window.__bogey.curBar(),
            label: document.querySelector('#repeatNum').textContent.trim(),
            barText: document.querySelector('#barText').textContent }) """)
        say("44마디 뒤 2회차 1마디로 이어짐(멈추지 않음)", ok and c["on"] and c["bar"] in (1, 2), c)
        say("재생 중 버튼에 회차 표시(2/2회)", c["label"].endswith("2/2회"), c["label"])
        c2 = pg.evaluate("() => ({ round: window.__bogey.roundAt(window.__bogey.A.ctx.currentTime), prog: document.querySelector('#progFill').style.width })")
        say("2회차도 처음부터 다시 연주(악보 위치 1마디·진행률 초기화)",
            c2["round"] == 1 and float(c2["prog"].rstrip('%')) < 15, c2)
        pg.evaluate("() => window.__bogey.stop(true)")
        r = pg.evaluate("() => ({ on: window.__bogey.P.on, label: document.querySelector('#repeatNum').textContent.trim() })")
        say("멈추면 남은 회차도 바로 취소", (not r["on"]) and r["label"].endswith("2회"), r)
        pg.screenshot(path="/workspace/work/bogey-practice-web/shots/score-rounds.png")

        # 계속 모드 = 끝없이 반복
        pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = false;
            g.state.repeatCount = 0; g.buildEvents(); g.start(44); }""")
        r = pg.evaluate("""() => ({ inf: window.__bogey.P.rounds === Infinity,
            stop: window.__bogey.P.stopAt === Infinity,
            label: document.querySelector('#repeatNum').textContent.trim() })""")
        say("계속 = 회차 제한 없음·끝 시각 없음", r["inf"] and r["stop"], r)
        ok = wait_until("() => window.__bogey.roundAt(window.__bogey.A.ctx.currentTime) === 1", 7000)
        pg.wait_for_timeout(320)
        c = pg.evaluate("() => [window.__bogey.P.on, document.querySelector('#repeatNum').textContent.trim(), window.__bogey.curBar()]")
        say("계속 모드도 1회차 뒤 2회차로 이어짐", ok and c[0] and c[1].endswith("2회째") and c[2] in (1, 2), c)
        pg.evaluate("() => window.__bogey.stop(true)")
        # 재생 중 1회로 바꾸면 지금 회차는 끝까지 연주하고 멈춘다
        pg.evaluate("""() => { const g = window.__bogey; g.state.repeatCount = 0;
            g.buildEvents(); g.start(44); }""")
        wait_until("() => window.__bogey.roundAt(window.__bogey.A.ctx.currentTime) === 1", 7000)
        pg.wait_for_timeout(300)
        pg.click("#repeatBtn")            # 계속 → 1회
        pg.wait_for_timeout(200)
        r = pg.evaluate("""() => { const g = window.__bogey;
            return { rc: g.state.repeatCount, rounds: g.P.rounds, on: g.P.on,
                     label: document.querySelector('#repeatNum').textContent.trim(),
                     stopIn: +(g.P.stopAt - g.A.ctx.currentTime).toFixed(1) }; }""")
        say("재생 중 1회로 바꾸면 지금 회차를 끝까지 하고 멈춤(즉시 끊기지 않음)",
            r["rc"] == 1 and r["rounds"] == 1 and r["on"] and 120 < r["stopIn"] < 145, r)
        pg.evaluate("() => window.__bogey.stop(true)")
        pg.evaluate("() => { const g = window.__bogey; g.state.repeatCount = 1; g.repeatLabel(); }")

        say("콘솔 오류 없음", not errs, errs[:3])

        # ── 메트로놈: 느린 빠르기에서도 예약이 새지 않는지
        print("\n== 메트로놈(느린 빠르기) ==")
        pg.evaluate("""() => { const g = window.__bogey; g.stop(true);
            g.state.metro = true; g.state.countIn = false; g.state.tempo = 1; }""")
        pg.wait_for_timeout(120)
        # 1) 1.0x 재생 → 예약된 클릭이 예고 범위(0.22초) 안쪽만인지
        pg.evaluate("""() => { const g = window.__bogey; g.A.clickLog = []; g.buildEvents(); g.start(1); }""")
        pg.wait_for_timeout(900)
        r = pg.evaluate("""() => { const g = window.__bogey;
            return { nodes: g.A.clickNodes.length, beat: g.P.metroBeat, log: g.A.clickLog.slice() }; }""")
        say("메트로놈: 미리 전부 예약하지 않음(예약 3개 이하)", r["nodes"] <= 3, r["nodes"])
        # 2) 재생 중 0.75x 로 느리게 → 옛 빠르기 클릭이 남지 않는지
        pg.evaluate("() => { window.__bogey.A.clickLog = []; }")
        pg.click("#sumPill"); pg.wait_for_timeout(200)
        pg.click(".tempo[data-tempo='0.75']")
        pg.wait_for_timeout(1500)
        r = pg.evaluate("""() => { const g = window.__bogey;
            const log = g.A.clickLog.slice();
            const d = []; for (let i = 1; i < log.length; i++) d.push(+(log[i] - log[i-1]).toFixed(3));
            return { on: g.P.on, bd: +g.beatDur().toFixed(4), nodes: g.A.clickNodes.length,
                     gaps: d, log: log.length }; }""")
        say("0.75x 로 바꿔도 재생 계속", r["on"], r)
        say("0.75x 메트로놈 박 간격 = 0.7143초", bool(r["gaps"]) and all(abs(x - 60 / 84) < 0.02 for x in r["gaps"]), r["gaps"][:6])
        say("0.75x 에서 옛 클릭이 겹치지 않음(간격에 반박 없음)", bool(r["gaps"]) and min(r["gaps"]) > 0.5, (r["gaps"][:6], r["nodes"]))
        # 3) 0.85x 로 또 바꿔 보고, 멈춘 뒤 예약이 비는지
        pg.evaluate("() => { window.__bogey.A.clickLog = []; }")
        pg.click("#sumPill"); pg.wait_for_timeout(200)
        pg.click(".tempo[data-tempo='0.85']")
        pg.wait_for_timeout(1200)
        r = pg.evaluate("""() => { const g = window.__bogey; const log = g.A.clickLog.slice();
            const d = []; for (let i = 1; i < log.length; i++) d.push(+(log[i] - log[i-1]).toFixed(3));
            return { gaps: d, bd: +g.beatDur().toFixed(4) }; }""")
        say("0.85x 메트로놈 박 간격 = 0.6303초", bool(r["gaps"]) and all(abs(x - 0.6303) < 0.02 for x in r["gaps"]), r["gaps"][:6])
        pg.click("#playBtn"); pg.wait_for_timeout(250)
        after = pg.evaluate("() => ({ on: window.__bogey.P.on, nodes: window.__bogey.A.clickNodes.length })")
        say("멈추면 예약된 클릭이 남지 않음", (not after["on"]) and after["nodes"] == 0, after)
        pg.wait_for_timeout(900)
        r = pg.evaluate("() => ({ nodes: window.__bogey.A.clickNodes.length, on: window.__bogey.P.on })")
        say("멈춘 뒤 1초 지나도 클릭이 되살아나지 않음", r["nodes"] == 0 and not r["on"], r)
        # 4) 메트로놈 켠 채 예비박·정지
        pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = true; g.state.tempo = 0.75; }""")
        pg.click("#playBtn"); pg.wait_for_timeout(500)
        pg.click("#playBtn"); pg.wait_for_timeout(300)
        r = pg.evaluate("() => ({ nodes: window.__bogey.A.clickNodes.length, on: window.__bogey.P.on })")
        say("예비박 중 멈춰도 클릭이 남지 않음", r["nodes"] == 0 and not r["on"], r)
        pg.evaluate("""() => { const g = window.__bogey; g.state.metro = false; g.state.countIn = false; g.state.tempo = 1; }""")
        say("메트로놈 검수 중 콘솔 오류 없음", not errs, errs[:3])
        b.close()
    print("\n" + ("모두 통과" if not fails else f"실패 {len(fails)}건:\n- " + "\n- ".join(fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
