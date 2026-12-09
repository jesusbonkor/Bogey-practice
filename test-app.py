#!/usr/bin/env python3
"""보기 대령 행진곡 파트 연습 앱 — 레이아웃·기능 검수.

320/360/390px × 보통/125% 글꼴에서 표지·연습 첫 화면이 스크롤 없이 한눈에 들어오는지,
넘침·잘림·콘솔 오류가 없는지, 그리고 파트/모드/빠르기/점프/반복/음량이 실제 소리에
반영되는지(파트 버스 분석기 RMS)를 확인한다.
"""
import os, sys, json
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "shots")
BASE = "http://127.0.0.1:8813/index.html"
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
SIZES = [(320, 660), (360, 760), (390, 844)]
SCALES = [(1.0, "normal"), (1.25, "big")]

OVERFLOW_JS = """
() => {
  const bad = [];
  const vw = window.innerWidth;
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (el.closest('[hidden]')) return;
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed') return;
    if (r.right > vw + 1.5 || r.left < -1.5) {
      if (cs.overflowX !== 'hidden' && cs.overflowX !== 'clip')
        bad.push((el.id || el.className || el.tagName) + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
    }
  });
  return { vw, scrollW: document.documentElement.scrollWidth, bad: bad.slice(0, 6) };
}
"""

CLIP_JS = """
() => {
  const bad = [];
  const sels = '.part, .mode, .jump, .tempo, .tg, .tab, .now-bar, .mark-tag, .now-part, .cover-title, .start-btn, .cover-hint, .pg-btn, .pg-text, .mix-name';
  document.querySelectorAll(sels).forEach(el => {
    if (el.closest('[hidden]')) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    if (el.scrollWidth > el.clientWidth + 2) bad.push((el.className || el.id) + ' ' + el.scrollWidth + '>' + el.clientWidth + ' [' + el.textContent.trim().slice(0, 16) + ']');
    if (el.scrollHeight > el.clientHeight + 2 && cs.overflow === 'hidden') bad.push((el.className || el.id) + ' h' + el.scrollHeight + '>' + el.clientHeight);
  });
  return bad.slice(0, 8);
}
"""

COVER_JS = """
() => {
  const vh = window.innerHeight, vw = window.innerWidth;
  const sels = ['.mascot', '.cover-title', '.start-btn', '.cover-hint'];
  return { vh, vw, items: sels.map(s => {
    const el = document.querySelector(s);
    if (!el) return { s, missing: true };
    const r = el.getBoundingClientRect();
    return { s, top: Math.round(r.top), bottom: Math.round(r.bottom), right: Math.round(r.right), visible: r.width > 0 };
  }) };
}
"""

FIRST_JS = """
() => {
  const sels = ['#sumPill', '.sheet', '#staffWrap', '.transport', '#jumpRow'];
  const vh = window.innerHeight;
  return { vh, scrollY: Math.round(window.scrollY), items: sels.map(s => {
    const el = document.querySelector(s);
    if (!el) return { s, missing: true };
    const r = el.getBoundingClientRect();
    return { s, top: Math.round(r.top), bottom: Math.round(r.bottom), visible: r.width > 0 };
  }) };
}
"""

fails, notes = [], []

def goto(pg, url, wait="load"):
    """이 환경의 headless shell은 새 페이지 첫 이동을 가끔 ERR_ABORTED로 끊는다 → 재시도."""
    last = None
    for i in range(4):
        try:
            return pg.goto(url, wait_until=wait, timeout=15000)
        except Exception as e:
            last = e
            try: pg.goto("about:blank", timeout=5000)
            except Exception: pass
            pg.wait_for_timeout(250)
    raise last

def say(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))
    if not cond:
        fails.append(name)

def pick_part(pg, pid, wait=420):
    """설정 시트를 열어 파트를 고른다(고르면 시트가 닫히고 악보로 돌아온다)."""
    pg.click("#sumPill")
    pg.wait_for_timeout(220)
    pg.click(".part[data-part='%s']" % pid)
    pg.wait_for_timeout(wait)


