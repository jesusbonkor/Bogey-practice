#!/usr/bin/env python3
"""보기 대령 행진곡 파트 연습 앱 — 레이아웃·기능 검수.

320/360/390px × 보통/125% 글꼴에서 표지·연습 첫 화면이 스크롤 없이 한눈에 들어오는지,
넘침·잘림·콘솔 오류가 없는지, 그리고 파트/모드/빠르기/점프/반복/음량이 실제 소리에
반영되는지(파트 버스 분석기 RMS)를 확인한다.
"""
import os, sys, json

# 이 환경에는 크로미움 런타임 라이브러리(nspr·nss 등)가 없다 — workspace/.libs 에 풀어 둔 것을 먼저 찾게 한다
_LOCAL_LIBS = "/workspace/.libs/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(_LOCAL_LIBS):
    os.environ["LD_LIBRARY_PATH"] = _LOCAL_LIBS + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")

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
  const sels = '.part, .mode, .jump, .tempo, .tg, .stop-btn, .stop-btn b, .stop-btn small, .tab, .now-bar, .mark-tag, .now-part, .cover-title, .start-btn, .cover-hint, .pg-btn, .pg-text, .mix-name';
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


# ── 임시표·마디줄과 음표의 실제 잉크 간격 (겹침 0)
# ── 기둥 아래 16분 꼬리(깃발)와 보조빔
FLAG_JS = """
() => {
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  const sr = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal, sc = sr.width / vb.width;
  const B = el => { const r = el.getBoundingClientRect();
    return {x0: (r.left - sr.left) / sc, x1: (r.right - sr.left) / sc,
            y0: (r.top - sr.top) / sc, y1: (r.bottom - sr.top) / sc}; };
  const stems = [...svg.querySelectorAll('.stem')].map(e => ({x: +e.getAttribute('x1'), y1: +e.getAttribute('y1'), y2: +e.getAttribute('y2')}));
  const flags = [...svg.querySelectorAll('.flag')].map(e => ({b: B(e)}));
  let bad = [], nDown = 0, nUp = 0, minGap = 1e9, extMin = 1e9, lenMin = 1e9;
  stems.forEach(s => {
    const down = s.y2 > s.y1, tip = s.y2;
    const fl = flags.find(f => Math.abs(f.b.x0 - s.x) < 0.35 * sp &&
      Math.abs((down ? f.b.y1 : f.b.y0) - tip) < 0.6 * sp);
    if (!fl) return;                       // 빔으로 묶인 음표에는 깃발이 없다
    if (down) nDown++; else nUp++;
    const gap = down ? Math.abs(fl.b.y1 - tip) : Math.abs(fl.b.y0 - tip);
    minGap = Math.min(minGap, gap);
    if (gap > 0.22 * sp) bad.push({x: +s.x.toFixed(0), gapSp: +(gap / sp).toFixed(2)});
    const ext = fl.b.x1 - s.x;
    extMin = Math.min(extMin, ext);
    if (ext < 0.8 * sp) bad.push({x: +s.x.toFixed(0), extSp: +(ext / sp).toFixed(2)});
    const len = fl.b.y1 - fl.b.y0;
    if (len < 2.6 * sp) bad.push({x: +s.x.toFixed(0), lenSp: +(len / sp).toFixed(2)});
    lenMin = Math.min(lenMin, len);
    if (down && fl.b.y1 > tip + 0.25 * sp) bad.push({x: +s.x.toFixed(0), side: 'down'});
    if (!down && fl.b.y0 < tip - 0.25 * sp) bad.push({x: +s.x.toFixed(0), side: 'up'});
  });
  return {sp: +sp.toFixed(2), flags: flags.length, nDown, nUp, badN: bad.length, bad: bad.slice(0, 6),
          minGapSp: +(minGap / sp).toFixed(2), extMinSp: +(extMin / sp).toFixed(2), lenMinSp: +(lenMin / sp).toFixed(2)};
}
"""

BEAM_JS = """
() => {
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  const sr = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal, sc = sr.width / vb.width;
  // 빔은 기울어진 네모(path) — 첫 변의 두 점이 빔의 윗변이다
  const P = e => {
    const d = e.getAttribute('d') || '';
    const m = d.match(/M([-\d.]+) ([-\d.]+) L([-\d.]+) ([-\d.]+)/);
    if (!m) return null;
    return {x0: +m[1], y0: +m[2], x1: +m[3], y1: +m[4]};
  };
  const yAt = (b, x) => b.y0 + (b.y1 - b.y0) * (x - b.x0) / Math.max(1e-6, (b.x1 - b.x0));
  const beams = [...svg.querySelectorAll('.beam')].map(e => {
    const q = P(e); if (!q) return null;
    q.second = (e.getAttribute('class') || '').indexOf('b2') >= 0;
    return q;
  }).filter(Boolean);
  const stems = [...svg.querySelectorAll('.stem')].map(e => ({x: +e.getAttribute('x1'), y1: +e.getAttribute('y1'), y2: +e.getAttribute('y2')}));
  const thick = beams.filter(b => !b.second), thin = beams.filter(b => b.second);
  let bad = [], checked = 0;
  thin.forEach(n => {
    const xm = (n.x0 + n.x1) / 2;
    const t = thick.filter(b => Math.min(b.x1, n.x1) - Math.max(b.x0, n.x0) > 1 &&
      Math.abs(yAt(b, xm) - yAt(n, xm)) < 2.2 * sp);
    if (!t.length) { bad.push({x: +n.x0.toFixed(0), why: 'no-thick'}); return; }
    // 같은 자리에서 가장 가까운(바로 위/아래) 첫째 빔
    t.sort((a, b) => Math.abs(yAt(a, xm) - yAt(n, xm)) - Math.abs(yAt(b, xm) - yAt(n, xm)));
    const T = t[0];
    const ss = stems.filter(s => s.x >= n.x0 - 6 && s.x <= n.x1 + 6 &&
      (Math.abs(s.y2 - yAt(T, s.x)) < 0.9 * sp || Math.abs(s.y1 - yAt(T, s.x)) < 0.9 * sp));
    if (!ss.length) return;
    checked++;
    // 기둥의 음표 쪽 끝(음표 머리)이 빔보다 위인지 아래인지
    const noteSide = ss.map(s => s.y1 - yAt(T, s.x)).reduce((a, b) => a + b, 0) / ss.length;
    const off = yAt(n, xm) - yAt(T, xm);
    const inside = noteSide > 0 ? off > 0 : off < 0;   // 음표 쪽(안쪽)에 있어야
    if (!inside) bad.push({x: +T.x0.toFixed(0), noteSide: +noteSide.toFixed(1), off: +off.toFixed(1)});
  });
  return {sp: +sp.toFixed(2), beams: beams.length, thick: thick.length, thin: thin.length,
          checked: checked, badN: bad.length, bad: bad.slice(0, 6)};
}
"""

COLLIDE_JS = """
() => {
  const g = window.__bogey, geo = g.staff.geo, sp = geo.sp;
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const sr = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal, sc = sr.width / vb.width;
  const B = el => { const r = el.getBoundingClientRect();
    return {x0: (r.left - sr.left) / sc, x1: (r.right - sr.left) / sc,
            y0: (r.top - sr.top) / sc, y1: (r.bottom - sr.top) / sc}; };
  // 음표 머리는 20° 기울인 타원 — 실제 잉크 범위로 잰다(외접 사각형은 과대)
  const CO = Math.cos(20 * Math.PI / 180), SI = Math.sin(20 * Math.PI / 180);
  const nh = [...svg.querySelectorAll('.nh')].map(e => {
    const cx = +e.getAttribute('cx'), cy = +e.getAttribute('cy');
    const rx = +e.getAttribute('rx'), ry = +e.getAttribute('ry');
    const sw = (parseFloat(e.getAttribute('stroke-width')) || 0);
    const hw = Math.sqrt(Math.pow(rx * CO, 2) + Math.pow(ry * SI, 2)) + sw / 2;
    const hh = Math.sqrt(Math.pow(rx * SI, 2) + Math.pow(ry * CO, 2)) + sw / 2;
    return {b: {x0: cx - hw, x1: cx + hw, y0: cy - hh, y1: cy + hh}, k: 'nh'};
  });
  const pick = sel => [...svg.querySelectorAll(sel)].map(el => ({b: B(el), k: el.getAttribute('class') || sel}));
  const rest = pick('.rest'), stem = pick('.stem'), dot = pick('.dot'),
        flag = pick('.flag'), acc = pick('.acc'), bl = pick('.bl'), beam = pick('.beam');
  const barOf = b => { for (let i = 0; i < geo.bars.length; i++) { const q = geo.bars[i];
      if (b.x0 >= q.x0 - 3 && b.x1 <= q.x1 + 3 && b.y0 >= q.staffTop - 40 && b.y1 <= q.staffBot + 40) return q.bar; }
    return -1; };
  const vov = (a, b) => Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 0.05;
  const gapx = (a, b) => Math.max(a.x0, b.x0) - Math.min(a.x1, b.x1);
  let accHit = [], blHit = [];
  let accPrev = 1e9, accPrevAt = null, accOwn = 1e9, accOwnAt = null, blMin = 1e9, blAt = null;
  acc.forEach(a => {
    [...nh, ...rest, ...stem, ...dot, ...bl].forEach(o => {
      if (!vov(a.b, o.b)) return;
      const gp = gapx(a.b, o.b);
      if (gp < -0.15) accHit.push({bar: barOf(a.b), with: o.k, dx: +gp.toFixed(2)});
      // 오른쪽 바로 옆 = 자기 음표 → 중심 간 거리
      if (o.k === 'nh' && o.b.x0 >= a.b.x1 - 0.6 && o.b.x0 - a.b.x1 < 2.5) {
        const d = ((o.b.x0 + o.b.x1) / 2 - (a.b.x0 + a.b.x1) / 2) / sp;
        if (d < accOwn) { accOwn = d; accOwnAt = {bar: barOf(a.b), sp: +d.toFixed(2)}; }
      }
      // 왼쪽에 있는 것 = 앞 음표·쉼표·기둥·점·마디줄
      if (o.b.x1 <= a.b.x0 + 0.6 && gp < accPrev) {
        accPrev = gp; accPrevAt = {bar: barOf(a.b), with: o.k, sp: +(gp / sp).toFixed(2)};
      }
    });
  });
  bl.forEach(a => {
    [...nh, ...rest, ...stem, ...dot, ...flag, ...acc, ...beam].forEach(o => {
      if (!vov(a.b, o.b)) return;
      const gp = gapx(a.b, o.b);
      if (gp < -0.15) blHit.push({bar: barOf(a.b), with: o.k, dx: +gp.toFixed(2)});
      if (gp < blMin) { blMin = gp; blAt = {bar: barOf(a.b), with: o.k, sp: +(gp / sp).toFixed(2)}; }
    });
  });
  return {part: g.state.part, sp: +sp.toFixed(2), accN: acc.length, accHit: accHit.length, accS: accHit.slice(0, 4),
          accPrevSp: +(accPrev / sp).toFixed(2), accPrevAt: accPrevAt,
          accOwnSp: +accOwn.toFixed(2), accOwnAt: accOwnAt,
          blN: bl.length, blHit: blHit.length, blS: blHit.slice(0, 4),
          blMinSp: +(blMin / sp).toFixed(2), blAt: blAt};
}
"""

# ── 하단 네 단추: 높이 통일 + 글자 한 줄
TRANS_JS = """
() => {
  const lines = el => {
    if (!el) return -1;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
    if (!el.getClientRects().length) return 0;
    const tops = new Set();
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = tw.nextNode())) {
      if (!n.nodeValue.trim()) continue;
      const rg = document.createRange();
      rg.selectNodeContents(n);
      [...rg.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5)
        .forEach(r => tops.add(Math.round(r.top)));
    }
    return tops.size;
  };
  const ids = ['playBtn', 'stopBtn', 'repeatBtn', 'metroBtn'];
  const els = ids.map(id => document.getElementById(id));
  const hs = els.map(e => +e.getBoundingClientRect().height.toFixed(1));
  const fss = els.map(e => getComputedStyle(e).fontSize);
  const labels = {};
  ids.forEach((id, i) => { labels[id] = lines(els[i]); });
  const clip = els.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.id);
  const vw = window.innerWidth, vh = window.innerHeight;
  const outside = els.filter(e => { const r = e.getBoundingClientRect();
    return r.right > vw + 1 || r.left < -1 || r.bottom > vh + 1 || r.top < -1; }).map(e => e.id);
  const mt = document.getElementById('markTag');
  const old = mt.textContent, ml = {};
  ['예비', '도입', 'A', 'B', 'C'].forEach(t => { mt.textContent = t; ml[t] = lines(mt); });
  mt.textContent = old;
  return {hs: hs, hMax: Math.max(...hs), hMin: Math.min(...hs), fs: fss, labels: labels, clip: clip,
          outside: outside, mark: ml, markNow: old};
}
"""

