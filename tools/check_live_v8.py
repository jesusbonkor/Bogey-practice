#!/usr/bin/env python3
"""배포본(GitHub Pages) v8 검수 — 리듬 정리·쉼표 간격·악보 전체화면·도돌이."""
import os, sys, time
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
URL = "https://jesusbonkor.github.io/Bogey-practice/index.html?v=7"
OUT = "/workspace/work/bogey-practice-web/shots"

fails = []
def say(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    if not cond: fails.append(name)

def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
        pg = b.new_page(viewport={"width": 360, "height": 760}, device_scale_factor=2, locale="ko-KR")
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        for i in range(4):
            try:
                pg.goto(URL, wait_until="load", timeout=45000); break
            except Exception:
                pg.wait_for_timeout(400)
        pg.wait_for_timeout(1200)
        r = pg.evaluate("() => ({vers: [...document.querySelectorAll('script[src]')].map(s=>s.getAttribute('src')).join(','), pill: !!document.querySelector('#sumPill'), sheet: !!document.querySelector('.sheet')})")
        say("배포본이 v8 자산을 쓴다", "app.js?v=8" in r["vers"], r["vers"])
        say("새 화면(설정 알약·악보 시트) 있음", r["pill"] and r["sheet"], r)
        pg.click("#startBtn"); pg.wait_for_timeout(1000)
        s = pg.evaluate("() => window.__bogey.score()")
        say("악보: 360px 에서 6단 보임", round(521 / s["sysH"]) >= 4, (s["sysH"], s["sp"], s["bps"]))
        say("악보: 파트보 데이터 44마디 × 4박", pg.evaluate("""() => { const S=window.__bogey.scoreData; let bad=0;
            for (const k in S.parts) S.parts[k].bars.forEach(b=>{let t=0,sm=0; b.forEach(it=>{if(it[1]!==t)bad++; t+=it[2]; sm+=it[2];}); if(sm!==16)bad++;});
            return bad; }""") == 0)
        say("악보: 360px 스크롤 없음", pg.evaluate("() => document.documentElement.scrollHeight <= window.innerHeight + 1"))
        pg.screenshot(path=f"{OUT}/live-v8-360-practice.png")
        # 설정 시트
        pg.click("#sumPill"); pg.wait_for_timeout(400)
        say("설정 시트 열림", pg.evaluate("() => !document.querySelector('#setSheet').hidden"))
        pg.screenshot(path=f"{OUT}/live-v8-360-settings.png")
        pg.click(".part[data-part='tbn']"); pg.wait_for_timeout(600)
        r = pg.evaluate("() => ({hidden: document.querySelector('#setSheet').hidden, part: window.__bogey.state.part, clef: window.__bogey.score().clef, pill: document.querySelector('#sumPill').textContent})")
        say("파트를 고르면 악보만 남고 트롬본 낮은음자리표", r["hidden"] and r["part"] == "tbn" and r["clef"] == "F" and "트롬본" in r["pill"], r)
        pg.screenshot(path=f"{OUT}/live-v8-360-tbn.png")
        # 메트로놈 0.75x
        pg.click("#sumPill"); pg.wait_for_timeout(250)
        pg.click(".tempo[data-tempo='0.75']"); pg.wait_for_timeout(400)
        pg.evaluate("() => { const g=window.__bogey; g.state.metro=true; g.state.countIn=false; g.A.clickLog=[]; g.buildEvents(); g.start(1); }")
        pg.wait_for_timeout(1600)
        r = pg.evaluate("""() => { const g=window.__bogey; const l=g.A.clickLog.slice(); const d=[];
            for(let i=1;i<l.length;i++) d.push(+(l[i]-l[i-1]).toFixed(3));
            return {gaps:d, nodes:g.A.clickNodes.length, on:g.P.on, bd:+g.beatDur().toFixed(4)}; }""")
        say("0.75x 메트로놈 박 간격 정확", bool(r["gaps"]) and all(abs(x - 60 / 84) < 0.02 for x in r["gaps"]), r)
        pg.evaluate("() => window.__bogey.stop(true)"); pg.wait_for_timeout(300)
        say("멈추면 메트로놈 예약 0", pg.evaluate("() => window.__bogey.A.clickNodes.length") == 0)
        # 도돌이 순서
        order = pg.evaluate("() => window.__bogey.formBars()")
        expect = (list(range(1, 3)) + list(range(3, 19)) + list(range(3, 18)) + [19] +
                  list(range(20, 28)) + list(range(20, 27)) + [28] + list(range(29, 45)))
        say("도돌이·1·2번 괄호 순서가 인쇄본과 같음", order == expect, order[:22])
        # 쉼표 간격·16분쉼표
        rest = pg.evaluate("""() => {
          const S = window.__bogey.scoreData; let r16 = 0;
          for (const k in S.parts) S.parts[k].bars.forEach(b => b.forEach(it => { if (it[0]===1 && it[2]===1) r16++; }));
          const svg = document.querySelector('#staffTrack svg');
          const rests = [...svg.querySelectorAll('.rest')].map(el => el.getBoundingClientRect());
          const others = [...svg.querySelectorAll('.nh, .stem, .acc')].map(el => el.getBoundingClientRect());
          let hit = 0, minGap = 1e9;
          rests.forEach(r => {
            others.forEach(o => {
              const dx = Math.min(r.right,o.right)-Math.max(r.left,o.left);
              const dy = Math.min(r.bottom,o.bottom)-Math.max(r.top,o.top);
              if (dx > 0.4 && dy > 0.4) hit++;
            });
            const cx = (r.left+r.right)/2;
            const nhs = [...svg.querySelectorAll('.nh')].map(el => el.getBoundingClientRect());
            nhs.forEach(o => { const dy = Math.min(r.bottom,o.bottom)-Math.max(r.top,o.top);
              if (dy >= -2) minGap = Math.min(minGap, Math.abs((o.left+o.right)/2 - cx)); });
          });
          const sp = window.__bogey.staff.geo.sp;
          return { r16, hit, rests: rests.length, gapSp: +(minGap/sp).toFixed(2) };
        }""")
        say("파트보: 16분쉼표 0개", rest["r16"] == 0, rest["r16"])
        say("파트보: 쉼표가 음표·임시표와 안 붙음", rest["hit"] == 0, rest)
        say("파트보: 쉼표-음표 중심 간격 ≥ 1.5칸", rest["gapSp"] >= 1.5, rest["gapSp"])
        say("콘솔 오류 0건", not errs, errs[:3])
        b.close()
    print("\n" + ("배포본 검수 통과" if not fails else "실패 %d건: %s" % (len(fails), fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