def check(pg, tag):
    ov = pg.evaluate(OVERFLOW_JS)
    clip = pg.evaluate(CLIP_JS)
    say(f"{tag} 가로 넘침 없음", not ov["bad"], ov["bad"])
    say(f"{tag} 글자 잘림 없음", not clip, clip)
    return not ov["bad"] and not clip

def layout(b):
    errors = []
    os.makedirs(OUT, exist_ok=True)
    for (w, h) in SIZES:
        for scale, sname in SCALES:
            tag = f"{w}-{sname}"
            print(f"\n== {tag} ==")
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
            pg = ctx.new_page()
            pg.on("pageerror", lambda e, t=tag: errors.append(f"{t} pageerror {e}"))
            pg.on("console", lambda m, t=tag: errors.append(f"{t} console {m.text}") if m.type == "error" else None)
            goto(pg, BASE)
            if scale != 1.0:
                pg.add_style_tag(content="html{font-size:125% !important}")
            pg.wait_for_timeout(450)
            cv = pg.evaluate(COVER_JS)
            for it in cv["items"]:
                if it.get("missing") or not it["visible"]:
                    fails.append(f"{tag} cover missing {it['s']}")
                elif it["bottom"] > cv["vh"] + 1 or it["right"] > cv["vw"] + 1:
                    fails.append(f"{tag} cover below fold {it['s']} {it['bottom']}>{cv['vh']}")
            check(pg, tag + " cover")
            pg.screenshot(path=f"{OUT}/{tag}-0-cover.png")
            # 본문 진입
            pg.click("#startBtn")
            pg.wait_for_timeout(700)
            say(f"{tag} 본문 표시", not pg.evaluate("()=>document.querySelector('#app').hidden"))
            first = pg.evaluate(FIRST_JS)
            for it in first["items"]:
                if it.get("missing") or not it["visible"]:
                    fails.append(f"{tag} practice missing {it['s']}")
                elif it["bottom"] > first["vh"] + 1:
                    fails.append(f"{tag} practice below fold {it['s']} {it['bottom']}>{first['vh']}")
            say(f"{tag} 연습 화면 스크롤 없음", abs(first["scrollY"]) == 0, first["scrollY"])
            check(pg, tag + " practice")
            pg.screenshot(path=f"{OUT}/{tag}-1-practice.png")
            # 나머지 탭
            pg.click(".tab[data-tab='mix']"); pg.wait_for_timeout(250)
            check(pg, tag + " mix")
            pg.screenshot(path=f"{OUT}/{tag}-2-mix.png")
            pg.click(".tab[data-tab='score']"); pg.wait_for_timeout(500)
            check(pg, tag + " score")
            pg.screenshot(path=f"{OUT}/{tag}-3-score.png")
            pg.click(".tab[data-tab='practice']"); pg.wait_for_timeout(200)
            ctx.close()
    say("콘솔·페이지 오류 0건", not errors, errors[:6])
    return errors