# ── 표지 시작 단추: 몇 줄인가
START_JS = """
() => {
  const b = document.getElementById('startBtn');
  const r = b.getBoundingClientRect(), cs = getComputedStyle(b);
  const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
  const pt = parseFloat(cs.paddingTop), pb = parseFloat(cs.paddingBottom);
  const rg0 = [];
  const tw = document.createTreeWalker(b, NodeFilter.SHOW_TEXT);
  let n0;
  const tops = new Set();
  while ((n0 = tw.nextNode())) {
    if (!n0.nodeValue.trim()) continue;
    const rg = document.createRange(); rg.selectNodeContents(n0);
    [...rg.getClientRects()].filter(x => x.width > 0.5 && x.height > 0.5)
      .forEach(x => tops.add(Math.round(x.top)));
  }
  const topsN = tops.size ? [...tops].sort((a, b) => a - b) : [];
  let nl = 0, last = -1e9;
  topsN.forEach(t => { if (t - last > 6) nl++; last = t; });   // 6px 안쪽은 같은 줄(이모지 글자선 차이)
  return { lines: nl,
           textH: +((b.scrollHeight - pt - pb) / lh).toFixed(2), lh: +lh.toFixed(1),
           h: +r.height.toFixed(1), w: +r.width.toFixed(1), fs: cs.fontSize, ws: cs.whiteSpace,
           sw: b.scrollWidth, cw: b.clientWidth,
           top: Math.round(r.top), bottom: Math.round(r.bottom), vw: innerWidth, vh: innerHeight,
           docSW: document.documentElement.scrollWidth, txt: b.innerText.replace(/\\n/g, ' ') };
}
"""

# ── 악보 단(시스템): 화면 안에 온전히 들어온 단 수
SYS_JS = """
() => {
  const w = document.getElementById('staffWrap'), r = w.getBoundingClientRect();
  const sys = [...document.querySelectorAll('#staffTrack svg g.sys')];
  const vis = sys.map(s => { const b = s.getBoundingClientRect();
      return { top: +(b.top - r.top).toFixed(1), bot: +(b.bottom - r.top).toFixed(1),
               full: b.top >= r.top - 0.5 && b.bottom <= r.bottom + 0.5 && b.height > 10 }; })
    .filter(v => v.bot > -6 && v.top < r.height + 6);
  return { wrap: {w: +r.width.toFixed(1), h: +r.height.toFixed(1)}, nSys: sys.length,
           vis: vis.slice(0, 6), full: vis.filter(v => v.full).length };
}
"""

# ── 가로 모드 배치
LAND_JS = """
() => {
  const vw = window.innerWidth, vh = window.innerHeight;
  const q = s => { const e = document.querySelector(s); if (!e) return null;
    const r = e.getBoundingClientRect();
    return {l: Math.round(r.left), t: Math.round(r.top), w: Math.round(r.width),
            h: Math.round(r.height), r: Math.round(r.right), b: Math.round(r.bottom)}; };
  const btns = [...document.querySelectorAll('.transport button')].map(e => {
    const r = e.getBoundingClientRect();
    return {id: e.id, l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right),
            b: Math.round(r.bottom), w: +r.width.toFixed(1), h: +r.height.toFixed(1)}; });
  const g = window.__bogey.staff.geo;
  return {vw: vw, vh: vh, sw: document.documentElement.scrollWidth,
          sh: document.documentElement.scrollHeight,
          app: q('#app'), sheet: q('.sheet'), staff: q('#staffWrap'),
          transport: q('.transport'), jump: q('.jump-row'), tabs: q('.tabs'), topbar: q('.topbar'),
          btns: btns, disp: getComputedStyle(document.querySelector('#app')).display,
          geo: g ? {sp: +g.sp.toFixed(2), bps: g.bps, slots: g.slots} : null};
}
"""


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
    say("버튼 글자: 2회 반복·3회 반복·계속 반복·1회 반복(그림표 없음)",
        labels == ["2회 반복", "3회 반복", "계속 반복", "1회 반복"], labels)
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

    # 5) 재생 중 표시(마디·박) — 재생 중에는 버튼이 일시정지(막대 2개)
    #    (1마디 시작은 예비 박 4박이 먼저 나가므로 그만큼 기다린 뒤 본다)
    pg.click("#playBtn"); pg.wait_for_timeout(4600)
    live = pg.evaluate("""() => ({
      on: window.__bogey.P.on,
      bar: document.querySelector('#barText').textContent,
      mark: document.querySelector('#markTag').textContent,
      lit: document.querySelectorAll('#beatRow i.on').length,
      mode: document.querySelector('#playBtn').dataset.mode,
      bars: document.querySelectorAll('#playIcon .pb').length,
      label: document.querySelector('#playBtn').getAttribute('aria-label')
    })""")
    say("재생 중 마디·박 표시", live["on"] and live["lit"] == 1 and live["bar"].endswith("마디"), live)
    say("재생 중 재생 버튼 = 일시정지(막대 2개 ⏸)",
        live["mode"] == "playing" and live["bars"] == 2 and live["label"] == "일시정지", live)
    pg.screenshot(path=f"{OUT}/func-playing.png")
    pg.click("#playBtn"); pg.wait_for_timeout(400)
    say("한 번 누르면 멈추지 않고 일시정지", (not pg.evaluate("() => window.__bogey.P.on")) and
        pg.evaluate("() => window.__bogey.P.resumeBar") >= 1,
        pg.evaluate("() => [window.__bogey.P.on, window.__bogey.P.resumeBar]"))
    pg.click("#stopBtn"); pg.wait_for_timeout(350)
    say("정지 버튼으로 처음(1마디) 복귀",
        pg.evaluate("() => document.querySelector('#barText').textContent") == "1 / 44 마디",
        pg.evaluate("() => document.querySelector('#barText').textContent"))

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
        if (Math.abs(rig(r) - info.x1) < Math.max(3, sp * 0.5)) { blLeft = Math.min(blLeft, ux(r)); blRight = Math.max(blRight, rig(r)); }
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
    say("파트보: 좁은 화면은 한 마디씩 44단(음표 크게)", s["bps"] == 1 and s["systems"] == 44, (s["bps"], s["systems"]))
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
    say("C(29마디) 점프 → 29마디 강조·단 이동", s["bar"] in (29, 30) and s["onIndex"] == s["bar"] - 1 and s["sys"] == s["bar"] - 1,
        (s["bar"], s["onIndex"], s["sys"], s["transform"]))
    pg.screenshot(path=f"{OUT}/score-jump-c.png")
    say("파트보 콘솔 오류 0건", not errs, errs[:5])
    ctx.close()


PAINT_JS = """
() => {
  const cols = [];
  const reRGB = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/g;
  const reHex = /#([0-9a-fA-F]{6})\b/g;
  function hsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    let h = 0;
    if (d < 0.02) return null;
    if (mx === r) h = 60 * (((g - b) / d) % 6);
    else if (mx === g) h = 60 * ((b - r) / d + 2);
    else h = 60 * ((r - g) / d + 4);
    if (h < 0) h += 360;
    const l = (mx + mn) / 2;
    const s = d / (1 - Math.abs(2 * l - 1));
    return { h, s, l };
  }
  const out = {};
  ['playBtn', 'stopBtn', 'repeatBtn', 'metroBtn'].forEach(id => {
    const el = document.getElementById(id);
    if (!el) { out[id] = { missing: true }; return; }
    const cs = getComputedStyle(el);
    const parts = [cs.backgroundColor, cs.backgroundImage, cs.borderColor, cs.color, cs.boxShadow, cs.outlineColor];
    let s = parts.join(' | ');
    const found = [];
    let m;
    reRGB.lastIndex = 0;
    while ((m = reRGB.exec(s))) found.push([+m[1], +m[2], +m[3]]);
    reHex.lastIndex = 0;
    while ((m = reHex.exec(s))) { const v = parseInt(m[1], 16); found.push([(v >> 16) & 255, (v >> 8) & 255, v & 255]); }
    const reds = [];
    found.forEach(([r, g, b]) => {
      const c = hsl(r, g, b);
      if (!c) return;
      // 빨강 = 색상환 350~20도 · 채도 충분 · 중간 밝기 (금색 38~45도는 제외)
      if (c.s > 0.42 && c.l > 0.14 && c.l < 0.78 && (c.h < 20 || c.h > 340))
        reds.push([r, g, b, Math.round(c.h)]);
    });
    out[id] = { reds, raw: s.slice(0, 300) };
  });
  return out;
}
"""