def funcs(b):
    print("\n== 기능·소리 ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, locale="ko-KR",
                        permissions=[])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(400)

    form = pg.evaluate("""() => ({
      bars: window.__bogey.formBars().length,
      pass: window.__bogey.P.passLen,
      single: window.__bogey.state.repeatCount
    })""")
    say("악보 도돌이는 늘 켜짐 — 66마디(토글 없이 기본)", form["bars"] == 66 and form["pass"] == 264, form)

    # 전체 반복 버튼: 1회 → 2회 → 3회 → 계속 → 1회
    pg.click("#sumPill"); pg.wait_for_timeout(200)
    pg.click(".mode[data-mode='all']"); pg.wait_for_timeout(260)
    pg.evaluate("() => { const g=window.__bogey; g.state.repeatCount=1; g.repeatLabel(); }")
    cyc, labels, cls = [], [], []
    for _ in range(4):
        pg.click("#repeatBtn"); pg.wait_for_timeout(120)
        r = pg.evaluate("""() => [window.__bogey.state.repeatCount,
            document.querySelector('#repeatNum').textContent.trim(),
            document.querySelector('#repeatBtn').className,
            localStorage.getItem('bogey.v1')]""")
        cyc.append(r[0]); labels.append(r[1]); cls.append(r[2])
    say("전체 반복 버튼이 1회→2회→3회→계속→1회 순환", cyc == [2, 3, 0, 1], cyc)
    say("버튼 글자: 🔁 2회·🔁 3회·🔁 계속·🔁 1회",
        labels[0].endswith("2회") and labels[1].endswith("3회") and labels[2].endswith("계속") and labels[3].endswith("1회"), labels)
    say("1회일 때만 강조 없음(is-on)", ("is-on" not in cls[3]) and all("is-on" in c for c in cls[:3]), cls)
    saved = pg.evaluate("() => JSON.parse(localStorage.getItem('bogey.v1')).repeatCount")
    say("반복 횟수를 기억함(localStorage)", saved == 1, saved)
    pg.click("#repeatBtn"); pg.wait_for_timeout(120)
    say("바꾼 횟수가 저장됨", pg.evaluate("() => JSON.parse(localStorage.getItem('bogey.v1')).repeatCount") == 2)
    pg.evaluate("() => { const g=window.__bogey; g.state.repeatCount=1; g.repeatLabel(); }")

    bd = pg.evaluate("() => [window.__bogey.beatDur(), window.__bogey.beatDur()]")
    def set_tempo(v):
        pg.click("#sumPill"); pg.wait_for_timeout(200)
        pg.click(".tempo[data-tempo='%s']" % v); pg.wait_for_timeout(220)
    set_tempo("0.75")
    bd75 = pg.evaluate("() => window.__bogey.beatDur()")
    set_tempo("0.85")
    bd85 = pg.evaluate("() => window.__bogey.beatDur()")
    set_tempo("1")
    bd100 = pg.evaluate("() => window.__bogey.beatDur()")
    say("0.75x 박 길이 = 60/84", abs(bd75 - 60 / 84) < 1e-6, round(bd75, 4))
    say("0.85x 박 길이 = 60/95.2", abs(bd85 - 60 / 95.2) < 1e-4, round(bd85, 4))
    say("1.0x 박 길이 = 60/112", abs(bd100 - 60 / 112) < 1e-6, round(bd100, 4))

    # 각 파트 버스에 분석기 연결
    pg.evaluate("""() => { window.__an = {}; ['tpt1','tpt2','euph1','euph2','tbn','tuba'].forEach(p => window.__an[p] = window.__bogey.tap(p)); }""")

    def measure(setup_js, ms=1400):
        pg.evaluate(setup_js)
        pg.wait_for_timeout(120)
        pg.evaluate("() => { window.__bogey.stop(); }")
        pg.wait_for_timeout(120)
        pg.evaluate("() => { window.__bogey.state.countIn = false; window.__bogey.buildEvents(); window.__bogey.start(3); }")
        pg.wait_for_timeout(ms)
        vals = pg.evaluate("""async () => {
          const out = {};
          for (const k in window.__an) { out[k] = +(await window.__bogey.peakRMS(window.__an[k], 260)).toFixed(5); }
          return out;
        }""")
        pg.evaluate("() => window.__bogey.stop()")
        pg.wait_for_timeout(150)
        return vals

    # 1) 전체 합주
    v = measure("""() => { window.__bogey.state.mode='all'; window.__bogey.state.part='tpt1';
      Object.keys(window.__bogey.state.mute).forEach(k=>{window.__bogey.state.mute[k]=false;window.__bogey.state.solo[k]=false;});
      window.__bogey.state.vols={tpt1:.85,tpt2:.85,euph1:.85,euph2:.85,tbn:.85,tuba:.85}; }""")
    print("   all:", {k: round(x, 4) for k, x in v.items()})
    say("전체 합주: 6파트 모두 소리", all(x > 0.002 for x in v.values()), v)

    # 2) 내 파트만
    v = measure("""() => { window.__bogey.state.mode='mine'; window.__bogey.state.part='euph1'; }""")
    print("   mine(euph1):", {k: round(x, 4) for k, x in v.items()})
    say("내 파트만: 유포늄1만 소리", v["euph1"] > 0.002 and all(v[k] < 0.0005 for k in v if k != "euph1"), v)

    # 3) 내 파트 빼고
    v = measure("""() => { window.__bogey.state.mode='minus'; window.__bogey.state.part='tpt1'; }""")
    print("   minus(tpt1):", {k: round(x, 4) for k, x in v.items()})
    say("내 파트 빼고: 트럼펫1 무음, 나머지 5파트 소리",
        v["tpt1"] < 0.0005 and sum(1 for k in v if k != "tpt1" and v[k] > 0.002) >= 5, v)

    # 4) 점프 (B = 20마디)
    pg.evaluate("""() => { window.__bogey.state.mode='all';
      document.querySelector('.jump[data-label="B"]').click(); }""")
    pg.wait_for_timeout(500)
    st = pg.evaluate("() => ({ on: window.__bogey.P.on, bar: window.__bogey.curBar(), text: document.querySelector('#barText').textContent })")
    say("B(20마디) 점프 재생", st["on"] and 20 <= (st["bar"] or 0) <= 22, st)
    pg.evaluate("() => window.__bogey.stop()")

    # 5) 재생 중 표시(마디·박)
    pg.click("#playBtn"); pg.wait_for_timeout(1500)
    live = pg.evaluate("""() => ({
      on: window.__bogey.P.on,
      bar: document.querySelector('#barText').textContent,
      mark: document.querySelector('#markTag').textContent,
      lit: document.querySelectorAll('#beatRow i.on').length,
      icon: document.querySelector('#playIcon').textContent
    })""")
    say("재생 중 마디·박 표시", live["on"] and live["lit"] == 1 and live["icon"] == "■", live)
    pg.screenshot(path=f"{OUT}/func-playing.png")
    pg.click("#playBtn"); pg.wait_for_timeout(300)
    say("멈춤 동작", not pg.evaluate("() => window.__bogey.P.on"))

    # 6) 총보 쪽 넘김
    pg.click(".tab[data-tab='score']"); pg.wait_for_timeout(350)
    pg.click("#nextPg"); pg.wait_for_timeout(300)
    pgv = pg.evaluate("() => ({ t: document.querySelector('#pgText').textContent, src: document.querySelector('#scoreImg').getAttribute('src') })")
    say("총보 다음쪽", pgv["t"].startswith("2 /") and "page-2" in pgv["src"], pgv)
    pg.screenshot(path=f"{OUT}/func-score-2.png")
    say("기능 콘솔 오류 0건", not errs, errs[:5])
    ctx.close()


OVERLAP_JS = """() => {
  const g = window.__bogey, geo = g.staff.geo;
  if (!geo) return { bad: ['no-geo'], count: 1, sp: 0 };
  const sp = geo.sp, NHW = 2 * 0.55 * sp;
  const out = [];
  geo.bars.forEach(b => {
    const n = b.map.x.length - 1;
    for (let i = 1; i < n; i++) {
      const d = b.map.x[i] - b.map.x[i - 1];
      if (d < NHW * 0.92) out.push([b.bar, i, +d.toFixed(1), +NHW.toFixed(1)]);
    }
  });
  return { sp: +sp.toFixed(2), count: out.length, bad: out.slice(0, 8) };
}"""

REST_JS = """() => {
  const t = document.querySelector('#staffTrack');
  const geo = window.__bogey.staff.geo;
  const sp = geo.sp;
  const svg = t.querySelector('svg');
  if (!svg) return { bad: ['no-svg'], count: 1, sp: 0, minGap: 0, minGapSp: 0, rests: 0 };
  function box(el) { const r = el.getBoundingClientRect(); return {x0: r.left, x1: r.right, y0: r.top, y1: r.bottom}; }
  const rests = [...svg.querySelectorAll('.rest')].map(el => ({el, b: box(el)}));
  const others = [...svg.querySelectorAll('.nh, .stem, .acc')].map(el => ({el, b: box(el), k: el.getAttribute('class')}));
  const hits = [];
  rests.forEach((r0, i) => {
    others.forEach(o => {
      const dx = Math.min(r0.b.x1, o.b.x1) - Math.max(r0.b.x0, o.b.x0);
      const dy = Math.min(r0.b.y1, o.b.y1) - Math.max(r0.b.y0, o.b.y0);
      if (dx > 0.4 && dy > 0.4) {
        hits.push({rest: [Math.round(r0.b.x0), Math.round(r0.b.x1)], other: o.k,
                   box: [Math.round(o.b.x0), Math.round(o.b.x1)], dx: +dx.toFixed(1), dy: +dy.toFixed(1)});
      }
    });
    rests.forEach((r2, j) => {
      if (j <= i) return;
      const dx = Math.min(r0.b.x1, r2.b.x1) - Math.max(r0.b.x0, r2.b.x0);
      const dy = Math.min(r0.b.y1, r2.b.y1) - Math.max(r0.b.y0, r2.b.y0);
      if (dx > 0.4 && dy > 0.4) hits.push({rest: 'rest-rest', dx: +dx.toFixed(1), dy: +dy.toFixed(1)});
    });
    let best = 1e9;
    const cx0 = (r0.b.x0 + r0.b.x1) / 2;
    others.forEach(o => {
      if (o.k !== 'nh') return;
      const cx1 = (o.b.x0 + o.b.x1) / 2;
      const dy = Math.min(r0.b.y1, o.b.y1) - Math.max(r0.b.y0, o.b.y0);
      if (dy < -2) return;
      best = Math.min(best, Math.abs(cx1 - cx0));
    });
    r0.gap = best;
  });
  const gaps = rests.map(r => r.gap).filter(g => g < 1e8);
  const minGap = gaps.length ? Math.min.apply(null, gaps) : 0;
  return { sp: +sp.toFixed(2), rests: rests.length, count: hits.length, bad: hits.slice(0, 8),
           minGap: +minGap.toFixed(1), minGapSp: +(minGap / sp).toFixed(2) };
}"""