def transport(b):
    """v11: 예비 박 고정(버튼 없음) · 빨강 없음 · 일시정지와 정지 분리."""
    print("\n== 하단 조작부 (v11) ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    # 지난 판이 예비 박을 꺼 둔 설정을 갖고 있어도 늘 켜져야 한다
    pg.evaluate("() => localStorage.setItem('bogey.v1', JSON.stringify({countIn: false, vols: {tpt1: .85}}))")
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(600)

    # 1) 예비 박 버튼 제거 · 늘 4박
    say("하단에 예비 박 버튼(#countBtn)이 없음", pg.evaluate("() => !document.querySelector('#countBtn')"))
    say("하단 버튼은 재생·정지·반복·메트로놈 4개",
        pg.evaluate("() => document.querySelectorAll('.transport button').length") == 4,
        pg.evaluate("() => [...document.querySelectorAll('.transport button')].map(b => b.id)"))
    say("예비 박은 늘 켜짐(저장값 countIn:false 무시)",
        pg.evaluate("() => window.__bogey.state.countIn") is True,
        pg.evaluate("() => [window.__bogey.state.countIn, localStorage.getItem('bogey.v1')]"))
    r = pg.evaluate("""() => { const g = window.__bogey; g.state.countIn = true;
        g.buildEvents(); g.start(1); const lead = g.P.startT - g.A.ctx.currentTime;
        const on = g.P.countOn; g.stop(); return {lead: +lead.toFixed(2), on: on}; }""")
    say("1마디 시작: 4박 예비 박(≈2.14초) 뒤 첫 소리", r["on"] and 2.0 < r["lead"] < 2.6, r)

    # 2) 빨강 없음 — 재생·일시정지·정지·반복·메트로놈 전부
    def no_red(tag):
        p = pg.evaluate(PAINT_JS)
        bad = {k: v.get("reds") for k, v in p.items() if v.get("reds")}
        miss = [k for k, v in p.items() if v.get("missing")]
        say(f"{tag}: 하단 버튼에 빨강 없음", not bad and not miss, bad or p)
        return p

    no_red("대기")
    pg.click("#playBtn")
    # 예비 박 4박이 지나 연주가 시작되고 몇 마디 지날 때까지 기다린다
    for _ in range(45):
        if (pg.evaluate("() => window.__bogey.curBar()") or 0) >= 4:
            break
        pg.wait_for_timeout(200)
    pp = no_red("재생 중")
    say("재생 중 버튼은 남색·금색(파랑·금색 계열)",
        "rgb(77, 107, 208)" in pp["playBtn"]["raw"] and "rgb(255, 230, 166)" in pp["playBtn"]["raw"],
        pp["playBtn"]["raw"][:120])

    # 3) 일시정지 — 제자리에 서고 소리는 끊긴다
    paused = pg.evaluate("""() => { const g = window.__bogey;
        return {bar: g.curBar(), txt: document.querySelector('#barText').textContent}; }""")
    pg.click("#playBtn"); pg.wait_for_timeout(500)
    st = pg.evaluate("""() => { const g = window.__bogey;
        return { on: g.P.on, resume: g.P.resumeBar, bar: document.querySelector('#barText').textContent,
                 prog: document.querySelector('#progFill').style.width,
                 mode: document.querySelector('#playBtn').dataset.mode,
                 bars: document.querySelectorAll('#playIcon .pb').length,
                 label: document.querySelector('#playBtn').getAttribute('aria-label'),
                 stopDis: document.querySelector('#stopBtn').disabled,
                 hl: document.querySelectorAll('#staffTrack .barhl.on').length,
                 node: g.staff.idx + 1 } }""")
    try:
        pbar = int(paused["txt"].split()[0]); cbar = int(st["bar"].split()[0])
    except Exception:
        pbar, cbar = -99, -98
    say("일시정지: 소리만 멈추고 그 마디에 그대로",
        (not st["on"]) and st["resume"] >= 2 and abs(cbar - pbar) <= 1, (paused, st))
    say("일시정지: 노란 마디 강조·재생선 위치 유지", st["hl"] == 1 and st["node"] == st["resume"], st)
    say("일시정지: 진행률도 그 자리에 멈춤(0% 아님)",
        st["prog"].endswith("%") and float(st["prog"][:-1]) > 0.2, st["prog"])
    say("일시정지: 버튼이 ▶(이어서 재생)로 바뀜",
        st["mode"] == "paused" and st["bars"] == 0 and st["label"] == "이어서 재생", st)
    say("일시정지: 정지 버튼은 누를 수 있음", st["stopDis"] is False, st)
    # 소리가 실제로 멈추는지(마스터 분석기)
    pg.evaluate("() => { window.__an = window.__bogey.tap(); }")
    pg.wait_for_timeout(350)
    silent = pg.evaluate("async () => +(await window.__bogey.peakRMS(window.__an, 260)).toFixed(4)")
    say("일시정지: 소리가 실제로 끊김", silent < 0.002, silent)
    pg.screenshot(path=f"{OUT}/v11-360-paused.png")

    # 4) ▶ 를 누르면 그 마디부터 (예비 박 없이)
    pg.click("#playBtn"); pg.wait_for_timeout(400)
    rs = pg.evaluate("""() => { const g = window.__bogey;
        return { on: g.P.on, countOn: g.P.countOn, lead: +(g.P.startT - g.A.ctx.currentTime).toFixed(2),
                 bar: g.curBar(), txt: document.querySelector('#barText').textContent } }""")
    say("▶ 를 누르면 그 마디부터 이어서(예비 박 없음)",
        rs["on"] and (not rs["countOn"]) and abs(rs["bar"] - st["resume"]) <= 1 and rs["lead"] < 1.0, rs)
    loud = pg.evaluate("async () => +(await window.__bogey.peakRMS(window.__an, 400)).toFixed(4)")
    say("▶ 를 누르면 다시 소리 남", loud > 0.01, loud)

    # 5) 정지 — 소리 끊고 처음으로
    pg.wait_for_timeout(900)
    pg.click("#stopBtn"); pg.wait_for_timeout(400)
    sp = pg.evaluate("""() => { const g = window.__bogey;
        return { on: g.P.on, resume: g.P.resumeBar, txt: document.querySelector('#barText').textContent,
                 num: document.querySelector('#barNum').textContent,
                 prog: document.querySelector('#progFill').style.width,
                 mode: document.querySelector('#playBtn').dataset.mode,
                 bars: document.querySelectorAll('#playIcon .pb').length,
                 stopDis: document.querySelector('#stopBtn').disabled,
                 hl: g.staff.idx, clicks: g.A.clickNodes.length } }""")
    say("정지: 처음(1 / 44 마디)로 돌아감·진행률 0%",
        sp["txt"] == "1 / 44 마디" and sp["num"] == "1" and sp["prog"] in ("0%", "0.00%"), sp)
    say("정지: 소리 끊김·남은 예약 없음", (not sp["on"]) and sp["clicks"] == 0, sp)
    say("정지: 이어서 시작할 자리도 1마디", sp["resume"] == 1, sp["resume"])
    say("정지: 버튼 ▶·정지 버튼은 흐리게",
        sp["mode"] == "idle" and sp["bars"] == 0 and sp["stopDis"] is True, sp)
    silent2 = pg.evaluate("async () => { await new Promise(r => setTimeout(r, 260)); return +(await window.__bogey.peakRMS(window.__an, 260)).toFixed(4); }")
    say("정지: 소리가 실제로 끊김", silent2 < 0.002, silent2)
    pg.screenshot(path=f"{OUT}/v11-360-idle.png")

    # 6) 이미 처음에 서 있으면 정지 버튼은 눌리지 않는다
    say("처음에 서 있을 때 정지 버튼 비활성", pg.evaluate("() => document.querySelector('#stopBtn').disabled") is True)
    pg.click("#playBtn", force=True); pg.wait_for_timeout(500)
    say("재생을 시작하면 정지 버튼이 살아남", pg.evaluate("() => document.querySelector('#stopBtn').disabled") is False)
    pg.screenshot(path=f"{OUT}/v11-360-playing.png")

    # 7) 일시정지하면 남은 회차도 취소(저절로 다시 시작하지 않음)
    pg.evaluate("""() => { const g = window.__bogey; g.stop(); g.state.repeatCount = 3;
        g.buildEvents(); g.start(1); }""")
    pg.wait_for_timeout(700)
    pg.click("#playBtn"); pg.wait_for_timeout(900)
    rd = pg.evaluate("""() => { const g = window.__bogey;
        return { on: g.P.on, rounds: g.P.rounds, label: document.querySelector('#repeatNum').textContent.trim(),
                 stopBg: getComputedStyle(document.querySelector('#stopBtn')).opacity } }""")
    say("일시정지하면 남은 회차 취소(저절로 이어지지 않음)", (not rd["on"]) and "3회" in rd["label"], rd)
    pg.evaluate("() => { const g = window.__bogey; g.stop(); g.state.repeatCount = 1; g.repeatLabel(); }")

    # 8) 좁은 화면(320/390)·125% 글씨에서 네 버튼이 겹치지 않는지
    for w, h, sc in [(320, 660, 1.0), (320, 660, 1.25), (390, 844, 1.25)]:
        ctx2 = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg2 = ctx2.new_page()
        goto(pg2, BASE)
        if sc != 1.0:
            pg2.add_style_tag(content="html{font-size:125% !important}")
        pg2.wait_for_timeout(350)
        pg2.click("#startBtn"); pg2.wait_for_timeout(600)
        g = pg2.evaluate("""() => { const vw = window.innerWidth;
            const els = [...document.querySelectorAll('.transport button')];
            const rs = els.map(e => { const r = e.getBoundingClientRect(); return {id: e.id, l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom)}; });
            const ov = [];
            for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) {
              const a = rs[i], b = rs[j];
              if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 1 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 1) ov.push([a.id, b.id]);
            }
            const txt = [...document.querySelectorAll('.transport b, .transport small, .transport span')].filter(e => {
              const cs = getComputedStyle(e); return cs.display !== 'none' && e.scrollWidth > e.clientWidth + 1;
            }).map(e => e.textContent.trim());
            return {vw: vw, sw: document.documentElement.scrollWidth, rs: rs, ov: ov, clipped: txt};
        }""")
        tag = f"{w}px{'-125%' if sc != 1.0 else ''}"
        say(f"{tag} 하단 버튼 겹침·넘침 없음", not g["ov"] and not g["clipped"] and g["sw"] <= g["vw"],
            {k: g[k] for k in ("ov", "clipped", "sw", "vw")})
        pg2.query_selector(".transport").screenshot(path=f"{OUT}/v11-{w}{'-big' if sc != 1.0 else ''}-transport.png")
        ctx2.close()

    say("하단 조작부 콘솔 오류 0건", not errs, errs[:4])
    ctx.close()


PARTS = ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]