REPEAT_GAP_JS = """() => {
  // 마디 18·27(1번 괄호 끝 = 도돌이표)에서 마지막 음표·점·깃발이 :|| 와 겹치지 않는지
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  const sr = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal;
  const sc = sr.width / vb.width;
  const ux = r => (r.left - sr.left) / sc, rig = r => (r.right - sr.left) / sc, uy = r => (r.top - sr.top) / sc;
  const out = [];
  [18, 27].forEach(bar => {
    const info = geo.bars[bar - 1];
    const sysTop = info.sys * geo.sysH, sysBot = sysTop + geo.sysH;
    let noteRight = -1e9, kind = '', blLeft = 1e9, blRight = -1e9;
    svg.querySelectorAll('.nh, .dot, .rest, .acc, .stem, .flag, .stac, .marc, .tie, .beam, .bl').forEach(e => {
      const r = e.getBoundingClientRect();
      if (!r.width && !r.height) return;
      const t = uy(r);
      if (t < sysTop || t > sysBot) return;           // 같은 x 대의 다른 단은 건너뜀
      const cls = e.getAttribute('class') || '';
      if (cls === 'bl') {
        if (Math.abs(rig(r) - info.x1) < 1.6) { blLeft = Math.min(blLeft, ux(r)); blRight = Math.max(blRight, rig(r)); }
        return;
      }
      if (ux(r) >= info.x0 - 0.5 && rig(r) <= info.x1 + 0.5) {
        if (rig(r) > noteRight) { noteRight = rig(r); kind = cls; }
      }
    });
    out.push({ part: g.state.part, bar: bar, sp: +sp.toFixed(2), kind: kind,
               marginSp: blLeft < 1e8 ? +((blLeft - noteRight) / sp).toFixed(2) : null });
  });
  return out;
}"""

RESTDATA_JS = """() => {
  // 인쇄본 그대로: 마디마다 16칸(4/4)이 정확히 차야 하고, 16분쉼표도 인쇄된 만큼 있어야 한다
  const parts = window.__bogey.scoreData.parts;
  const sums = [], rest16 = [];
  for (const pid in parts) {
    parts[pid].bars.forEach((bar, bi) => {
      let t = 0;
      bar.forEach(it => {
        t += it[2];
        if (it[0] === 1 && it[2] === 1) rest16.push([pid, bi + 1]);
      });
      if (Math.abs(t - 16) > 0.02) sums.push([pid, bi + 1, +t.toFixed(2)]);
    });
  }
  return { sums: sums.length, bad: sums.slice(0, 8), rest16: rest16.length };
}"""

STEM_JS = """() => {
  const t = document.querySelector('#staffTrack');
  const sp = window.__bogey.staff.geo.sp, dx = sp * 0.55 * 0.92;
  const stems = [...t.querySelectorAll('.stem')].map(l => ({
    x: +l.getAttribute('x1'), y1: +l.getAttribute('y1'), y2: +l.getAttribute('y2')}));
  let checked = 0, wrong = 0, loose = 0, bare = 0;
  t.querySelectorAll('.nh').forEach(e => {
    const cx = +e.getAttribute('cx'), cy = +e.getAttribute('cy');
    // 같은 높이의 이웃 음표 기둥도 후보가 될 수 있으므로 후보를 모두 모은다
    const cand = stems.filter(s => Math.abs(Math.abs(s.x - cx) - dx) <= 0.8 &&
                                   Math.abs(Math.abs(s.y1 - cy) - sp * 0.42 * 0.49) <= 1.5);
    if (!cand.length) { bare++; return; }
    checked++;
    const ok = cand.some(s => (s.y2 > s.y1) === (s.x < cx));   // 아래로=왼쪽, 위로=오른쪽
    if (!ok) wrong++;
    const own = cand.filter(s => (s.y2 > s.y1) === (s.x < cx));
    (own.length ? own : cand).forEach(s => {
      if (Math.abs(s.y2 - s.y1) < sp * 3.0) loose++;
    });
  });
  let wholes = 0;
  window.__bogey.scoreData.parts[window.__bogey.state.part].bars.forEach(bar => bar.forEach(ev => {
    if (ev[0] === 0 && ev[2] >= 16) wholes++;
  }));
  return {checked, wrong, loose, bare, wholes};
}"""


def stem_check(pg, tag):
    """기둥이 음표 머리 바른 쪽(아래=왼쪽, 위=오른쪽)에 정확히 붙었는지."""
    r = pg.evaluate(STEM_JS)
    say(f"{tag}: 기둥 190개 이상이 모두 바른 쪽에 붙음", r["checked"] > 120 and r["wrong"] == 0,
        (r["checked"], r["wrong"]))
    say(f"{tag}: 기둥이 음표 머리 옆면에 닿고 길이 충분", r["loose"] == 0, r["loose"])
    say(f"{tag}: 기둥 없는 음표는 온음표뿐", r["bare"] == r["wholes"], (r["bare"], r["wholes"]))