def collisions(b):
    """임시표·마디줄과 음표의 실제 잉크 간격 — 6파트 44마디 전부."""
    print("\n== 임시표·마디줄 겹침 (v12) ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(700)
    accHit, blHit, accN, blN = [], [], 0, 0
    accPrev, accOwn, blMin = 99, 99, 99
    for pid in PARTS:
        pick_part(pg, pid, 380)
        r = pg.evaluate(COLLIDE_JS)
        accN += r["accN"]
        blN += r["blN"]
        accPrev = min(accPrev, r["accPrevSp"])
        accOwn = min(accOwn, r["accOwnSp"])
        blMin = min(blMin, r["blMinSp"])
        print("   ", pid, "sp", r["sp"], "acc", r["accN"], "hit", r["accHit"], r["accS"],
              "prevSp", r["accPrevSp"], "ownSp", r["accOwnSp"], "| bl", r["blN"], "hit", r["blHit"],
              r["blS"], "minSp", r["blMinSp"])
        if r["accHit"]:
            accHit.append((pid, r["accHit"], r["accS"]))
        if r["blHit"]:
            blHit.append((pid, r["blHit"], r["blS"]))
    say("임시표가 음표·쉼표·기둥·점·마디줄과 하나도 안 겹침(6파트 44마디)", not accHit, accHit[:2])
    say("음표·점·깃발·기둥·빔이 마디줄과 하나도 안 겹침(6파트 44마디)", not blHit, blHit[:2])
    say(f"임시표와 앞 음표 잉크 틈 ≥ 0.45칸 (실제 {accPrev})", accPrev >= 0.45, accPrev)
    say(f"임시표 ↔ 제 음표 머리 중심 간 ≥ 1.1칸 (실제 {accOwn})", accOwn >= 1.1, accOwn)
    say(f"마디줄 ↔ 음표 잉크 틈 ≥ 0.6칸 (실제 {blMin})", blMin >= 0.6, blMin)
    say("임시표·마디줄 검사가 실제로 돌았음", accN >= 40 and blN >= 24, (accN, blN))
    say("겹침 검사 콘솔 오류 0건", not errs, errs[:4])
    ctx.close()


def notation_detail(b):
    """기둥 방향별 16분 꼬리(깃발)첨부와 16분 보조빔 위치."""
    print("\n== 16분 꼬리·보조빔 (v12) ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, device_scale_factor=3, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(700)
    flags_down, flags_up, fbad, bbad, checked, beams_total = 0, 0, [], [], 0, 0
    gap_min, ext_min, len_min = 99, 99, 99
    for pid in PARTS:
        pick_part(pg, pid, 380)
        f = pg.evaluate(FLAG_JS)
        m = pg.evaluate(BEAM_JS)
        flags_down += f["nDown"]
        flags_up += f["nUp"]
        gap_min = min(gap_min, f["minGapSp"])
        ext_min = min(ext_min, f["extMinSp"])
        len_min = min(len_min, f["lenMinSp"])
        checked += m["checked"]
        beams_total += m["beams"]
        print("   ", pid, "깃발 아래/위", f["nDown"], f["nUp"], "gap", f["minGapSp"],
              "ext", f["extMinSp"], "len", f["lenMinSp"], "bad", f["bad"],
              "| 빔", m["beams"], "2차", m["thin"], "checked", m["checked"], "bad", m["bad"])
        if f["badN"]:
            fbad.append((pid, f["bad"][:3]))
        if m["badN"]:
            bbad.append((pid, m["bad"][:3]))
    say("깃발은 모두 기둥 끝에 붙어 있음(틈 0, 실제 최대 %.2f칸)" % gap_min, gap_min <= 0.22, gap_min)
    say("깃발은 모두 기둥 오른쪽으로 벌어짐(≥ 0.8칸)", ext_min >= 0.8, ext_min)
    say("깃발 길이 2.6칸 이상", len_min >= 2.6, len_min)
    say("기둥 아래·위 깃발 모두 검사됨", flags_down >= 5 and flags_up >= 5, (flags_down, flags_up))
    say("16분 보조빔이 모두 첫째 빔 안쪽(음표 쪽)에 있음", not bbad, bbad[:2])
    say("보조빔 검사 표본 충분", checked >= 8, (checked, beams_total))
    say("꼬리·빔 콘솔 오류 0건", not errs, errs[:4])

    # 보고용 확대 그림 — 기둥 아래 16분이 있는 마디
    for pid, bar, name in [("tpt1", 19, "flag16-down"), ("euph2", 3, "flag16-down-euph2"), ("tuba", 18, "tuba-bar18")]:
        pick_part(pg, pid, 380)
        pg.evaluate("(b) => window.__bogey.staffPlace(b)", bar)
        pg.wait_for_timeout(450)
        r = pg.evaluate("""() => { const w = document.querySelector('#staffWrap').getBoundingClientRect();
            return {x: w.left, y: w.top, w: w.width, h: window.__bogey.staff.geo.sysH}; }""")
        pg.screenshot(path=f"{OUT}/v12-{name}.png",
                      clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
    ctx.close()

    # 안드로이드 '모바일 사이트' 모드 (글자 22px) — 320px 폭
    ctx = b.new_context(viewport={"width": 320, "height": 660}, device_scale_factor=2, locale="ko-KR")
    pg = ctx.new_page()
    goto(pg, BASE)
    pg.add_style_tag(content="html{font-size:22px !important}")
    pg.wait_for_timeout(400)
    pg.click("#startBtn")
    pg.wait_for_timeout(800)
    pg.screenshot(path=f"{OUT}/v12-320-mobile.png")
    ctx.close()


def transport_ui(b):
    """하단 네 단추: 높이 통일·한 줄 글씨·화면 안 (여러 화면·글자 크기)."""
    print("\n== 하단 단추 크기·글자 (v16) ==")
    cases = [(320, 660, None), (360, 760, None), (390, 844, None),
             (320, 660, "125%"), (360, 760, "125%"), (360, 540, "22px"), (360, 640, "22px")]
    for w, h, root in cases:
        tag = f"{w}x{h}" + (f" root={root}" if root else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        if root:
            pg.add_style_tag(content="html{font-size:%s !important}" % root)
        pg.wait_for_timeout(350)
        pg.click("#startBtn")
        pg.wait_for_timeout(700)
        r = pg.evaluate(TRANS_JS)
        say(f"{tag} 네 단추 높이 같음(차 {round(r['hMax'] - r['hMin'], 1)}px)",
            (r["hMax"] - r["hMin"]) <= 2, r["hs"])
        say(f"{tag} 네 단추 높이 34px(v16)", r["hMin"] == 34 and r["hMax"] == 34, r["hs"])
        say(f"{tag} 네 단추 글자 크기 11px로 같음(v16)", len(set(r["fs"])) == 1 and r["fs"][0] == "11px", r["fs"])
        txt = pg.evaluate("""() => ['playBtn','stopBtn','repeatBtn','metroBtn'].map(id => document.getElementById(id).innerText.replace(/\\s+/g,' ').trim())""")
        say(f"{tag} 단추 글자: ■ 처음·1회 반복·메트로놈(그림표 없음)",
            txt[1] == "■ 처음" and txt[2] == "1회 반복" and txt[3] == "메트로놈" and "🔁" not in "".join(txt) and "🥁" not in "".join(txt), txt)
        bad_lines = {k: v for k, v in r["labels"].items() if v > 1}
        say(f"{tag} 단추 글씨가 모두 한 줄(세로 글씨 없음)", not bad_lines, r["labels"])
        say(f"{tag} 단추 글씨 잘림 없음", not r["clip"], r["clip"])
        bad_mark = {k: v for k, v in r["mark"].items() if v != 1}
        say(f"{tag} 예비·도입·A·B·C 딱지 한 줄", not bad_mark, r["mark"])
        say(f"{tag} 네 단추가 화면 안", not r["outside"], r["outside"])
        pg.query_selector(".transport").screenshot(
            path=f"{OUT}/v12-transport-{w}x{h}" + ("-" + root.replace('%', 'pct') if root else "") + ".png")
        # 재생을 시작해 '예비' 단계에서도 글씨가 한 줄인지
        pg.click("#playBtn")
        pg.wait_for_timeout(260)
        rt = pg.evaluate(TRANS_JS)
        say(f"{tag} 예비 박 중에도 글씨 한 줄", rt["mark"].get("예비") == 1 and not
            {k: v for k, v in rt["labels"].items() if v > 1}, rt["mark"])
        say(f"{tag} 예비 박 중에도 높이 같음", (rt["hMax"] - rt["hMin"]) <= 2, rt["hs"])
        if not root:
            pg.screenshot(path=f"{OUT}/v12-{w}-playing.png")
        pg.click("#stopBtn")
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


BTN_JS = """
() => {
  const sel = '.transport button, #jumpRow .jump, .tabs .tab, #sumPill';
  const nodes = [...document.querySelectorAll(sel)].filter(e => {
    const cs = getComputedStyle(e);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && e.getClientRects().length;
  });
  const items = nodes.map(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return {k: (e.id || e.classList[0] || e.tagName), txt: e.textContent.replace(/\\s+/g, ' ').trim(),
            l: +r.left.toFixed(1), t: +r.top.toFixed(1), r: +r.right.toFixed(1), b: +r.bottom.toFixed(1),
            w: +r.width.toFixed(1), h: +r.height.toFixed(1), ws: cs.whiteSpace, fs: cs.fontSize,
            clip: e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1};
  });
  const over = [];
  for (let i = 0; i < items.length; i++)
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i], c = items[j];
      if (a.l < c.r - 1 && c.l < a.r - 1 && a.t < c.b - 1 && c.t < a.b - 1)
        over.push([a.txt + '/' + a.k, c.txt + '/' + c.k]);
    }
  const tr = [...document.querySelectorAll('.transport button')];
  const vw = innerWidth, vh = innerHeight;
  const outside = items.filter(x => x.r > vw + 1 || x.l < -1 || x.b > vh + 1 || x.t < -1)
                       .map(x => x.txt + ' ' + x.l + '..' + x.r);
  const heads = document.querySelector('.sheet-head').getBoundingClientRect();
  const low = items.filter(x => x.k === 'jump' || tr.some(e => (e.id || '') && x.k === e.id));
  return {items, over, outside,
          rows: [...new Set(items.map(x => Math.round(x.t)))].sort((a, b) => a - b),
          lowRows: [...new Set(low.map(x => Math.round(x.t)))].sort((a, b) => a - b),
          lowN: low.length,
          hs: tr.map(e => +e.getBoundingClientRect().height.toFixed(1)),
          fs: tr.map(e => getComputedStyle(e).fontSize),
          trTop: +tr[0].getBoundingClientRect().top.toFixed(1),
          headH: +heads.height.toFixed(1)};
}
"""


RAIL_JS = """
() => {
  const R = e => { const b = e.getBoundingClientRect();
    return {l: +b.left.toFixed(1), t: +b.top.toFixed(1), r: +b.right.toFixed(1), b: +b.bottom.toFixed(1),
            w: +b.width.toFixed(1), h: +b.height.toFixed(1)}; };
  const items = sel => [...document.querySelectorAll(sel)].map(e => {
    const cs = getComputedStyle(e);
    return {txt: e.textContent.replace(/\s+/g, ' ').trim(), ws: cs.whiteSpace, fs: cs.fontSize,
            clip: e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1, ...R(e)}; });
  const sum = items('#sumPill'), tabs = items('.tabs .tab'), jump = items('#jumpRow .jump'),
        trans = items('.transport button');
  const all = [...sum, ...tabs, ...jump, ...trans];
  const over = [];
  for (let i = 0; i < all.length; i++)
    for (let j = i + 1; j < all.length; j++) {
      const a = all[i], c = all[j];
      if (a.l < c.r - 1 && c.l < a.r - 1 && a.t < c.b - 1 && c.t < a.b - 1) over.push([a.txt, c.txt]);
    }
  const uniq = k => [...new Set(all.map(x => Math.round(x[k])))].sort((a, b) => a - b);
  const sheet = R(document.querySelector('.sheet'));
  const outside = all.filter(x => x.r > innerWidth + 1 || x.l < -1 || x.b > innerHeight + 1 || x.t < -1)
                     .map(x => x.txt + ' ' + x.l + '..' + x.r + ' y' + x.t + '..' + x.b);
  return {vw: innerWidth, vh: innerHeight, sw: document.documentElement.scrollWidth,
          sh: document.documentElement.scrollHeight, sheet, sum, tabs, jump, trans, over, outside,
          railL: Math.min(...all.map(x => x.l)), railR: Math.max(...all.map(x => x.r)),
          lefts: uniq('l'), tops: uniq('t')};
}
"""


def landscape(b):
    """휴대폰 가로 모드(v16): 악보는 왼쪽 70% 이상, 단추는 위 한 줄(탭·알약)과 오른쪽 단(점프·재생)에."""
    print("\n== 가로 모드 (v16) ==")
    for w, h, root in [(568, 320, None), (640, 360, None), (740, 360, None), (800, 360, None),
                       (568, 320, "22px"), (640, 360, "22px")]:
        tag = f"{w}x{h}" + (f" root={root}" if root else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        if root:
            pg.add_style_tag(content="html{font-size:%s !important}" % root)
        pg.wait_for_timeout(400)
        # 1) 표지: 시작 단추가 아래 끝에 붙지 않고 넉넉히 위에 있다
        cv = pg.evaluate("""() => { const b = document.querySelector('#startBtn').getBoundingClientRect();
            const m = document.querySelector('.mascot').getBoundingClientRect();
            return {top: Math.round(b.top), bottom: Math.round(b.bottom), vh: innerHeight,
                    vw: innerWidth, sw: document.documentElement.scrollWidth,
                    mascotTop: Math.round(m.top), mascotH: Math.round(m.height)}; }""")
        say(f"{tag} 표지: 시작 단추가 화면 안·아래 끝에서 24px 이상 위",
            cv["top"] >= 0 and cv["bottom"] <= cv["vh"] - 24 and cv["sw"] <= cv["vw"] and cv["mascotTop"] >= 0, cv)
        say(f"{tag} 표지: 시작 단추가 화면 위쪽 절반~2/3(아래에서 25% 이상 남음)",
            cv["bottom"] <= cv["vh"] * 0.78, cv)
        if not root and w in (568, 640):
            pg.screenshot(path=f"{OUT}/v15-cover-land-{w}x{h}.png")
        pg.click("#startBtn")
        pg.wait_for_timeout(800)
        r = pg.evaluate(LAND_JS)
        ov = pg.evaluate(OVERFLOW_JS)
        clip = pg.evaluate(CLIP_JS)
        t = pg.evaluate(TRANS_JS)
        bt = pg.evaluate(BTN_JS)
        sy = pg.evaluate(SYS_JS)
        rail = pg.evaluate(RAIL_JS)
        area = r["sheet"]["w"] * r["sheet"]["h"] / float(r["vw"] * r["vh"])
        print("   ", {k: r[k] for k in ("sw", "vw", "staff", "sheet")},
              "rail", rail["railL"], "..", rail["railR"], "sheet area %.3f" % area,
              "sys full", sy["full"], "tops", rail["tops"])
        # 2) 넘침·잘림·겹침 없음
        say(f"{tag} 가로 넘침 없음", r["sw"] <= r["vw"] and not ov["bad"] and not rail["outside"],
            (r["sw"], r["vw"], ov["bad"], rail["outside"]))
        say(f"{tag} 글자·단추 잘림 없음", not clip and not [x for x in rail["sum"] + rail["tabs"] + rail["jump"] + rail["trans"] if x["clip"]],
            (clip, [x["txt"] for x in rail["sum"] + rail["tabs"] + rail["jump"] + rail["trans"] if x["clip"]]))
        say(f"{tag} 오른쪽 단 단추끼리 겹침 없음", not rail["over"], rail["over"][:4])
        # 3) 왼쪽 악보가 화면 폭 70% 이상·면적 60% 이상(위 탭 한 줄 높이만큼 줄었다)
        say(f"{tag} 악보판 폭이 화면의 70% 이상 ({r['sheet']['w']}/{r['vw']} = {r['sheet']['w']/r['vw']*100:.1f}%)",
            r["sheet"]["w"] >= 0.70 * r["vw"], r["sheet"])
        say(f"{tag} 악보판 면적이 화면의 60% 이상 ({area*100:.1f}%)", area >= 0.60, r["sheet"])
        say(f"{tag} 악보판 높이 {r['staff']['h']}px (≥175)", r["staff"]["h"] >= 175, r["staff"])
        say(f"{tag} 악보는 왼쪽, 단추는 그 오른쪽",
            min(x["l"] for x in rail["jump"] + rail["trans"]) >= r["sheet"]["r"] - 1 and rail["sum"][0]["l"] >= r["sheet"]["r"] - 1,
            (min(x["l"] for x in rail["jump"] + rail["trans"]), rail["sum"][0]["l"], r["sheet"]["r"]))
        # 4) 악보 두 단 이상이 잘리지 않고 다 보임
        say(f"{tag} 악보 단 {sy['full']}개가 화면 안에 온전히(≥2)", sy["full"] >= 2, sy)
        say(f"{tag} 단이 g.sys로 묶여 있음", sy["nSys"] >= 2, sy["nSys"])
        say(f"{tag} 악보·오선이 그려짐",
            r["geo"]["sp"] >= 7 and pg.evaluate("() => document.querySelectorAll('#staffTrack .nh').length") > 40, r["geo"])
        say(f"{tag} 악보 머리줄이 얇음({bt['headH']}px ≤ 22)", bt["headH"] <= 22, bt["headH"])
        # 5) 위 한 줄: 탭 3(가로) + 설정 알약, 오른쪽 단: 점프 4(2×2) + 재생 4(2×2)
        say(f"{tag} 설정 알약 한 줄", len(rail["sum"]) == 1 and rail["sum"][0]["ws"] == "nowrap" and not rail["sum"][0]["clip"],
            rail["sum"])
        say(f"{tag} 탭 세 개가 화면 위 한 줄에 가로로", len(rail["tabs"]) == 3 and
            len({round(x["l"]) for x in rail["tabs"]}) == 3 and len({round(x["t"]) for x in rail["tabs"]}) == 1 and
            all(x["ws"] == "nowrap" for x in rail["tabs"]) and all(x["fs"] == "10.5px" for x in rail["tabs"]),
            [(x["txt"], x["l"], x["t"], x["fs"]) for x in rail["tabs"]])
        say(f"{tag} 점프 알약 네 개가 2×2", len(rail["jump"]) == 4 and
            len({round(x["l"]) for x in rail["jump"]}) == 2 and len({round(x["t"]) for x in rail["jump"]}) == 2 and
            all(abs(x["h"] - 24) <= 0.6 for x in rail["jump"]) and all(x["ws"] == "nowrap" for x in rail["jump"]),
            [(x["txt"], x["l"], x["t"], x["h"]) for x in rail["jump"]])
        say(f"{tag} 재생 단추 네 개가 2×2", len(rail["trans"]) == 4 and
            len({round(x["l"]) for x in rail["trans"]}) == 2 and len({round(x["t"]) for x in rail["trans"]}) == 2,
            [(x["txt"], x["l"], x["t"]) for x in rail["trans"]])
        say(f"{tag} 재생 단추 높이 모두 28px({bt['hs']})",
            (max(bt["hs"]) - min(bt["hs"])) <= 0.5 and abs(bt["hs"][0] - 28) <= 0.6, bt["hs"])
        say(f"{tag} 재생 단추 글자 10.5px로 같음·한 줄",            len(set(bt["fs"])) == 1 and bt["fs"][0] == "10.5px" and
            all(x["ws"] == "nowrap" for x in rail["trans"]) and
            not {k: v for k, v in t["labels"].items() if v > 1} and not {k: v for k, v in t["mark"].items() if v != 1},
            (bt["fs"], t["labels"], t["mark"]))
        say(f"{tag} 네 줄(탭·알약 / 점프 / 재생)이 서로 겹치지 않음",
            r["topbar"]["l"] >= r["tabs"]["r"] - 1 and
            r["tabs"]["b"] <= r["jump"]["t"] + 1 and r["jump"]["b"] <= r["transport"]["t"] + 1,
            (r["topbar"]["l"], r["tabs"]["r"], r["tabs"]["b"], r["jump"]["t"], r["jump"]["b"], r["transport"]["t"]))
        say(f"{tag} 단추가 모두 화면 안", not rail["outside"], rail["outside"][:4])
        say(f"{tag} 점프·재생이 악보 오른쪽 한 열에",
            min(x["l"] for x in rail["jump"] + rail["trans"]) >= r["sheet"]["r"] - 1 and
            r["vw"] - rail["railR"] <= 8 and rail["railR"] <= r["vw"] + 1,
            (min(x["l"] for x in rail["jump"] + rail["trans"]), r["sheet"]["r"], rail["railR"], r["vw"]))
        say(f"{tag} 악보판이 흰 종이(강제 다크 아님)",
            pg.evaluate("() => getComputedStyle(document.querySelector('#staffWrap')).backgroundColor") == "rgb(255, 253, 247)",
            pg.evaluate("() => getComputedStyle(document.querySelector('#staffWrap')).backgroundColor"))
        if not root and w in (640, 740):
            pg.screenshot(path=f"{OUT}/v15-practice-land-{w}x360.png")
        elif not root:
            pg.screenshot(path=f"{OUT}/v15-practice-land-{w}x{h}.png")
        else:
            pg.screenshot(path=f"{OUT}/v15-practice-land-{w}x{h}-{root}.png")
        # 설정 시트도 화면 안에 들어오는지
        pg.click("#sumPill")
        pg.wait_for_timeout(350)
        shx = pg.evaluate("""() => { const c = document.querySelector('.sheet-card').getBoundingClientRect();
            return {top: Math.round(c.top), bottom: Math.round(c.bottom), vh: innerHeight,
                    parts: document.querySelectorAll('#partRow .part').length}; }""")
        say(f"{tag} 설정 시트가 화면 안", shx["bottom"] <= shx["vh"] + 1 and shx["top"] >= 0 and shx["parts"] == 6, shx)
        pg.click("#setClose")
        pg.wait_for_timeout(250)
        # 음량·총보 화면도 머리 한 줄 + 판 전체
        for tab, nm in (("mix", "음량"), ("score", "총보")):
            pg.click(f'.tab[data-tab="{tab}"]')
            pg.wait_for_timeout(450)
            pm = pg.evaluate("""() => { const app = document.querySelector('#app');
                const p = document.querySelector('.pane:not([hidden])').getBoundingClientRect();
                return {disp: getComputedStyle(app).display, l: Math.round(p.left), w: Math.round(p.width),
                        h: Math.round(p.height), sw: document.documentElement.scrollWidth, vw: innerWidth,
                        sh: document.documentElement.scrollHeight, vh: innerHeight}; }""")
            say(f"{tag} {nm} 화면이 넘치지 않고 판이 큼", pm["disp"] == "grid" and pm["h"] >= pm["vh"] - 50 and
                pm["w"] >= pm["vw"] - 20 and pm["sw"] <= pm["vw"] and pm["sh"] <= pm["vh"] + 1, pm)
            if not root and w == 640:
                pg.screenshot(path=f"{OUT}/v15-landscape-{tab}-{w}x360.png")
        pg.click('.tab[data-tab="practice"]')
        pg.wait_for_timeout(300)
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


MOBILE_JS = """
() => {
  const wrap = document.querySelector('#staffWrap');
  const svg = document.querySelector('#staffTrack svg');
  const track = document.querySelector('#staffTrack');
  const wr = wrap.getBoundingClientRect();
  const sr = svg ? svg.getBoundingClientRect() : null;
  const tr = track.getBoundingClientRect();
  const cs = getComputedStyle(wrap);
  const sc = getComputedStyle(document.querySelector('.sheet'));
  const tb = document.querySelector('.transport').getBoundingClientRect();
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    rootFont: getComputedStyle(document.documentElement).fontSize,
    sw: document.documentElement.scrollWidth,
    wrap: [Math.round(wr.left), Math.round(wr.top), Math.round(wr.width), Math.round(wr.height)],
    svgW: sr ? Math.round(sr.width) : 0,
    svgH: sr ? Math.round(sr.height) : 0,
    trackTop: Math.round(tr.top),
    notes: document.querySelectorAll('#staffTrack .nh').length,
    staffLines: document.querySelectorAll('#staffTrack .sl').length,
    wrapBg: cs.backgroundColor, wrapScheme: cs.colorScheme,
    sheetBg: sc.backgroundImage.slice(0, 80), sheetScheme: sc.colorScheme,
    ink: getComputedStyle(track).color,
    transport: [Math.round(tb.top), Math.round(tb.bottom), Math.round(tb.left), Math.round(tb.right)]
  };
}
"""


def mobile(b):
    """안드로이드 '모바일 사이트' 모드: 루트 글자 확대 + 낮은 화면에서도 판·음표·단추가 멀쩡한지."""
    print("\n== 모바일 모드 (글자 확대·낮은 화면) ==")
    cases = [
        (360, 560, "150%"),
        (360, 540, "22px"),
        (360, 640, "22px"),
        (320, 540, "125%"),
    ]
    for w, h, root in cases:
        tag = f"{w}x{h} root={root}"
        ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        pg.add_style_tag(content="html{font-size:%s !important}" % root)
        pg.wait_for_timeout(450)
        # 표지: 시작 버튼이 화면 안에 들어와 누를 수 있어야 한다
        cv = pg.evaluate("""() => { const b = document.querySelector('#startBtn').getBoundingClientRect();
            const c = document.querySelector('.cover');
            return {top: Math.round(b.top), bottom: Math.round(b.bottom), vh: window.innerHeight,
                    vw: window.innerWidth, oh: c.scrollHeight, ch: c.clientHeight,
                    sw: document.documentElement.scrollWidth}; }""")
        say(f"{tag} 표지: 시작 버튼이 화면 안", cv["bottom"] <= cv["vh"] + 1 and cv["top"] >= 0 and cv["sw"] <= cv["vw"], cv)
        pg.screenshot(path=f"{OUT}/v11-mobile-{w}x{h}-{root.replace('%','pct')}-cover.png")
        pg.click("#startBtn")
        pg.wait_for_timeout(700)

        m = pg.evaluate(MOBILE_JS)
        check(pg, f"{tag} 연습")
        say(f"{tag} 가로 넘침 없음", m["sw"] <= m["vw"], (m["sw"], m["vw"]))
        say(f"{tag} 하단 조작부가 화면 안", m["transport"][1] <= m["vh"] + 1 and m["transport"][0] >= 0, m["transport"])
        say(f"{tag} 악보판이 찌그러지지 않음(높이 {m['wrap'][3]}px)", m["wrap"][3] >= 84, m["wrap"])
        say(f"{tag} 오선보가 판 폭에 꼭 맞음", abs(m["svgW"] - m["wrap"][2]) <= 2 and m["svgW"] > 200, (m["svgW"], m["wrap"][2]))
        say(f"{tag} 음표·오선이 그려짐", m["notes"] > 150 and m["staffLines"] > 0, (m["notes"], m["staffLines"]))
        say(f"{tag} 악보판이 흰 종이(강제 다크 아님)",
            m["wrapBg"] == "rgb(255, 253, 247)" and m["wrapScheme"] == "light" and
            "253, 247, 232" in m["sheetBg"] and m["sheetScheme"] == "light",
            (m["wrapBg"], m["wrapScheme"], m["sheetBg"][:50], m["sheetScheme"]))
        say(f"{tag} 음표가 검정 잉크", m["ink"] == "rgb(27, 31, 56)", m["ink"])
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        pg.screenshot(path=f"{OUT}/v11-mobile-{w}x{h}-{root.replace('%','pct')}-practice.png")
        pg.query_selector("#staffWrap").screenshot(path=f"{OUT}/v11-mobile-{w}x{h}-staff.png")
        ctx.close()

    # 기본(확대 없음)에서도 루트 글자 크기는 16px 로 고정되어야 한다
    ctx = b.new_context(viewport={"width": 360, "height": 760}, locale="ko-KR")
    pg = ctx.new_page()
    goto(pg, BASE)
    pg.wait_for_timeout(300)
    say("루트 글자 크기를 16px로 고정(rem 계산 보호)",
        pg.evaluate("() => getComputedStyle(document.documentElement).fontSize") == "16px",
        pg.evaluate("() => [getComputedStyle(document.documentElement).fontSize, getComputedStyle(document.body).webkitTextSizeAdjust]"))
    say("글자 자동 확대 끔(text-size-adjust 100%)",
        pg.evaluate("() => { const s = getComputedStyle(document.documentElement); return [s.textSizeAdjust, s.webkitTextSizeAdjust]; }") in
        ([ "100%", "100%" ], ["100%", "100%"], ["none", "100%"]),
        pg.evaluate("() => { const s = getComputedStyle(document.documentElement); return [s.textSizeAdjust, s.webkitTextSizeAdjust]; }"))
    ctx.close()


def v13(b):
    """v13: 표지 시작 단추가 작고 한 줄인지(글자 확대·가로 모드 포함), 보고용 그림."""
    print("\n== v13 표지 시작 단추·그림 ==")
    cases = [(320, 540, None), (320, 540, "125%"), (360, 540, "22px"),
             (640, 360, None), (640, 360, "22px")]
    for w, h, root in cases:
        tag = f"{w}x{h}" + (f" root={root}" if root else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        if root:
            pg.add_style_tag(content="html{font-size:%s !important}" % root)
        pg.wait_for_timeout(400)
        r = pg.evaluate(START_JS)
        say(f"{tag} 시작 단추 한 줄(줄바꿈 없음)", r["lines"] == 1 and r["textH"] <= 1.25, r)
        say(f"{tag} 시작 단추는 작게(높이 {r['h']}px ≤ 40)", r["h"] <= 40, r)
        say(f"{tag} 시작 단추가 화면 안·넘침 없음",
            r["bottom"] <= r["vh"] and r["top"] >= 0 and r["docSW"] <= r["vw"] and r["sw"] <= r["cw"] + 1, r)
        if w == 320 and h == 540 and root is None:
            pg.screenshot(path=f"{OUT}/v13-cover-320.png")
        if w == 640 and root is None:
            pg.click("#startBtn")
            pg.wait_for_timeout(900)
            pg.screenshot(path=f"{OUT}/v13-landscape-640x360.png")
            sy = pg.evaluate(SYS_JS)
            say("가로 640×360: 악보 단 2개 이상이 화면 안에", sy["full"] >= 2, sy)
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()

    # 360 폭 연주 화면 — 단추 크기·글자 크기가 한눈에 보이게
    ctx = b.new_context(viewport={"width": 360, "height": 740}, device_scale_factor=2, locale="ko-KR")
    pg = ctx.new_page()
    goto(pg, BASE)
    pg.wait_for_timeout(350)
    pg.click("#startBtn")
    pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/v13-360-playing.png")
    ctx.close()


TEXTZOOM_JS = """
(k) => {
  const els = [...document.querySelectorAll('body *')];
  const snap = els.map(el => [el, parseFloat(getComputedStyle(el).fontSize)]);
  snap.forEach(([el, fs]) => { if (fs) el.style.setProperty('font-size', (fs * k).toFixed(2) + 'px', 'important'); });
  return els.length;
}
"""

V16_JS = """
() => {
  const vw = innerWidth, vh = innerHeight;
  const sel = '.tab, #jumpRow .jump, .transport button, #sumPill';
  const els = [...document.querySelectorAll(sel)].filter(e => {
    const cs = getComputedStyle(e);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && e.getClientRects().length; });
  const bad = [], outside = [];
  els.forEach(e => {
    const t = e.textContent.replace(/\\s+/g, ' ').trim();
    if (e.scrollWidth > e.clientWidth + 1) bad.push(t + ' ' + e.scrollWidth + '>' + e.clientWidth);
    if (e.scrollHeight > e.clientHeight + 1 && getComputedStyle(e).overflow === 'hidden') bad.push(t + ' h' + e.scrollHeight + '>' + e.clientHeight);
    const r = e.getBoundingClientRect();
    if (r.bottom > vh + 1 || r.top < -1 || r.right > vw + 1 || r.left < -1)
      outside.push(t + ' ' + Math.round(r.left) + ',' + Math.round(r.top) + '..' + Math.round(r.right) + ',' + Math.round(r.bottom));
  });
  const R = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
    return {t: r.top, b: r.bottom, l: r.left, r: r.right}; };
  const rows = [['topbar', R('.topbar')], ['tabs', R('.tabs')], ['jump', R('.jump-row')], ['trans', R('.transport')]];
  const overlap = [];
  for (let i = 0; i < rows.length; i++)
    for (let j = i + 1; j < rows.length; j++) {
      const a = rows[i][1], c = rows[j][1];
      if (!a || !c) continue;
      const ox = Math.min(a.r, c.r) - Math.max(a.l, c.l), oy = Math.min(a.b, c.b) - Math.max(a.t, c.t);
      if (ox > 1 && oy > 1) overlap.push(rows[i][0] + '~' + rows[j][0] + ' ' + Math.round(ox) + 'x' + Math.round(oy));
    }
  const tr = [...document.querySelectorAll('.transport button')].map(e => ({w: e.getBoundingClientRect().width, t: e.getBoundingClientRect().top, id: e.id}));
  const sheet = document.querySelector('.sheet');
  const textW = tr.filter(x => x.id !== 'playBtn').map(x => +x.w.toFixed(1));
  return {vw: vw, vh: vh, n: els.length, bad: bad, outside: outside, overlap: overlap,
          docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
          sheetW: sheet ? Math.round(sheet.getBoundingClientRect().width) : vw,
          transRows: [...new Set(tr.map(x => Math.round(x.t)))].length,
          transEqual: (Math.max(...textW) - Math.min(...textW)) <= 1, textW: textW};
}
"""


def v16(b):
    """v16: 280px 세로 · 500×270 가로(글자 확대 1.35 포함)에서 단추가 잘리지도, 줄이 겹치지도 않는다."""
    print("\n== v16 초소형 화면(280·500×270) 단추 ==")
    cases = [(280, 560, 1.0, "portrait-280x560"),
             (280, 560, 1.35, "portrait-280x560-zoom135"),
             (500, 280, 1.0, "landscape-500x280"),
             (500, 270, 1.0, "landscape-500x270"),
             (500, 270, 1.35, "landscape-500x270-zoom135"),
             (480, 260, 1.35, "landscape-480x260-zoom135")]
    for w, h, k, name in cases:
        tag = f"{w}x{h}" + (f" 글자{k}" if k != 1.0 else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        pg.wait_for_timeout(300)
        pg.click("#startBtn")
        pg.wait_for_timeout(700)
        if k != 1.0:
            pg.evaluate(TEXTZOOM_JS, k)
            pg.wait_for_timeout(250)
        d = pg.evaluate(V16_JS)
        say(f"{tag} 단추·탭·알약 잘림 없음 (scrollWidth<=clientWidth, {d['n']}개)", not d["bad"], d["bad"][:6])
        say(f"{tag} 문서 넘침 없음", d["docW"] <= d["vw"] and d["docH"] <= d["vh"] + 1,
            (d["docW"], d["docH"], d["vw"], d["vh"]))
        say(f"{tag} 단추가 모두 화면 안", not d["outside"], d["outside"][:5])
        if "landscape" in name:
            say(f"{tag} 줄끼리 세로 겹침 0", not d["overlap"], d["overlap"][:4])
            say(f"{tag} 악보 폭 70% 이상 ({d['sheetW']}/{d['vw']}={d['sheetW']/d['vw']*100:.1f}%)",
                d["sheetW"] >= 0.70 * d["vw"], d["sheetW"])
        else:
            say(f"{tag} 재생 단추 네 개가 한 줄·글단추 세 개 폭 같음 {d['textW']}", d["transRows"] == 1 and d["transEqual"],
                (d["transRows"], d["textW"]))
        pg.screenshot(path=f"{OUT}/v16-{name}.png")
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


def v17(b):
    """v17: 삼성 인터넷 가로(≈385×162)와 500×235에서도 표지 시작 단추가 잘리지 않고,
    악보 두 단이 통째로 보인다(아래가 잘리지 않는다)."""
    print("\n== v17 표지·악보 두 단 (삼성 인터넷 가로·500×235) ==")
    cases = [(500, 235, 1.0, "500x235"),
             (500, 230, 1.0, "500x230"),
             (500, 235, 1.35, "500x235-zoom135"),
             (385, 162, 1.0, "385x162"),
             (370, 155, 1.0, "370x155"),
             (360, 150, 1.35, "360x150-zoom135")]
    for w, h, k, name in cases:
        tag = f"{w}x{h}" + (f" 글자{k}" if k != 1.0 else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        if k != 1.0:
            pg.add_style_tag(content="html{font-size:%dpx !important}" % round(16 * k))
        pg.wait_for_timeout(350)

        # 1) 표지 — 시작 단추가 화면 안에 통째로 (스크롤·잘림 없음)
        c = pg.evaluate(V17_COVER_JS)
        say(f"{tag} 표지 시작 단추가 화면 안(bottom {c['start']['b']} ≤ {c['vh']})",
            c["start"]["b"] <= c["vh"] - 1 and c["start"]["t"] >= 0, c)
        say(f"{tag} 표지가 스크롤 없이 한눈에(docH {c['docH']} ≤ {c['vh']})",
            c["docH"] <= c["vh"] + 1 and c["coverScroll"] <= 1, (c["docH"], c["vh"], c["coverScroll"]))
        say(f"{tag} 표지 시작 단추 잘림 없음", not c["startClip"], c["startClip"])
        pg.screenshot(path=f"{OUT}/v17-cover-{name}.png")

        # 2) 연습 화면 — 악보 두 단이 위아래로 통째로 보인다
        pg.click("#startBtn")
        pg.wait_for_timeout(750)
        d = pg.evaluate(V17_PRACTICE_JS)
        say(f"{tag} 악보 두 단이 화면 안에 온전히({d['full']}개 ≥ 2)", d["full"] >= 2, d)
        say(f"{tag} 둘째 단 아래가 잘리지 않음(bot {d['sys'][1]['b'] if len(d['sys']) > 1 else None} ≤ {d['wrap']['h']})",
            len(d["sys"]) > 1 and d["sys"][1]["b"] <= d["wrap"]["h"] + 1, d["sys"][:2])
        say(f"{tag} 오선 칸 {d['sp']}px (가로 화면에서 잘리지 않는 크기 ≥ 3.4)", d["sp"] >= 3.4, d["sp"])
        say(f"{tag} 연습 화면 넘침 없음", d["docW"] <= d["vw"] and d["docH"] <= d["vh"] + 1,
            (d["docW"], d["docH"], d["vw"], d["vh"]))
        pg.screenshot(path=f"{OUT}/v17-practice-{name}.png")

        # 3) 마디를 넘겨도(점프·재생) 두 단이 계속 온전히 보인다
        pg.click("#sumPill"); pg.wait_for_timeout(220)
        pg.click(".part[data-part='tbn']"); pg.wait_for_timeout(500)
        for idx, jump in enumerate(["#jumpRow .jump:nth-child(3)", "#jumpRow .jump:nth-child(4)"]):
            pg.click(jump); pg.wait_for_timeout(450)
            e2 = pg.evaluate(V17_PRACTICE_JS)
            say(f"{tag} 점프 {idx + 3} 뒤에도 두 단 온전({e2['full']}개)", e2["full"] >= 2, e2["sys"][:2])
        pg.click("#playBtn"); pg.wait_for_timeout(1600)
        e3 = pg.evaluate(V17_PRACTICE_JS)
        say(f"{tag} 재생 1.6초 뒤에도 두 단 온전({e3['full']}개)", e3["full"] >= 2, e3["sys"][:2])
        pg.click("#playBtn"); pg.wait_for_timeout(200)
        say(f"{tag} 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


V17_COVER_JS = """
() => {
  const vh = innerHeight, vw = innerWidth;
  const s = document.querySelector('#startBtn'), r = s.getBoundingClientRect();
  const cover = document.querySelector('.cover');
  return {vw, vh, docH: document.documentElement.scrollHeight, docW: document.documentElement.scrollWidth,
          coverScroll: cover.scrollHeight - cover.clientHeight,
          start: {t: +r.top.toFixed(1), b: +r.bottom.toFixed(1), l: +r.left.toFixed(1), rr: +r.right.toFixed(1)},
          startClip: [s.scrollWidth > s.clientWidth + 2 ? 'sw ' + s.scrollWidth + '>' + s.clientWidth : null,
                      s.scrollHeight > s.clientHeight + 2 ? 'sh ' + s.scrollHeight + '>' + s.clientHeight : null].filter(Boolean)};
}
"""

V17_PRACTICE_JS = """
() => {
  const w = document.getElementById('staffWrap'), wr = w.getBoundingClientRect();
  const g = window.__bogey && window.__bogey.staff ? window.__bogey.staff.geo : null;
  const sys = [...document.querySelectorAll('#staffTrack svg g.sys')].map(s => {
    const b = s.getBoundingClientRect();
    return {t: +(b.top - wr.top).toFixed(1), b: +(b.bottom - wr.top).toFixed(1),
            full: b.top >= wr.top - 1 && b.bottom <= wr.bottom + 1 && b.height > 10};
  }).filter(v => v.b > -6 && v.t < wr.height + 6).slice(0, 4);
  return {vw: innerWidth, vh: innerHeight, docW: document.documentElement.scrollWidth,
          docH: document.documentElement.scrollHeight,
          wrap: {w: +wr.width.toFixed(1), h: +wr.height.toFixed(1)},
          sp: g ? +g.sp.toFixed(2) : 0, slots: g ? g.slots : 0, sysH: g ? +g.sysH.toFixed(1) : 0,
          full: sys.filter(v => v.full).length, sys: sys};
}
"""


V18_SCORE_JS = """
() => {
  const q = s => document.querySelector(s);
  const bb = e => { const r = e.getBoundingClientRect();
    return {x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height),
            b: Math.round(r.bottom)}; };
  const sv = q('#scoreView'), img = q('#scoreImg');
  const vb = sv.getBoundingClientRect(), ib = img.getBoundingClientRect();
  const visible = Math.round(Math.max(0, Math.min(ib.bottom, vb.bottom) - Math.max(ib.top, vb.top)));
  const bar = ['#prevPg', '#pgText', '#scoreNow', '#zoomBtn', '#nextPg'].map(s => [s, bb(q(s))]);
  const over = [];
  for (let i = 0; i < bar.length; i++) for (let j = i + 1; j < bar.length; j++) {
    const a = bar[i][1], b = bar[j][1];
    if (a.x < b.x + b.w - 1 && b.x < a.x + a.w - 1 && a.y < b.y + b.h - 1 && b.y < a.y + a.h - 1)
      over.push(bar[i][0] + '/' + bar[j][0]);
  }
  const clip = ['#prevPg', '#pgText', '#scoreNow', '#zoomBtn', '#nextPg', '#pgText']
    .map(s => q(s)).filter(e => e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2)
    .map(e => (e.id || e.className) + ' ' + e.scrollWidth + '>' + e.clientWidth + '|' + e.scrollHeight + '>' + e.clientHeight);
  return {
    vw: innerWidth, vh: innerHeight,
    docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
    view: bb(sv), imgBox: bb(img), imgVisible: visible,
    imgComplete: img.complete, imgNat: [img.naturalWidth, img.naturalHeight],
    src: img.getAttribute('src'), scrollTop: Math.round(sv.scrollTop),
    pg: q('#pgText').textContent, now: q('#scoreNow').textContent,
    zoom: sv.classList.contains('zoom'), zlabel: q('#zoomBtn').textContent.trim(),
    bar: bar, over: over, clip: clip,
    inside: bar.filter(([s, b]) => b.y >= 0 && b.b <= innerHeight && b.x >= 0 && b.x + b.w <= innerWidth).length
  };
}
"""


def v18(b):
    """v18: 총보 탭 — 가로 385×162(삼성 인터넷)·500×235에서도 악보가 크게 보이고
    쪽 넘김·크게 보기가 위 한 줄에 모여 겹치지 않는다(제목만 보이던 46px 문제)."""
    print("\n== v18 총보 가로(385×162·500×235) ==")
    cases = [(385, 162, 90, "385x162"), (500, 235, 140, "500x235"),
             (370, 155, 85, "370x155"), (360, 150, 80, "360x150")]
    for w, h, need, name in cases:
        tag = f"{w}x{h} 총보"
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR",
                            is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        pg.click("#startBtn")
        pg.wait_for_timeout(600)
        pg.click(".tab[data-tab='score']")
        pg.wait_for_timeout(800)
        d = pg.evaluate(V18_SCORE_JS)
        print("   ", {k: d[k] for k in ("view", "imgVisible", "scrollTop", "pg", "now")})
        say(f"{tag}: 악보 그림이 실제로 받아졌다(complete·naturalWidth>0)",
            d["imgComplete"] is True and d["imgNat"][0] > 0, d["imgNat"])
        say(f"{tag}: 보이는 악보 높이 {d['imgVisible']}px ≥ {need} (화면 {d['vh']}px의 {d['imgVisible']/d['vh']*100:.0f}%)",
            d["imgVisible"] >= need, (d["imgVisible"], d["view"], d["imgBox"]))
        say(f"{tag}: 악보창이 0px로 찌그러지지 않음", d["view"]["h"] >= need, d["view"])
        say(f"{tag}: 악보가 악보창 안에서 시작(제목·여백 건너뜀, scrollTop {d['scrollTop']})",
            d["scrollTop"] >= 0 and d["imgBox"]["y"] <= d["view"]["y"] + 1, (d["scrollTop"], d["imgBox"], d["view"]))
        say(f"{tag}: 위 한 줄 단추 5개가 겹치지 않고 잘리지 않음",
            not d["over"] and not d["clip"], (d["over"], d["clip"]))
        say(f"{tag}: 단추가 모두 화면 안", d["inside"] == 5, d["bar"])
        say(f"{tag}: 화면 넘침 없음", d["docW"] <= d["vw"] and d["docH"] <= d["vh"] + 1, (d["docW"], d["docH"], d["vw"], d["vh"]))
        if name in ("385x162", "500x235"):
            pg.screenshot(path=f"{OUT}/v18-score-{name}.png")
        # 다음 쪽 — 그림이 2쪽으로 바뀌고 그 쪽 첫 단부터 보인다
        pg.click("#nextPg")
        pg.wait_for_timeout(800)
        d2 = pg.evaluate(V18_SCORE_JS)
        say(f"{tag}: 다음 쪽 → 2/6쪽·2쪽 그림", d2["pg"].startswith("2 /") and d2["src"].endswith("page-2.png"), (d2["pg"], d2["src"]))
        say(f"{tag}: 2쪽도 악보가 보임({d2['imgVisible']}px)", d2["imgVisible"] >= need and d2["imgComplete"], d2["imgVisible"])
        # 크게 보기 — 그림이 커지고 단추 글자가 바뀐다
        pg.click("#zoomBtn")
        pg.wait_for_timeout(400)
        d3 = pg.evaluate(V18_SCORE_JS)
        say(f"{tag}: 크게 보기 → 그림 폭 {d3['imgBox']['w']}px > {d2['imgBox']['w']}px·글자 '원래 크기'",
            d3["imgBox"]["w"] > d2["imgBox"]["w"] and "원래 크기" in d3["zlabel"], (d3["imgBox"]["w"], d3["zlabel"]))
        say(f"{tag}: 크게 보기에서도 넘침·겹침 없음", d3["docW"] <= d3["vw"] and not d3["over"], (d3["docW"], d3["over"]))
        pg.screenshot(path=f"{OUT}/v18-score-{name}-zoom.png")
        pg.click("#zoomBtn")
        pg.wait_for_timeout(250)
        # 이전 쪽으로 돌아오기
        pg.click("#prevPg")
        pg.wait_for_timeout(700)
        d4 = pg.evaluate(V18_SCORE_JS)
        say(f"{tag}: 이전 쪽 → 1/6쪽", d4["pg"].startswith("1 /") and d4["src"].endswith("page-1.png"), (d4["pg"], d4["src"]))
        say(f"{tag}: 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()

    # 세로 화면은 그대로 — 쪽 전체가 들어오면 제목까지 그대로 보이고 스크롤을 건드리지 않는다
    print("\n== v18 총보 세로(360×760) 회귀 ==")
    ctx = b.new_context(viewport={"width": 360, "height": 760}, device_scale_factor=2, locale="ko-KR")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    goto(pg, BASE)
    pg.click("#startBtn")
    pg.wait_for_timeout(600)
    pg.click(".tab[data-tab='score']")
    pg.wait_for_timeout(700)
    d = pg.evaluate(V18_SCORE_JS)
    say("360×760 총보: 제목부터 그대로(스크롤 0)", d["scrollTop"] == 0, d["scrollTop"])
    say("360×760 총보: 한 쪽이 다 들어옴", d["imgBox"]["h"] <= d["view"]["h"] + 1, (d["imgBox"], d["view"]))
    say("360×760 총보: 넘침·겹침 없음", d["docW"] <= d["vw"] and not d["over"], (d["docW"], d["over"]))
    say("360×760 총보: 콘솔 오류 0건", not errs, errs[:3])
    ctx.close()


V18_SET_JS = """
() => {
  const card = document.querySelector('.sheet-card');
  const cr = card.getBoundingClientRect(), cs = getComputedStyle(card);
  const btns = [...document.querySelectorAll('#partRow .part, #modeRow .mode, #tempoRow .tempo')];
  const name = el => el.textContent.trim().replace(/\\s+/g, ' ').slice(0, 10);
  const clip = btns.filter(el => el.scrollWidth > el.clientWidth + 1)
    .map(el => name(el) + ' ' + el.scrollWidth + '>' + el.clientWidth);
  const outside = btns.filter(el => {
    const r = el.getBoundingClientRect();
    return r.left < -1 || r.right > innerWidth + 1 || r.right > cr.right + 1;
  }).map(el => name(el) + ' ' + Math.round(el.getBoundingClientRect().right));
  const inView = el => { const r = el.getBoundingClientRect(); return r.top >= -1 && r.bottom <= innerHeight + 1; };
  return {
    vw: innerWidth, vh: innerHeight, docW: document.documentElement.scrollWidth,
    card: {x: Math.round(cr.x), y: Math.round(cr.y), w: Math.round(cr.width), h: Math.round(cr.height),
           bottom: Math.round(cr.bottom), sw: card.scrollWidth, cw: card.clientWidth,
           sh: card.scrollHeight, ch: card.clientHeight, top: Math.round(card.scrollTop)},
    oy: cs.overflowY, touch: cs.touchAction,
    scrollable: card.scrollHeight > card.clientHeight + 1,
    cardClipX: card.scrollWidth > card.clientWidth + 1,
    nPart: document.querySelectorAll('#partRow .part').length,
    nMode: document.querySelectorAll('#modeRow .mode').length,
    nTempo: document.querySelectorAll('#tempoRow .tempo').length,
    clip: clip, outside: outside,
    modeH: [...document.querySelectorAll('#modeRow .mode')].map(el => Math.round(el.getBoundingClientRect().height)),
    partH: [...document.querySelectorAll('#partRow .part')].map(el => Math.round(el.getBoundingClientRect().height)),
    top: inView(document.querySelector('#setClose')),
    tempo: inView(document.querySelector('#tempoRow')),
    done: inView(document.querySelector('#setDone')),
    hint: inView(document.querySelector('.set-hint'))
  };
}
"""


def v18_settings(b):
    """v18: 설정 창 — 좁은 세로(280×560)·낮은 가로(385×162)에서 글자가 잘리지 않고,
    카드 안에서 밀어 내려 빠르기·적용 단추까지 닿는다."""
    print("\n== v18 설정 창(280×560·385×162) ==")
    for w, h, root, shot in [(280, 560, None, "280x560"), (385, 162, None, "385x162"),
                             (280, 560, 150, None), (320, 640, None, None)]:
        tag = f"{w}x{h} 설정" + (f" (글자 {root}%)" if root else "")
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR",
                            is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        if root:
            pg.add_style_tag(content="html{font-size:%d%% !important}" % root)
        pg.click("#startBtn")
        pg.wait_for_timeout(500)
        pg.click("#sumPill")
        pg.wait_for_timeout(400)
        d = pg.evaluate(V18_SET_JS)
        print("   ", {k: d[k] for k in ("card", "oy", "scrollable", "clip", "outside")})
        say(f"{tag}: 파트6·듣기3·빠르기3 단추가 모두 있음",
            d["nPart"] == 6 and d["nMode"] == 3 and d["nTempo"] == 3, (d["nPart"], d["nMode"], d["nTempo"]))
        say(f"{tag}: 단추 글자가 하나도 잘리지 않음", not d["clip"], d["clip"])
        say(f"{tag}: 단추가 카드·화면 밖으로 나가지 않음", not d["outside"] and not d["cardClipX"],
            (d["outside"], d["cardClipX"]))
        say(f"{tag}: 화면 가로 넘침 없음", d["docW"] <= d["vw"], (d["docW"], d["vw"]))
        say(f"{tag}: 카드가 화면 안(위 {d['card']['y']}·아래 {d['card']['bottom']} ≤ {d['vh']})",
            d["card"]["y"] >= 0 and d["card"]["bottom"] <= d["vh"] + 1, d["card"])
        say(f"{tag}: 내용이 넘칠 때만 카드가 스크롤된다(overflowY {d['oy']})",
            (not d["scrollable"]) or d["oy"] in ("auto", "scroll"), (d["scrollable"], d["oy"]))
        if d["scrollable"]:
            # 손가락으로 실제로 밀어 내린다(예전에는 document touchmove 잠금 때문에 안 움직였다)
            cdp = ctx.new_cdp_session(pg)
            tx, ty = int(w / 2), int(h) - 20
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": tx, "y": ty, "id": 1}]})
            for i in range(1, 9):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": tx, "y": ty - i * 9, "id": 1}]})
                pg.wait_for_timeout(15)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            pg.wait_for_timeout(500)
            s1 = pg.evaluate(V18_SET_JS)
            say(f"{tag}: 손가락으로 밀면 카드가 내려간다(스크롤 {s1['card']['top']}px > 0)",
                s1["card"]["top"] > 0, s1["card"])
            pg.evaluate("() => { const c = document.querySelector('.sheet-card'); c.scrollTop = c.scrollHeight; }")
            pg.wait_for_timeout(250)
            s1 = pg.evaluate(V18_SET_JS)
            say(f"{tag}: 끝까지 내리면 빠르기·적용 단추가 보임",
                s1["done"] and s1["tempo"], (s1["card"]["top"], s1["done"], s1["tempo"]))
            say(f"{tag}: 끝까지 내려도 단추 글자 잘림 없음", not s1["clip"] and not s1["outside"], s1["clip"])
            pg.screenshot(path=f"{OUT}/v18-settings-{shot or tag}-bottom.png")
            pg.evaluate("() => { document.querySelector('.sheet-card').scrollTop = 0; }")
            pg.wait_for_timeout(200)
        else:
            say(f"{tag}: 스크롤 없이 빠르기·적용 단추가 다 보임", d["done"] and d["tempo"], (d["done"], d["tempo"]))
        say(f"{tag}: 닫기 단추가 화면 안", d["top"], d["card"])
        if shot:
            pg.screenshot(path=f"{OUT}/v18-settings-{shot}.png")
        # 빠르기를 실제로 고르면 설정이 먹고 창이 닫힌다(앱 동작), 다시 열어 '적용' 단추도 확인
        pg.click("#tempoRow .tempo:nth-child(2)")
        pg.wait_for_timeout(350)
        back_ok = pg.evaluate("() => document.querySelector('#setSheet').hidden && !document.querySelector('#app').hidden")
        say(f"{tag}: 빠르기 골라 적용 → 설정이 닫히고 악보 화면", back_ok, back_ok)
        pg.click("#sumPill")
        pg.wait_for_timeout(350)
        pg.click("#setDone")
        pg.wait_for_timeout(300)
        say(f"{tag}: '이 설정으로 악보 보기'도 설정을 닫음",
            pg.evaluate("() => document.querySelector('#setSheet').hidden"), None)
        say(f"{tag}: 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()




# ── 셋잇단 '3' (v19) ──
V19_TRIP_JS = r"""
() => {
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const geo = window.__bogey.staff.geo, sp = geo.sp;
  const B = el => { const r = el.getBBox(); return {x0: r.x, x1: r.x + r.width, y0: r.y, y1: r.y + r.height}; };
  const ovl = (a, b) => Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 0.05 &&
                        Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 0.05;
  const gapY = (a, b) => Math.max(a.y0, b.y0) - Math.min(a.y1, b.y1);   // 양수면 위아래로 떨어짐
  const SELS = ['.stem', '.beam', '.nh', '.ledger', '.bl', '.rest', '.dot', '.acc', '.mark', '.ending', '.dyn', '.bar-no', '.marc', '.stac', '.tie'];
  const others = [];
  SELS.forEach(s => svg.querySelectorAll(s).forEach(el => others.push({k: s, b: B(el)})));

  const trips = [...svg.querySelectorAll('.trip')];
  const hits = [], clipped = [], sysOut = [];
  let minGap = 1e9, minH = 1e9, minW = 1e9, minGapAt = null, fontBad = [];
  const vb = svg.viewBox.baseVal;
  trips.forEach(grp => {
    const txt = grp.querySelector('text');
    if (!txt) { hits.push({why: 'no-text'}); return; }
    const bt = B(txt);
    const paths = [...grp.querySelectorAll('path')].map(B);
    const sys = grp.closest('.sys');
    const bars = sys.dataset.bars.split('-').map(Number);
    const gb = geo.bars.find(q => q.bar === bars[0]);
    const sysTop = gb ? gb.sys * geo.sysH : null;   // 그 단이 차지하는 칸의 위쪽 끝
    if (txt.textContent !== '3') hits.push({bar: bars[0], why: 'not-3'});
    if (txt.getAttribute('text-anchor') !== 'middle') hits.push({bar: bars[0], why: 'anchor'});
    if (+txt.getAttribute('font-weight') < 600) fontBad.push({bar: bars[0], w: txt.getAttribute('font-weight')});
    if (txt.getAttribute('font-style') !== 'italic') fontBad.push({bar: bars[0], style: txt.getAttribute('font-style')});
    const fs = parseFloat(txt.getAttribute('font-size'));
    if (Math.abs(fs - sp * 1.55) > 0.3) fontBad.push({bar: bars[0], fs: +fs.toFixed(2), want: +(sp * 1.55).toFixed(2)});
    minH = Math.min(minH, bt.y1 - bt.y0);
    minW = Math.min(minW, bt.x1 - bt.x0);
    others.forEach(o => { if (ovl(bt, o.b)) hits.push({bar: bars[0], k: o.k, kind: 'text'}); });
    paths.forEach(p => others.forEach(o => { if (ovl(p, o.b)) hits.push({bar: bars[0], k: o.k, kind: 'path'}); }));
    paths.forEach(p => { if (ovl(p, bt)) hits.push({bar: bars[0], why: 'bracket-through-3'}); });
    // 빔·기둥과는 위아래로 떨어져 있어야 한다(겹침이 아니라 '틈'으로 잰다)
    others.forEach(o => {
      if (!ovl({x0: bt.x0, x1: bt.x1, y0: bt.y0, y1: bt.y1}, {x0: o.b.x0, x1: o.b.x1, y0: o.b.y0, y1: o.b.y1})) {
        const dx = Math.max(bt.x0, o.b.x0) - Math.min(bt.x1, o.b.x1);
        if (dx < 0 && (o.k === '.beam' || o.k === '.stem')) {
          const gp = gapY(bt, o.b) / sp;
          if (Math.abs(gp) < minGap) { minGap = Math.abs(gp); minGapAt = {bar: bars[0], k: o.k, sp: +gp.toFixed(2)}; }
        }
      }
    });
    if (bt.y0 < 0 || bt.y1 > vb.height) clipped.push({bar: bars[0], y: [+bt.y0.toFixed(1), +bt.y1.toFixed(1)]});
    if (sysTop !== null && (bt.y0 < sysTop - 0.5 || bt.y1 > sysTop + geo.sysH + 0.5))
      sysOut.push({bar: bars[0], y0: +bt.y0.toFixed(1), sysTop: +sysTop.toFixed(1)});
  });

  // 데이터: 이 파트에 셋잇단 묶음이 몇 개인가(같은 박 안의 trip 음표 묶음)
  const part = window.__bogey.scoreData.parts[window.__bogey.state.part];
  const runs = [];
  (part ? part.bars : []).forEach((bar, bi) => {
    const evs = bar.filter(e => e[0] === 0 && e[7]);
    let i = 0;
    while (i < evs.length) {
      let j = i;
      while (j + 1 < evs.length && Math.floor(evs[j + 1][1] / 4) === Math.floor(evs[i][1] / 4)) j++;
      if (j - i + 1 >= 2) runs.push({bar: bi + 1, n: j - i + 1});
      i = j + 1;
    }
  });
  const beats = window.__bogey.scoreData.parts[window.__bogey.state.part];
  return {part: window.__bogey.state.part, sp: +sp.toFixed(2), vbH: +vb.height.toFixed(1),
          trips: trips.length, runs: runs.length, runBars: runs.map(r => r.bar),
          runSizes: runs.map(r => r.n), hits: hits.length, hs: hits.slice(0, 8),
          clipped: clipped.length, cs: clipped.slice(0, 4), sysOut: sysOut.length, so: sysOut.slice(0, 4),
          fontBad: fontBad.length, fb: fontBad.slice(0, 4),
          minHSp: minH === 1e9 ? null : +(minH / sp).toFixed(2), minWSp: minW === 1e9 ? null : +(minW / sp).toFixed(2),
          minGapSp: minGap === 1e9 ? null : +minGap.toFixed(2), minGapAt: minGapAt};
}
"""
def v19(b):
    """v19: 셋잇단 '3' — 6파트 44마디의 모든 셋잇단이 기둥·빔·음표·덧줄·마디줄과
    하나도 겹치지 않고, 오선 단 위아래로 잘리지 않으며, 굵은 기울임 '3'으로 또렷한가."""
    print("\n== v19 셋잇단 '3' (20·24·26마디) ==")
    plan = [(360, 760, PARTS, "세로 360×760"),
            (500, 235, ["euph1", "tbn", "tuba", "tpt1"], "가로 500×235"),
            (385, 162, ["euph1", "tbn", "tuba", "tpt1"], "가로 385×162")]
    for w, h, parts, tag in plan:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                            locale="ko-KR", is_mobile=(w < 400), has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        pg.click("#startBtn")
        pg.wait_for_timeout(650)
        tot = 0
        for pid in parts:
            pick_part(pg, pid, 400)
            d = pg.evaluate(V19_TRIP_JS)
            tot += d["trips"]
            print("   ", tag, pid, d)
            say(f"{tag} {pid}: 셋잇단 묶음 {d['runs']}개가 모두 '3'으로 그려짐(그림 {d['trips']}개)",
                d["trips"] == d["runs"], (d["runBars"], d["runSizes"]))
            say(f"{tag} {pid}: '3'이 기둥·빔·음표·덧줄·마디줄·쉼표·점·임시표와 겹침 0",
                d["hits"] == 0, d["hs"])
            say(f"{tag} {pid}: 괄호가 '3'을 가로지르지 않음", not any(x.get("why") == "bracket-through-3" for x in d["hs"]), d["hs"])
            say(f"{tag} {pid}: '3'이 단 위아래로 잘리지 않음", d["clipped"] == 0 and d["sysOut"] == 0, (d["cs"], d["so"]))
            say(f"{tag} {pid}: '3'은 굵은 기울임 글씨(크기 1.55칸)", d["fontBad"] == 0, d["fb"])
            if d["trips"]:
                say(f"{tag} {pid}: '3' 글자 크기 {d['minWSp']}×{d['minHSp']}칸 (0.4×0.8칸 이상)",
                    d["minWSp"] >= 0.4 and d["minHSp"] >= 0.8, (d["minWSp"], d["minHSp"]))
        say(f"{tag}: 셋잇단 검사가 실제로 돌았음(모두 {tot}개)", tot >= (3 if w == 360 else 9), tot)
        say(f"{tag}: 셋잇단 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


# ── 셋잇단 괄호 기울기 (v20) ──
V20_TRIP_JS = r"""
() => {
  const svg = document.querySelector('#staffTrack svg');
  if (!svg) return {err: 'no-svg'};
  const geo = window.__bogey.staff.geo, sp = geo.sp;
  const B = el => { const r = el.getBBox(); return {x0: r.x, x1: r.x + r.width, y0: r.y, y1: r.y + r.height}; };
  const ov = (a, b) => Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 0.05 &&
                        Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 0.05;
  const SELS = ['.stem', '.beam', '.nh', '.ledger', '.bl', '.rest', '.dot', '.acc', '.mark', '.ending', '.dyn', '.bar-no', '.marc', '.stac', '.tie'];
  const others = [];
  SELS.forEach(s => svg.querySelectorAll(s).forEach(el => others.push({k: s, b: B(el)})));
  const vb = svg.viewBox.baseVal;
  const num = d => (d.match(/-?\d+(\.\d+)?/g) || []).map(Number);

  const rows = [], bad = [];
  let hits = 0, clipped = 0, tilted = 0, flat = 0;
  [...svg.querySelectorAll('.trip')].forEach(grp => {
    const txt = grp.querySelector('text');
    const paths = [...grp.querySelectorAll('path')];
    const sys = grp.closest('.sys');
    const bar = +sys.dataset.bars.split('-')[0];
    const staffTop = Math.min(...[...sys.querySelectorAll('.sl line')].map(l => B(l).y0));
    const x0 = +grp.dataset.x0, y0 = +grp.dataset.y0, x1 = +grp.dataset.x1, y1 = +grp.dataset.y1;
    const slope = +grp.dataset.slope;
    // 1) 줄 두 토막의 실제 기하 — 왼쪽은 끝 두 점, 오른쪽은 첫 두 점
    const L = num(paths[0].getAttribute('d')), R = num(paths[1].getAttribute('d'));
    const sL = (L[5] - L[3]) / (L[4] - L[2]);
    const sR = (R[3] - R[1]) / (R[2] - R[0]);
    if (Math.abs(sL - slope) > 0.02 || Math.abs(sR - slope) > 0.02)
      bad.push({bar, why: 'path-slope', sL: +sL.toFixed(3), sR: +sR.toFixed(3), slope});
    if (Math.abs((y1 - y0) - slope * (x1 - x0)) > 0.6)
      bad.push({bar, why: 'end-not-on-line', dy: +(y1 - y0).toFixed(1), slope});
    // 2) 괄호 밑 음표들의 윤곽 — 괄호 양끝 안쪽(0.45칸)에 중심이 있는 음표 머리
    const nh = [...sys.querySelectorAll('.nh')].map(B)
      .filter(n => { const cx = (n.x0 + n.x1) / 2; return cx > x0 + sp * 0.4 && cx < x1 - sp * 0.4; })
      .sort((a, b) => a.x0 - b.x0);
    const cy = nh.map(n => (n.y0 + n.y1) / 2);
    const rise = cy.length > 1 ? cy[cy.length - 1] - cy[0] : 0;
    const sExp = rise / Math.max(1, (x1 - x0) - sp * 0.9);
    // 3) 기울기가 음높이 흐름과 같은 쪽·같은 크기인가
    if (Math.abs(rise) < sp * 0.4) {
      flat++;
      if (Math.abs(slope) > 0.005) bad.push({bar, why: 'flat-run-but-tilted', slope});
    } else {
      tilted++;
      if (Math.sign(slope) !== Math.sign(sExp))
        bad.push({bar, why: 'wrong-direction', slope, sExp: +sExp.toFixed(3), rise: +(rise / sp).toFixed(2)});
      else if (Math.abs(slope - sExp) > 0.02 + 0.12 * Math.abs(sExp))
        bad.push({bar, why: 'slope-mismatch', slope, sExp: +sExp.toFixed(3), rise: +(rise / sp).toFixed(2)});
    }
    // 4) 음표 머리·오선과의 틈
    let minGap = 1e9, staffGap = 1e9;
    nh.forEach(n => {
      const cx = (n.x0 + n.x1) / 2;
      const yl = y0 + slope * (cx - x0);
      minGap = Math.min(minGap, (n.y0 - yl) / sp);
    });
    staffGap = (staffTop - (Math.max(y0, y1) + sp * 0.5)) / sp;   // tick 끝과 오선 윗줄
    if (minGap < 0.85) bad.push({bar, why: 'too-close-to-note', gap: +minGap.toFixed(2)});
    if (staffGap < 0.25) bad.push({bar, why: 'touches-staff', gap: +staffGap.toFixed(2)});
    // 5) 겹침·잘림
    const bt = B(txt);
    let h = 0;
    paths.map(B).forEach(p => others.forEach(o => { if (ov(p, o.b)) { hits++; h++; } }));
    others.forEach(o => { if (ov(bt, o.b)) { hits++; h++; } });
    if (bt.y0 < 0 || bt.y1 > vb.height) clipped++;
    rows.push({bar, slope: +slope.toFixed(3), sExp: +sExp.toFixed(3), riseSp: +(rise / sp).toFixed(2),
               notes: nh.length, minGapSp: +minGap.toFixed(2), staffGapSp: +staffGap.toFixed(2), h});
  });
  const part = window.__bogey.scoreData.parts[window.__bogey.state.part];
  const runs = [];
  (part ? part.bars : []).forEach((bar, bi) => {
    const evs = bar.filter(e => e[0] === 0 && e[7]);
    let i = 0;
    while (i < evs.length) {
      let j = i;
      while (j + 1 < evs.length && Math.floor(evs[j + 1][1] / 4) === Math.floor(evs[i][1] / 4)) j++;
      if (j - i + 1 >= 2) runs.push({bar: bi + 1, n: j - i + 1, steps: evs.slice(i, j + 1).map(e => e[3])});
      i = j + 1;
    }
  });
  // 데이터에도 기울어야 할 묶음(첫 음→끝 음 1칸 이상)이 있는가
  const wantTilt = runs.filter(r => Math.abs(r.steps[r.steps.length - 1] - r.steps[0]) / 2 >= 0.5).length;
  return {part: window.__bogey.state.part, sp: +sp.toFixed(2), trips: rows.length, runs: runs.length,
          tilted, flat, wantTilt, hits, clipped, rows, bad: bad.slice(0, 8), nbad: bad.length};
}
"""
def v20(b):
    """v20: 셋잇단 괄호가 빔·음높이 흐름을 따라 기울어지는가 —
    그려진 줄의 실제 기울기가 음표 윤관과 같은 쪽·같은 크기이고, 음표·오선과 겹치지 않는가."""
    print("\n== v20 셋잇단 괄호 기울기 (20·24·26마디) ==")
    plan = [(360, 760, PARTS, "세로 360×760"),
            (500, 235, ["euph1", "tbn", "tuba", "tpt1"], "가로 500×235"),
            (385, 162, ["euph1", "tbn", "tuba", "tpt1"], "가로 385×162")]
    for w, h, parts, tag in plan:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                            locale="ko-KR", is_mobile=(w < 400), has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        goto(pg, BASE)
        pg.click("#startBtn")
        pg.wait_for_timeout(650)
        tot_tilt = 0
        for pid in parts:
            pick_part(pg, pid, 400)
            d = pg.evaluate(V20_TRIP_JS)
            print("   ", tag, pid, {k: d.get(k) for k in ("sp", "trips", "runs", "tilted", "flat", "wantTilt", "hits", "clipped", "nbad")})
            for r in d.get("rows", []):
                print("      ", r)
            say(f"{tag} {pid}: 괄호 {d['trips']}개가 음표 윤곽과 같은 쪽으로 기움(기운 괄호 {d['tilted']}개)",
                d["trips"] == d["runs"] and d["tilted"] == d["wantTilt"], (d["tilted"], d["wantTilt"]))
            say(f"{tag} {pid}: 그려진 줄의 실제 기울기가 음표 윤관과 같음(방향·크기)",
                not any(x.get("why") in ("wrong-direction", "slope-mismatch", "flat-run-but-tilted", "path-slope", "end-not-on-line") for x in d["bad"]), d["bad"])
            say(f"{tag} {pid}: 괄호가 음표에서 0.85칸 이상·오선 윗줄에서 0.25칸 이상 떨어짐",
                not any(x.get("why") in ("too-close-to-note", "touches-staff") for x in d["bad"]), d["bad"])
            say(f"{tag} {pid}: 기운 괄호도 기둥·빔·음표·오선과 겹침 0", d["hits"] == 0 and d["nbad"] == 0, (d["hits"], d["bad"]))
            say(f"{tag} {pid}: 괄호가 단 위아래로 잘리지 않음", d["clipped"] == 0, d["clipped"])
            tot_tilt += d["tilted"]
        say(f"{tag}: 기운 괄호를 실제로 재었음(모두 {tot_tilt}개)", tot_tilt >= (2 if w == 360 else 4), tot_tilt)
        say(f"{tag}: 기울기 검사 콘솔 오류 0건", not errs, errs[:3])
        ctx.close()


def run():
    import serve_bogey
    serve_bogey.start(8813)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=[
            "--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
        layout(b)
        funcs(b)
        transport(b)
        transport_ui(b)
        landscape(b)
        mobile(b)
        score_ui(b)
        collisions(b)
        notation_detail(b)
        v13(b)
        v16(b)
        v17(b)
        v18(b)
        v18_settings(b)
        v19(b)
        v20(b)
        b.close()
    print("\n" + ("모두 통과" if not fails else f"실패 {len(fails)}건:\n- " + "\n- ".join(fails)))
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(run())