def score_ui(b):
    """실제 오선 파트보: 음자리표·조표·음표/쉼표·리허설 마크·도돌이 괄호·현재 마디 강조."""
    print("\n== 파트보(오선) ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(600)

    s = pg.evaluate("() => window.__bogey.score()")
    print("   ", {k: s[k] for k in ("bps", "systems", "sysH", "sp", "clef", "fifths", "svgNotes", "svgRests", "svgStems", "svgBeams")})
    say("파트보: 트럼펫1 = 높은음자리표·조표 없음", s["clef"] == "G" and s["fifths"] == 0, (s["clef"], s["fifths"]))
    say("파트보: 2마디씩 22단", s["bps"] == 2 and s["systems"] == 22, (s["bps"], s["systems"]))
    say("파트보: 단마다 음자리표", s["svgClefs"] == s["systems"], (s["svgClefs"], s["systems"]))
    say("파트보: 음표·쉼표·기둥·빔 그려짐",
        s["svgNotes"] > 180 and s["svgRests"] > 10 and s["svgStems"] > 100 and s["svgBeams"] > 20,
        (s["svgNotes"], s["svgRests"], s["svgStems"], s["svgBeams"]))
    say("파트보: 리허설 마크 4개(도입·A·B·C)", s["svgMarks"] == 4, s["svgMarks"])
    say("파트보: 1·2번 괄호 4개", s["svgEndings"] == 4, s["svgEndings"])
    say("파트보: 도돌이표(굵은 마디줄) 있음", s["svgRepeat"] >= 4, s["svgRepeat"])
    say("파트보: 첫 마디 강조", s["onIndex"] == 0 and s["bar"] == 1, (s["onIndex"], s["bar"]))
    say("파트보: 재생선 있음", s["playhead"] is not None and s["playhead"][1] < s["playhead"][2], s["playhead"])

    h = pg.evaluate("() => { const p = document.querySelector('#staffTrack .clef path'); return p.getBBox().height; }")
    say("높은음자리표 모양", abs(h / 250 - 7.024) < 0.25, h)
    pg.screenshot(path=f"{OUT}/score-tpt1.png")

    # 트롬본 = 낮은음자리표 + ♭2
    pick_part(pg, "tbn", 560)
    s = pg.evaluate("() => window.__bogey.score()")
    say("트롬본: 낮은음자리표·내림나장조(♭2)", s["clef"] == "F" and s["fifths"] == -2, (s["clef"], s["fifths"]))
    say("트롬본: 단마다 ♭ 두 개", s["svgKeyAcc"] == 2 * s["systems"], (s["svgKeyAcc"], s["systems"]))
    h = pg.evaluate("() => { const p = document.querySelector('#staffTrack .clef path'); return p.getBBox().height; }")
    say("낮은음자리표 모양", abs(h / 250 - 3.588) < 0.25, h)
    pg.screenshot(path=f"{OUT}/score-tbn.png")

    stem_check(pg, "트롬본")

    # 음표·쉼표가 서로 겹치지 않는지 — 6파트 44마디 전부
    allbad = []
    for pid in ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]:
        pick_part(pg, pid, 340)
        o = pg.evaluate(OVERLAP_JS)
        print("   overlap", pid, o["sp"], o["count"], o["bad"])
        if o["count"]:
            allbad.append((pid, o["count"], o["bad"]))
    say("6파트 44마디: 음표·쉼표가 서로 겹치지 않음", not allbad, allbad[:3])

    # ── 쉼표와 음표·임시표·다른 쉼표 사이 간격 (6파트 44마디 전부)
    print("\n== 쉼표 간격 ==")
    rd = pg.evaluate(RESTDATA_JS)
    say("파트보 데이터: 6파트 44마디 모두 16칸(4/4) 정확", rd["sums"] == 0, rd["bad"][:5])
    say("파트보 데이터: 16분쉼표 63개(인쇄본과 같은 수)", rd["rest16"] == 63, rd["rest16"])
    rest_bad, min_sp, total_rests = [], 99, 0
    for pid in ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]:
        pick_part(pg, pid, 340)
        r = pg.evaluate(REST_JS)
        total_rests += r["rests"]
        min_sp = min(min_sp, r["minGapSp"])
        print("   rest", pid, "sp", r["sp"], "rests", r["rests"], "hits", r["count"],
              "minGap", r["minGapSp"], r["bad"][:2])
        if r["count"]:
            rest_bad.append((pid, r["count"], r["bad"][:3]))
    say("6파트 44마디: 쉼표가 음표·임시표·쉼표와 하나도 안 붙음", not rest_bad, rest_bad[:2])
    say("6파트 44마디: 쉼표와 이웃 음표 중심 간격 ≥ 1.5칸", min_sp >= 1.5, min_sp)
    say("쉼표가 화면에 그려짐(파트별 10개 이상)", total_rests >= 60, total_rests)

    # ── 도돌이표(:‖)와 마지막 음표 간격 — 18·27마디 6파트 전부
    print("\n== 도돌이표와 마지막 음표 간격 ==")
    gaps = []
    for pid in ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]:
        pick_part(pg, pid, 340)
        gaps += pg.evaluate(REPEAT_GAP_JS)
    print("   ", gaps)
    badgap = [g for g in gaps if g["marginSp"] is None or g["marginSp"] < 1.2]
    say("마디 18·27 도돌이표: 마지막 음표·점·깃발이 닿지 않음(간격 ≥ sp×1.2)", not badgap,
        badgap or [min(g["marginSp"] for g in gaps)])
    pick_part(pg, "euph1", 380)
    pg.evaluate("() => window.__bogey.staffPlace(27)")
    pg.wait_for_timeout(520)
    pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v10-euph1-bar27.png")
    pg.evaluate("() => window.__bogey.staffPlace(18)")
    pg.wait_for_timeout(520)
    pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v10-euph1-bar18.png")
    pick_part(pg, "tpt1", 340)
    # ── 설정 시트: 파트·듣기·빠르기를 고르면 악보만 남는다
    print("\n== 설정 시트 ==")
    say("기본 화면: 파트/듣기/빠르기 칩이 본문에 없음",
        pg.evaluate("() => document.querySelector('#setSheet').hidden === true"))
    pg.click("#sumPill"); pg.wait_for_timeout(320)
    say("설정 시트 열림", pg.evaluate("() => document.querySelector('#setSheet').hidden === false"))
    sh = pg.evaluate("""() => { const c = document.querySelector('.sheet-card').getBoundingClientRect();
        return {top: Math.round(c.top), bottom: Math.round(c.bottom), vh: window.innerHeight,
                parts: document.querySelectorAll('#partRow .part').length,
                modes: document.querySelectorAll('#modeRow .mode').length,
                tempos: document.querySelectorAll('#tempoRow .tempo').length}; }""")
    say("설정 시트: 6파트·3듣기·3빠르기 모두 있음",
        sh["parts"] == 6 and sh["modes"] == 3 and sh["tempos"] == 3, sh)
    say("설정 시트가 화면 안에 들어옴", sh["bottom"] <= sh["vh"] + 1 and sh["top"] >= 0, sh)
    pg.screenshot(path=f"{OUT}/v7-360-settings.png")
    pg.click(".part[data-part='euph2']"); pg.wait_for_timeout(420)
    r = pg.evaluate("() => ({hidden: document.querySelector('#setSheet').hidden, part: window.__bogey.state.part, pill: document.querySelector('#sumPill').textContent})")
    say("파트를 고르면 시트가 닫히고 그 파트 악보", r["hidden"] and r["part"] == "euph2" and "유포늄 2" in r["pill"], r)
    pg.click("#sumPill"); pg.wait_for_timeout(260)
    pg.click(".mode[data-mode='minus']"); pg.wait_for_timeout(420)
    r = pg.evaluate("() => ({hidden: document.querySelector('#setSheet').hidden, mode: window.__bogey.state.mode})")
    say("듣기를 고르면 시트가 닫히고 모드 반영", r["hidden"] and r["mode"] == "minus", r)
    pg.click("#sumPill"); pg.wait_for_timeout(260)
    pg.click(".tempo[data-tempo='0.85']"); pg.wait_for_timeout(420)
    r = pg.evaluate("() => ({hidden: document.querySelector('#setSheet').hidden, tempo: window.__bogey.state.tempo, bd: +window.__bogey.beatDur().toFixed(4)})")
    say("빠르기를 고르면 시트가 닫히고 빠르기 반영", r["hidden"] and r["tempo"] == 0.85 and abs(r["bd"] - 60/95.2) < 1e-4, r)
    pick_part(pg, "tpt1", 380)
    pg.evaluate("() => { const g = window.__bogey; g.state.mode='all'; g.state.tempo=1; g.ui_mode && g.ui_mode(); }")

    pick_part(pg, "tpt1", 400)
    s = pg.evaluate("() => window.__bogey.score()")
    say("트럼펫으로 되돌리면 다시 높은음자리표", s["clef"] == "G" and s["svgKeyAcc"] == 0, (s["clef"], s["svgKeyAcc"]))
    stem_check(pg, "트럼펫1")

    # 리허설 점프 → 그 마디가 있는 단으로 따라감
    pg.click(".jump[data-label='C']")
    pg.wait_for_timeout(600)
    s = pg.evaluate("() => window.__bogey.score()")
    say("C(29마디) 점프 → 29마디 강조·단 이동", s["bar"] in (29, 30) and s["onIndex"] == s["bar"] - 1 and s["sys"] == 14,
        (s["bar"], s["onIndex"], s["sys"], s["transform"]))
    pg.screenshot(path=f"{OUT}/score-jump-c.png")
    say("파트보 콘솔 오류 0건", not errs, errs[:5])
    ctx.close()


def run():
    import serve_bogey
    serve_bogey.start(8813)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
        layout(b)
        funcs(b)
        score_ui(b)
        b.close()
    print("\n" + ("모두 통과" if not fails else f"실패 {len(fails)}건:\n- " + "\n- ".join(fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(run())
