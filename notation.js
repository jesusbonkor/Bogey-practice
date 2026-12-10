/* ══════════════════════════════════════════════════════════════
   보기 대령 행진곡 — 실제 오선 파트보 SVG 렌더러
   · score.js 의 파트별 음·쉼표 데이터를 5선지에 그린다.
   · 음자리표·쉼표·임시표는 Bravura(SMuFL) 글리프 path(glyphs.js)로,
     음표 머리는 또렷하게 보이도록 타원으로 그린다.
   · 한 단에 2~4마디. 마디 안 음 위치는 음가에 따라 고르게(비례 배치) 잡고,
     같은 배치 함수를 재생선에 그대로 써서 소리와 화면이 어긋나지 않게 한다.
   ══════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var G = window.BOGEY_GLYPHS || {};

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function n1(v) { return Math.round(v * 10) / 10; }

  /* ─────────── 잉크 폭 (오선 칸 단위) ───────────
     마디줄·임시표에 음표가 닿지 않게 하려면, 실제로 그려지는 글리프의 가로 폭을
     미리 알아야 한다. 아래 값은 glyphs.js 의 path 를 그대로 재서 잰 값이다. */
  var NH_X = 0.54;          // 20° 기울인 음표 머리의 가로 반폭 (0.55·0.42 타원)
  var STEM_X = 0.57;        // 기둥이 서는 쪽 반폭
  var LEDGE_X = 0.88;       // 덧줄 반폭
  var DOT_R = 1.22;         // 점 하나의 오른쪽 끝 (x + 0.77 + 0.40 + 여유)
  var DOT2_R = 1.74;        // 겹점의 오른쪽 끝
  var FLAG_R = 1.74;        // 홑 8·16분 깃발의 오른쪽 끝 (기둥 0.51 + 글리프 1.22)
  var ACC_W = { 1: 0.90, 2: 0.81, 3: 0.60 };   // ♯ ♭ ♮ 잉크 폭 (k×0.9 반영)
  var ACC_NECK = 0.80;      // 임시표 오른쪽 끝과 음표 중심 사이
  var CLEAR = 0.42;         // 잉크와 잉크 사이 최소 틈

  function accSpan(acc) { return ACC_NECK + (ACC_W[acc] || 0.62); }

  function restBox(d) {         // 쉼표 잉크 반폭 {l,r}
    if (d >= 8) return { l: 0.57, r: 0.58 };
    if (d >= 4) return { l: 0.55, r: 0.55 };
    if (d >= 2) return { l: 0.50, r: 0.50 };
    return { l: 0.62, r: 0.70 };
  }

  function evLeft(e) {          // 사건의 왼쪽 잉크 (중심 기준)
    if (e[0] === 1) return restBox(e[2]).l;
    var l = NH_X;
    if (e[4]) l = Math.max(l, accSpan(e[4]));
    if (e[3] >= 0) l = Math.max(l, STEM_X);          // 기둥 아래로 = 왼쪽
    if (Math.abs(e[3]) > 4) l = Math.max(l, LEDGE_X);
    return l;
  }

  function evRight(e, beamed) { // 사건의 오른쪽 잉크
    if (e[0] === 1) return restBox(e[2]).r;
    var r = NH_X;
    if (e[3] < 0) r = Math.max(r, STEM_X);
    if (e[2] === 3 || e[2] === 6 || e[2] === 12) r = Math.max(r, DOT_R);
    if (e[2] === 7) r = Math.max(r, DOT2_R);
    if (e[2] >= 1 && e[2] <= 2 && !beamed) r = Math.max(r, FLAG_R);  // 홑 8·16분 깃발
    if (Math.abs(e[3]) > 4) r = Math.max(r, LEDGE_X);
    return r;
  }

  function sortEvs(bar) {
    return bar.slice().sort(function (a, b) { return (a[1] - b[1]) || (a[0] - b[0]); });
  }

  /* 한 박 안에 16분~점8분이 둘 이상이면 빔으로 묶인다 (drawBar 와 같은 규칙) */
  function beamFlags(evs) {
    var f = new Array(evs.length), i = 0;
    while (i < evs.length) {
      var beat = Math.floor(evs[i][1] / 4), j = i;
      while (j < evs.length && evs[j][0] === 0 && evs[j][2] >= 1 && evs[j][2] <= 3 &&
             Math.floor(evs[j][1] / 4) === beat) j++;
      if (j - i >= 2) for (var q = i; q < j; q++) f[q] = true;
      i = j > i ? j : i + 1;
    }
    return f;
  }

  function gapNeed(a, b, aBeamed) {
    // 임시표가 오는 자리는 앞 음표와 넉넉히 띄운다(임시표가 앞 음표에 붙어 보이지 않게)
    var clear = (b[0] === 0 && b[4]) ? CLEAR + 0.2 : CLEAR;
    return Math.max(1.62, evRight(a, aBeamed) + evLeft(b) + clear);
  }

  /* 한 마디가 필요로 하는 가로 폭 — 마디줄 양옆 여백 + 사건 사이 틈 (px) */
  function barPlan(bar, sp, opt) {
    var evs = sortEvs(bar || []);
    var fl = beamFlags(evs);
    var first = evs[0], last = evs[evs.length - 1];
    var barL = opt.repeatStart ? 1.42 : 0.14;      // 마디줄 잉크의 오른쪽 끝
    var barR = opt.repeatEnd ? 1.88 : (opt.final ? 0.84 : 0.14);  // 마디줄 잉크의 왼쪽 끝
    var padL = Math.max(sp * 1.5, sp * (barL + CLEAR + (first ? evLeft(first) : 0.6)));
    var rightPad = Math.max(
      sp * (opt.repeatEnd ? 4.2 : (opt.final ? 3.0 : 1.8)),
      sp * (barR + CLEAR + (last ? evRight(last, fl[fl.length - 1]) : 0.6))
    );
    var gaps = 0;
    for (var i = 1; i < evs.length; i++) gaps += sp * gapNeed(evs[i - 1], evs[i], fl[i - 1]);
    return { evs: evs, beamed: fl, padL: padL, rightPad: rightPad,
             gaps: gaps, req: padL + gaps + rightPad };
  }

  function glyph(name, x, y, k, cls) {
    var d = G[name];
    if (!d) return '';
    return '<g transform="translate(' + n1(x) + ',' + n1(y) + ') scale(' + k.toFixed(4) + ',' + (-k).toFixed(4) + ')"' +
      (cls ? ' class="' + cls + '"' : '') + '><path d="' + d + '"/></g>';
  }

  /* 셋잇단 '3'·괄호가 오선 위로 뻗는 범위 — 오선 칸 단위(위는 음수).
     drawBar 의 셋잇단 자리 계산과 같은 규칙으로 잰다. 이만큼을 barInk 가 미리 비워 두지
     않으면 낮은 가로 화면(385×162)에서 단 위 '3' 이 잘린다. */
  var TRIP_TEXT_H = 1.55 * 0.96;   // '3' 글자 높이(dominant-baseline central 실측 비율)
  function tripInk(bar) {
    var top = 1e9;
    var evs = (bar || []).filter(function (e) { return e[0] === 0 && e[7]; });
    var i = 0;
    while (i < evs.length) {
      var j = i;
      while (j + 1 < evs.length &&
             Math.floor(evs[j + 1][1] / 4) === Math.floor(evs[i][1] / 4)) j++;
      var run = evs.slice(i, j + 1);
      i = j + 1;
      if (run.length < 2) continue;
      var pMin = 1e9, sum = 0, beamed = true;
      run.forEach(function (e) {
        var p = 2 - e[3] / 2;
        if (p < pMin) pMin = p;
        sum += e[3];
        if (!(e[2] >= 1 && e[2] <= 3)) beamed = false;   // 빔으로 묶이는 음가인가
      });
      /* 셋잇단 표시는 악보 위쪽에 단다(인쇄본과 같다). 그 위쪽 잉크의 맨 윗끝을 잡는다. */
      var inkTop = pMin - 0.42;                          // 음표 머리 윗면
      if (beamed) {
        // 기둥이 위로 서면 빔이 음표 위에 있다 — 기둥 3.55 + 빔 두께 0.46 (+ 기울면 그만큼)
        if (sum / run.length < 0) {
          var rise = Math.abs(run[run.length - 1][3] - run[0][3]) / 2;   // 첫 음 → 끝 음 높이차(칸)
          inkTop = Math.min(inkTop, pMin - 3.55 - 0.46 - (rise >= 0.4 ? 0.6 : 0));
        }
      } else {
        run.forEach(function (e) {
          if (e[3] < 0) inkTop = Math.min(inkTop, pMin - 3.6);        // 위로 선 기둥·깃발
          else {
            var art = e[5] || 0;
            if (art & 1) inkTop = Math.min(inkTop, pMin - 1.21);       // 스타카토·악센트는 머리 위
            if (art & 2) inkTop = Math.min(inkTop, pMin - 1.62);
          }
        });
      }
      // 괄호 줄·'3' 가운데 — 잉크에서 1.2칸, 오선 위쪽으로는 0.9칸보다 더 올리지 않는다
      var yl = Math.min(inkTop - 1.2, -0.9);
      /* (v20) 괄호가 기울면 위쪽 끝이 그만큼 더 올라간다 — 첫 음→끝 음 높이차의 절반
         (최대 1.75칸) + 괄호가 음표 밖으로 0.45칸 더 뻗는 몫 */
      var tilt = Math.abs(run[run.length - 1][3] - run[0][3]) / 2;
      if (tilt < 0.4) tilt = 0;
      tilt = Math.min(1.75, tilt);
      top = Math.min(top, yl - TRIP_TEXT_H / 2 - tilt / 2 - 0.2);
    }
    return { top: top, bot: -1e9 };
  }

  /* 한 마디가 오선 위·아래로 뻗는 잉크 범위 — 오선 칸 단위, staffTop 기준(위는 음수).
     기둥·깃발·악센트·셈여림까지 실제로 어디까지 그려지는지를 음높이에서 바로 계산한다.
     예전에는 "위 3.75칸 · 아래 2.5칸"으로 늘 같게 잡았는데, 낮은 음(-7단)의 악센트나
     셈여림 글자가 그 여백을 넘어 낮은 가로 화면에서 단 아래가 잘렸다. */
  function barInk(bar, opt) {
    var top = -1.85, bot = 4.55;              // 마디 번호 글자(위) ·오선 아래 여유
    var evs = bar || [];
    for (var i = 0; i < evs.length; i++) {
      var e = evs[i];
      if (e[0] !== 0) continue;
      var step = e[3], d = e[2], art = e[5] || 0;
      var p = 2 - step / 2;                   // 오선 위 기준 높이(오선 칸)
      var down = step >= 0;                   // 가운데줄 이상은 기둥이 아래로 (drawBar와 같은 규칙)
      var t = p - 0.42, b = p + 0.42;         // 음표 머리
      if (d < 16) {                           // 온음표는 기둥이 없다
        if (down) b = Math.max(b, p + 3.5);
        else t = Math.min(t, p - 3.5 - (d <= 2 ? 1.9 : 0));   // 깃발까지
      }
      if (art & 1) { if (down) t = Math.min(t, p - 1.25); else b = Math.max(b, p + 1.25); }
      if (art & 2) { if (down) t = Math.min(t, p - 1.65); else b = Math.max(b, p + 1.65); }
      if (t < top) top = t;
      if (b > bot) bot = b;
    }
    var ti = tripInk(bar);
    if (ti.top < top) top = ti.top;                              // 셋잇단 '3'·괄호
    if (ti.bot > bot) bot = ti.bot;
    if (opt.mark) top = Math.min(top, -3.2);                     // 리허설 마크
    if (opt.ending) top = Math.min(top, -3.1);                   // 1·2번 괄호
    if (opt.dyn) bot = Math.max(bot, 4 + 2.6);                   // 셈여림 글자(ff·mf)
    return { top: top - 0.15, bot: bot + 0.15 };
  }

  /* ─────────── 배치 계산 ─────────── */
  function layout(cfg) {
    var W = cfg.width, H = cfg.height;
    var bars = cfg.bars;
    var firstBarNo = cfg.firstBar || 1;
    var NB = bars.length;
    var bps = cfg.bps || (W < 420 ? 1 : (W < 620 ? 2 : 3));
    var slots = cfg.slots || Math.max(2, Math.min(6, Math.floor(H / 100)));
    if (!cfg.slots && slots === 2 && H >= 260) slots = 3;   // 낮은 가로 화면에서도 세 단은 보이게
    var sysH = H / slots;
    var systems = Math.ceil(NB / bps);

    /* 이 악보 전체에서 가장 위·아래로 뻗는 잉크 — 단 하나가 차지하는 세로 칸(오선 칸 단위).
       모든 단을 같은 기준으로 놓아야 넘길 때 오선이 튀지 않는다. */
    var inkTop = -1.85, inkBot = 4.55;
    for (var si = 0; si < systems; si++) {
      var sFirst = si * bps, sLast = Math.min(NB - 1, sFirst + bps - 1);
      for (var bi2 = sFirst; bi2 <= sLast; bi2++) {
        var bno = firstBarNo + bi2;
        var ink1 = barInk(bars[bi2], {
          mark: (cfg.marks || []).some(function (m) { return m.bar === bno; }),
          dyn: !!(cfg.dyn && cfg.dyn[String(bno)]),
          ending: (cfg.endings || []).some(function (en) { return bno >= en.from && bno <= en.to; })
        });
        if (ink1.top < inkTop) inkTop = ink1.top;
        if (ink1.bot > inkBot) inkBot = ink1.bot;
      }
    }
    var inkSpan = inkBot - inkTop;
    // 두 단이 위아래로 꽉 차되 단 사이에 최소 틈을 남긴다 — 이보다 큰 오선 칸은 쓸 수 없다
    var fitSp = (sysH - Math.max(2, sysH * 0.045)) / Math.max(1e-6, inkSpan);

    var marginL = 2, marginR = 2;
    var clefW = 2.75, timeW = 1.5;
    var fifths = cfg.fifths || 0;
    var keyW = Math.abs(fifths) * 0.6;
    var leftSp = 0.55 + clefW + keyW + 0.45 + timeW + 0.8;   // 첫 단 기준(오선 칸)
    /* 오선 칸 = 가로가 요구하는 크기와, 두 단이 세로로 꼭 들어가는 크기(fitSp) 중 작은 쪽.
       보통은 5.0칸 아래로 내리지 않지만, 화면이 아주 낮으면(삼성 인터넷 가로 ≈ 162px)
       잘리는 것보다 작게라도 두 단을 다 보여 주는 쪽을 택한다. */
    var sp = Math.min((W - marginR - marginL) / (bps * 13.4 + leftSp), fitSp);
    sp = Math.max(Math.min(5.0, fitSp), Math.min(11.5, sp));
    // 음표가 많은 마디는 음표 머리가 겹치지 않을 만큼 오선 칸을 줄인다
    var maxEv = 0;
    for (var q = 0; q < bars.length; q++) {
      var bar0 = bars[q] || [], cnt = 0;
      for (var z = 0; z < bar0.length; z++) cnt += 1 + (bar0[z][0] === 0 && bar0[z][4] ? 0.7 : 0);
      maxEv = Math.max(maxEv, cnt);
    }
    if (maxEv > 0) {
      var needSp = 0.0;
      // 마디 하나가 쓸 수 있는 폭 (첫 마디 왼쪽 여백을 뺀 값)
      var barAvail = Math.max(80, (W - marginR - marginL - leftSp * sp) / bps - 2.2 * sp);
      var perEvent = barAvail / maxEv;
      needSp = perEvent / 1.62;                 // 음표 머리 폭(1.14칸) + 숨 쉴 틈(0.48칸)
      if (needSp < sp) {
        sp = Math.max(4.1, needSp);
      }
    }
    var musicL = marginL + leftSp * sp;
    var barW = (W - marginR - musicL) / bps;
    if (barW < 44) { sp = Math.max(4.2, sp * 0.86); musicL = marginL + leftSp * sp; barW = (W - marginR - musicL) / bps; }

    var geo = {
      W: W, H: H, bps: bps, slots: slots, sysH: sysH, systems: systems, sp: sp,
      musicL: musicL, barW: barW, clef: cfg.clef, fifths: fifths,
      bars: [], marks: cfg.marks || [], dyn: cfg.dyn || {},
      repeatStarts: cfg.repeatStarts || [], repeatEnds: cfg.repeatEnds || [],
      endings: cfg.endings || []
    };

    // ── 마디마다 필요한 잉크 폭을 확보할 때까지 오선 칸을 줄인다
    //    (음표·임시표·점·깃발이 마디줄에 닿는 것을 원천적으로 막는다)
    for (var it = 0; it < 10; it++) {
      musicL = marginL + leftSp * sp;
      barW = (W - marginR - musicL) / bps;
      var worst = 0;
      for (var q2 = 0; q2 < bars.length; q2++) {
        var bn = firstBarNo + q2;
        var pl0 = barPlan(bars[q2], sp, {
          repeatStart: (cfg.repeatStarts || []).indexOf(bn) >= 0,
          repeatEnd: (cfg.repeatEnds || []).indexOf(bn) >= 0,
          final: bn === firstBarNo + NB - 1
        });
        if (pl0.req > barW) worst = Math.max(worst, pl0.req / barW);
      }
      if (worst <= 1) break;
      sp = sp / worst * 0.995;
      if (sp <= 3.9) { sp = 3.9; break; }
    }
    /* 세로가 모자라면 여기서 한 번 더 조인다 — 가로 사정으로 sp를 키웠더라도
       두 단이 화면 밖으로 나가지는 않게. (sp가 작아질수록 마디 폭은 넓어져 겹침은 더 쉬워진다) */
    if (sp > fitSp) sp = Math.max(3.4, fitSp);
    musicL = marginL + leftSp * sp;
    barW = (W - marginR - musicL) / bps;
    geo.sp = sp; geo.musicL = musicL; geo.barW = barW;
    geo.inkTop = inkTop; geo.inkBot = inkBot; geo.fitSp = fitSp;

    var out = [];
    out.push('<svg class="score-svg" xmlns="http://www.w3.org/2000/svg" width="' + n1(W) + '" height="' + n1(sysH * systems) +
      '" viewBox="0 0 ' + n1(W) + ' ' + n1(sysH * systems) + '"' +
      ' shape-rendering="geometricPrecision" text-rendering="geometricPrecision"' +
      ' font-family="system-ui,-apple-system,Segoe UI,Roboto,Noto Sans KR,sans-serif"' +
      ' style="color-scheme:light">');

    /* 단마다 잉크 상자(위 inkTop ~ 아래 inkBot)를 제 칸 안에 세로로 가운데 놓는다.
       그래야 낮은 음·악센트·셈여림까지 칸 안에 들어오고, 다음 단과 겹치지 않는다. */
    var staffOff = (-inkTop) * sp + Math.max(0, (sysH - inkSpan * sp) / 2);

    for (var s = 0; s < systems; s++) {
      var sysTop = s * sysH;
      var staffTop = sysTop + staffOff;
      var midY = staffTop + 2 * sp;
      var staffBot = staffTop + 4 * sp;
      var firstBar = s * bps + firstBarNo;
      var lastBar = Math.min(firstBarNo + NB - 1, firstBar + bps - 1);
      var isFirst = (s === 0);
      var lw = Math.max(0.7, sp * 0.085);

      /* 단(시스템) 하나를 <g class="sys">로 묶는다 — 화면에 몇 단이 들어오는지
         재어 보거나 단 단위로 다룰 수 있게 한다(그리기는 좌표 그대로). */
      out.push('<g class="sys" data-sys="' + s + '" data-bars="' + firstBar + '-' + lastBar + '">');

      // ── 5선
      out.push('<g class="sl" stroke="currentColor" stroke-width="' + lw.toFixed(2) + '">');
      for (var k = 0; k < 5; k++) {
        out.push('<line x1="' + n1(marginL + 0.5) + '" y1="' + n1(staffTop + k * sp) +
          '" x2="' + n1(W - marginR) + '" y2="' + n1(staffTop + k * sp) + '"/>');
      }
      out.push('</g>');

      // ── 음자리표
      var x = marginL + 0.45 * sp;
      if (geo.clef === 'F') out.push(glyph('fClef', x, midY - sp, sp / 250, 'clef'));
      else out.push(glyph('gClef', x, midY + sp, sp / 250, 'clef'));
      x += clefW * sp;

      // ── 조표 (♭2: 내림나장조)
      if (fifths < 0) {
        var flatSteps = (geo.clef === 'F')
          ? [-2, 1, -3, 0, -4, -1, -5]      /* 낮은음자리: B2, E3, A2, D3, G2, C3, F2 */
          : [0, 3, -1, 2, -2, 1, -3];       /* 높은음자리: B4, E5, A4, D5, G4, C5, F4 */
        var nf = Math.min(7, -fifths);
        for (var f = 0; f < nf; f++) {
          out.push(glyph('flat', x + f * sp * 0.62, midY - flatSteps[f] * sp / 2, sp / 250, 'keyacc'));
        }
        x += (nf - 1) * sp * 0.62 + sp * 0.95;
      }

      // ── 박자표 (첫 단)
      if (isFirst) {
        x += sp * 1.05;
        var fs = (sp * 2.25).toFixed(2);
        out.push('<g class="ts" fill="currentColor" font-family="Georgia,Times,serif" font-weight="700" font-size="' + fs + '">' +
          '<text x="' + n1(x) + '" y="' + n1(midY - sp * 0.12) + '" text-anchor="middle">4</text>' +
          '<text x="' + n1(x) + '" y="' + n1(midY + sp * 1.95) + '" text-anchor="middle">4</text></g>');
      }

      // ── 마디 번호
      out.push('<text class="bar-no" font-size="' + n1(sp * 1.35) + '" x="' + n1(marginL + 0.4) + '" y="' + n1(staffTop - sp * 0.8) + '">' + firstBar + '</text>');

      for (var b = firstBar; b <= lastBar; b++) {
        var bi = b - firstBarNo;
        var bx0 = musicL + (b - firstBar) * barW;
        var bx1 = bx0 + barW;
        // 마디줄 양옆 여백은 실제 잉크 폭으로 계산한다 — 첫 사건의 임시표·덧줄,
        // 마지막 사건의 점·깃발까지 마디줄에 닿지 않게 (barPlan 참고)
        var isRepeatEnd = geo.repeatEnds.indexOf(b) >= 0;
        var isFinalBar = (b === firstBarNo + NB - 1);
        var plan = barPlan(bars[bi], sp, {
          repeatStart: geo.repeatStarts.indexOf(b) >= 0,
          repeatEnd: isRepeatEnd,
          final: isFinalBar
        });
        var padL = plan.padL, rightPad = plan.rightPad;
        var usable = Math.max(10, barW - padL - rightPad);

        var info = { bar: b, sys: s, x0: bx0, x1: bx1, padL: padL, usable: usable,
                     midY: midY, staffTop: staffTop, staffBot: staffBot, map: null,
                     repeatStart: (geo.repeatStarts.indexOf(b) >= 0) };

        out.push('<rect class="barhl" x="' + n1(bx0) + '" y="' + n1(staffTop - sp * 0.5) + '" width="' + n1(barW) +
          '" height="' + n1(4 * sp + sp) + '" rx="' + n1(sp * 0.35) + '"/>');

        var res = drawBar(bars[bi], info, sp, geo);
        info.map = res.map;
        out.push(res.svg);

        out.push(barline(bx1, staffTop, staffBot, sp, {
          repeatEnd: geo.repeatEnds.indexOf(b) >= 0,
          final: (b === firstBarNo + NB - 1)
        }));
        if (geo.repeatStarts.indexOf(b) >= 0) out.push(repeatStart(bx0, staffTop, staffBot, sp));

        geo.bars.push(info);
      }

      // ── 1·2번 괄호
      geo.endings.forEach(function (en) {
        if (en.from < firstBar || en.from > lastBar) return;
        var ex0 = musicL + (en.from - firstBar) * barW + Math.max(1, sp * 0.2);
        var ex1 = musicL + (Math.min(en.to, lastBar) - firstBar + 1) * barW - Math.max(1, sp * 0.15);
        var ey = staffTop - sp * 1.65;
        out.push('<g class="ending"><path d="M' + n1(ex0) + ' ' + n1(ey + sp * 0.62) + ' L' + n1(ex0) + ' ' + n1(ey) +
          ' L' + n1(ex1) + ' ' + n1(ey) + '" fill="none" stroke="currentColor" stroke-width="' + Math.max(0.7, sp * 0.075).toFixed(2) + '"/>' +
          '<text x="' + n1(ex0 + sp * 0.35) + '" y="' + n1(ey - sp * 0.18) + '" font-size="' + n1(sp * 1.25) + '">' + en.n + '.</text></g>');
      });

      // ── 리허설 마크
      geo.marks.forEach(function (m) {
        if (m.bar < firstBar || m.bar > lastBar) return;
        var mx = musicL + (m.bar - firstBar) * barW + sp * 0.4;
        var my = staffTop - sp * 3.2;
        var wBox = Math.max(sp * 2.4, m.label.length * sp * 0.8 + sp * 1.0);
        out.push('<g class="mark"><rect x="' + n1(mx) + '" y="' + n1(my) + '" width="' + n1(wBox) + '" height="' + n1(sp * 1.7) +
          '" rx="' + n1(sp * 0.3) + '"/>' +
          '<text x="' + n1(mx + wBox / 2) + '" y="' + n1(my + sp * 1.3) + '" text-anchor="middle" font-size="' + n1(sp * 1.15) + '">' +
          esc(m.label) + '</text></g>');
      });
      geo.marks.forEach(function (m) {
        var dyn = geo.dyn && geo.dyn[String(m.bar)];
        if (!dyn || m.bar < firstBar || m.bar > lastBar) return;
        var dx = musicL + (m.bar - firstBar) * barW + sp * 0.55;
        out.push('<text class="dyn" x="' + n1(dx) + '" y="' + n1(staffBot + sp * 2.15) + '" font-size="' + n1(sp * 1.65) + '">' + esc(dyn) + '</text>');
      });
      out.push('</g>');   // .sys
    }

    out.push('<line class="ph" x1="0" y1="0" x2="0" y2="0" stroke="#c0322c" stroke-width="' +
      Math.max(1.6, sp * 0.18).toFixed(2) + '" stroke-linecap="round"/>');
    out.push('</svg>');

    geo.svg = out.join('');
    geo.height = sysH * systems;
    return geo;
  }

  function barline(x, top, bot, sp, opt) {
    var w = Math.max(1.25, sp * 0.155);
    if (opt.repeatEnd) {
      return '<g class="bl"><line x1="' + n1(x - sp * 1.1) + '" y1="' + n1(top) + '" x2="' + n1(x - sp * 1.1) + '" y2="' + n1(bot) +
        '" stroke="currentColor" stroke-width="' + w.toFixed(2) + '"/>' +
        '<rect x="' + n1(x - sp * 0.6) + '" y="' + n1(top) + '" width="' + n1(sp * 0.42) + '" height="' + n1(bot - top) + '" fill="currentColor"/>' +
        '<circle cx="' + n1(x - sp * 1.7) + '" cy="' + n1(top + sp * 1.5) + '" r="' + n1(sp * 0.15) + '" fill="currentColor"/>' +
        '<circle cx="' + n1(x - sp * 1.7) + '" cy="' + n1(top + sp * 2.5) + '" r="' + n1(sp * 0.15) + '" fill="currentColor"/></g>';
    }
    if (opt.final) {
      return '<g class="bl"><line x1="' + n1(x - sp * 0.68) + '" y1="' + n1(top) + '" x2="' + n1(x - sp * 0.68) + '" y2="' + n1(bot) +
        '" stroke="currentColor" stroke-width="' + w.toFixed(2) + '"/>' +
        '<rect x="' + n1(x - sp * 0.26) + '" y="' + n1(top) + '" width="' + n1(sp * 0.44) + '" height="' + n1(bot - top) + '" fill="currentColor"/></g>';
    }
    // 보통 마디줄도 .bl 로 묶어 둔다 — 겹침 검사가 모든 마디줄을 본다
    return '<g class="bl"><line x1="' + n1(x) + '" y1="' + n1(top) + '" x2="' + n1(x) + '" y2="' + n1(bot) +
      '" stroke="currentColor" stroke-width="' + w.toFixed(2) + '"/></g>';
  }

  function repeatStart(x, top, bot, sp) {
    return '<g class="bl"><rect x="' + n1(x + sp * 0.12) + '" y="' + n1(top) + '" width="' + n1(sp * 0.42) + '" height="' + n1(bot - top) +
      '" fill="currentColor"/>' +
      '<line x1="' + n1(x + sp * 0.72) + '" y1="' + n1(top) + '" x2="' + n1(x + sp * 0.72) + '" y2="' + n1(bot) +
      '" stroke="currentColor" stroke-width="' + Math.max(0.8, sp * 0.1).toFixed(2) + '"/>' +
      '<circle cx="' + n1(x + sp * 1.22) + '" cy="' + n1(top + sp * 1.5) + '" r="' + n1(sp * 0.15) + '" fill="currentColor"/>' +
      '<circle cx="' + n1(x + sp * 1.22) + '" cy="' + n1(top + sp * 2.5) + '" r="' + n1(sp * 0.15) + '" fill="currentColor"/></g>';
  }

  function ledger(x, y, sp) {
    return '<line x1="' + n1(x - sp * 0.85) + '" y1="' + n1(y) + '" x2="' + n1(x + sp * 0.85) + '" y2="' + n1(y) +
      '" stroke="currentColor" stroke-width="' + Math.max(0.8, sp * 0.095).toFixed(2) + '"/>';
  }

  /* ─────────── 셋잇단 '3' ───────────
     인쇄본(원보)과 같은 자리 — 셋잇단 묶음의 **위쪽**에 괄호를 두고 가운데를 끊어 '3'을 넣는다.
     · 빔이 아래에 있으면(기둥 아래) 음표 머리 위, 빔이 위에 있으면 빔 위 — 어느 쪽이든
       실제 잉크(머리·기둥·빔·스타카토·악센트)의 맨 윗끝에서 떨어뜨려 그린다.
     · 괄호는 '3' 자리에서 끊긴 두 토막(ㄱ·ㄴ)이라 선이 '3'을 가로지르지 않는다.
     · (v20) 괄호는 빔과 **나란히 기울어진다** — 빔이 없으면 첫 음→끝 음 높이차를 따라간다.
       기울어도 가운데 음표를 스치지 않도록 음표마다 잉크 윗끝을 따로 재어
       가장 조이는 자리에 줄을 맞추고(잉크에서 1.15칸), 아래로 기운 끝은 오선 맨 윗줄에서
       0.35칸 떨어뜨린다(오선 줄을 스치지 않게). */
  function tripletMarks(merged, sp, staffTop) {
    var html = [];
    var F = sp * 1.55;            // '3' 글자 크기
    var TH = F * 0.48;            // 글자 반높이 (dominant-baseline central 실측)
    var TW = F * 0.30;            // 글자 반폭
    var LW = Math.max(0.8, sp * 0.09);
    var SDX = sp * 0.506;         // 기둥 x (NH_RX·0.92)
    var CLR = sp * 1.15;          // 괄호 줄과 잉크 윗끝 사이 목표 틈

    function tripText(x, cy) {
      return '<text class="tnum" x="' + n1(x) + '" y="' + n1(cy) + '" text-anchor="middle"' +
        ' dominant-baseline="central" font-size="' + n1(F) + '" font-weight="700" font-style="italic"' +
        ' font-family="Georgia,Times,New Roman,serif">3</text>';
    }
    function beamYAt(B, px) { return B.c + B.slope * (px - B.xA); }

    var i = 0;
    while (i < merged.length) {
      if (!merged[i].trip) { i++; continue; }
      var j = i;
      while (j + 1 < merged.length && merged[j + 1].trip &&
             Math.floor(merged[j + 1].t / 4) === Math.floor(merged[i].t / 4)) j++;
      var run = merged.slice(i, j + 1);
      i = j + 1;
      if (run.length < 2) continue;

      var xs = run.map(function (m) { return m.x; });
      var xL = Math.min.apply(null, xs), xR = Math.max.apply(null, xs);
      var xm = (xL + xR) / 2;

      /* 세 음이 정말 같은 빔 하나에 묶였는가 */
      var g = run[0].group, oneBeam = !!(g && g.beam);
      for (var q = 1; q < run.length; q++) if (run[q].group !== g) oneBeam = false;

      /* 음표마다 이 묶음의 위쪽 잉크 맨 윗끝 — 기울어진 줄이 가운데 음표를 스치지 않게 */
      var samples = [];
      run.forEach(function (m) {
        var down = m.group ? (m.group.dir < 0) : m.stemDown;
        var t = m.y - sp * 0.42;                                  // 음표 머리 윗면
        if (m.d < 16 && !down) t = Math.min(t, m.y - sp * 3.6);    // 위로 선 기둥·깃발
        if (down) {                                               // 스타카토·악센트는 기둥 반대(위)
          if (m.art & 1) t = Math.min(t, m.y - sp * 1.21);
          if (m.art & 2) t = Math.min(t, m.y - sp * 1.62);
        }
        samples.push({ x: m.x, y: t });
      });

      /* 기울기 — 빔이 있으면 빔과 나란히, 없으면 첫 음→끝 음 높이차(최대 1.75칸·0.34) */
      var s = 0;
      if (oneBeam) {
        s = g.beam.slope;
        if (g.beam.dir > 0) {                                     // 빔이 음표 위에 있으면 빔 윗변도 잰다
          var B = g.beam, bw = sp * 0.06;
          for (var bi = 0; bi <= 4; bi++) {
            var bx = B.xA - bw + (B.xB - B.xA + 2 * bw) * bi / 4;
            samples.push({ x: bx, y: beamYAt(B, bx) - B.th });
          }
        }
      } else {
        var rise0 = run[run.length - 1].y - run[0].y;
        var span0 = Math.max(1, xR - xL);
        if (Math.abs(rise0) >= sp * 0.4) {                        // 빔과 같은 규칙 — 거의 같은 높이면 수평
          s = rise0 / span0;
          var cap = Math.min(sp * 1.75, span0 * 0.34) / span0;
          if (s > cap) s = cap;
          if (s < -cap) s = -cap;
        }
      }

      /* 괄호 줄: y(x) = a + s·(x - xL). 잉크마다 "a ≤ 윗끝 - 틈 - 기울기몫" 이므로
         그중 가장 조이는 값으로 줄을 잡는다.
         아래로 기운 쪽 끝(괄호 tick 까지)은 오선 맨 윗줄에서 0.35칸 띄어 둔다 —
         기울어도 오선 줄을 스치지 않게. */
      var tick = sp * 0.5;
      var x0 = xL - sp * 0.45, x1 = xR + sp * 0.45;
      var a = 1e9;
      samples.forEach(function (q2) {
        a = Math.min(a, q2.y - CLR - s * (q2.x - xL));
      });
      var xLow = s > 0 ? x1 : x0;                                 // 줄이 가장 낮은 쪽(끝)
      a = Math.min(a, (staffTop - sp * 0.35 - tick) - s * (xLow - xL));
      function yAt(px) { return a + s * (px - xL); }

      var gapT = TW + sp * 0.42 + Math.abs(s) * TH;               // 기울면 '3' 좌우를 그만큼 더 벌린다
      /* 두 토막은 '3' 양옆까지 뻗되, 묶음이 좁으면 0.2칸은 남긴다 (v19: min/max가 뒤집혀 왼쪽이 토막났음) */
      var xLp = Math.max(xm - gapT, x0 + sp * 0.2), xRp = Math.min(xm + gapT, x1 - sp * 0.2);
      var y0 = yAt(x0), y1 = yAt(x1), yLp = yAt(xLp), yRp = yAt(xRp), yc = yAt(xm);
      html.push('<g class="trip" data-slope="' + s.toFixed(4) + '"' +
        ' data-x0="' + n1(x0) + '" data-y0="' + n1(y0) + '"' +
        ' data-x1="' + n1(x1) + '" data-y1="' + n1(y1) + '">' +
        '<path d="M' + n1(x0) + ' ' + n1(y0 + tick) + ' L' + n1(x0) + ' ' + n1(y0) +
        ' L' + n1(xLp) + ' ' + n1(yLp) +
        '" fill="none" stroke="currentColor" stroke-width="' + LW.toFixed(2) + '" stroke-linecap="round"/>' +
        '<path d="M' + n1(xRp) + ' ' + n1(yRp) + ' L' + n1(x1) + ' ' + n1(y1) +
        ' L' + n1(x1) + ' ' + n1(y1 + tick) +
        '" fill="none" stroke="currentColor" stroke-width="' + LW.toFixed(2) + '" stroke-linecap="round"/>' +
        tripText(xm, yc) + '</g>');
    }
    return html.join('');
  }

  /* 한 마디: 쉼표·음표·빔·붙임줄 + 재생선용 위치표(map) */
  function drawBar(bar, info, sp, geo) {
    var out = [];
    var midY = info.midY, top = info.staffTop, bot = info.staffBot;
    var k = sp / 250;
    var NH_RX = sp * 0.55, NH_RY = sp * 0.42;
    // 기둥이 붙는 자리는 음표 머리 옆면(0.92·rx). 머리가 20° 기울어 있어
    // 그 자리의 머리 윗면·아랫면은 중심에서 0.49·ry 만큼 벗어나 있다.
    var STEM_DX = NH_RX * 0.92;
    var STEM_EDGE = NH_RY * 0.49;
    var stemW = Math.max(1.0, sp * 0.12);

    function yOf(step) { return midY - step * sp / 2; }

    // ── 위치 배치: 음가가 클수록 넓게
    var evs = sortEvs(bar);
    var beamFlag = beamFlags(evs);
    var weights = evs.map(function (e, i) {
      var w = 1 + 2.0 * Math.pow(e[2] / 4, 0.62) + (e[0] === 0 && e[4] ? 1.7 : 0);   // 임시표 자리
      // 바로 뒤 음에 임시표가 오면 그 음 앞을 벌려 임시표가 앞 음표와 겹치지 않게 한다
      var nxt = evs[i + 1];
      if (nxt && nxt[0] === 0 && nxt[4]) w += 1.5;
      return w;
    });
    var tot = 0;
    weights.forEach(function (w) { tot += w; });
    var x0 = info.x0 + info.padL;
    var cum = 0;
    var map = { t: [], x: [] };
    evs.forEach(function (e, i) {
      // 음가만큼 자리를 나눠 갖되, 그 자리 가운데에 놓아 마디 안이 고르게 찬다
      var px = x0 + info.usable * ((cum + weights[i] * 0.38) / Math.max(1e-6, tot - weights[i] * 0.24));
      e._x = px;
      map.t.push(e[1] / 4);          // 박 단위
      map.x.push(px);
      cum += weights[i];
    });
    // 음표 머리·임시표·쉼표가 서로 닿지 않도록 최소 간격을 보장한다
    (function spread() {
      if (evs.length < 2) return;
      function need(i) {
        // 실제 잉크 폭으로 잰다 — 임시표는 자기 음표 왼쪽에 통째로 들어가고,
        // 앞 사건의 점·깃발·덧줄과도 닿지 않는다
        return sp * gapNeed(evs[i - 1], evs[i], beamFlag[i - 1]);
      }
      var avail = info.usable;
      var want = 0;
      for (var i = 1; i < evs.length; i++) want += need(i);
      var k = want > avail ? avail / want : 1;   // 자리가 모자라면 비례해 줄인다
      for (var j = 1; j < evs.length; j++) {
        var lo = evs[j - 1]._x + need(j) * k;
        if (evs[j]._x < lo) evs[j]._x = lo;
      }
      var xEnd = x0 + avail;
      if (evs[evs.length - 1]._x > xEnd) {
        evs[evs.length - 1]._x = xEnd;
        for (var m = evs.length - 2; m >= 0; m--) {
          var hi = evs[m + 1]._x - need(m + 1) * k;
          if (evs[m]._x > hi) evs[m]._x = hi;
        }
      }
      for (var n2 = 0; n2 < evs.length; n2++) { map.x[n2] = evs[n2]._x; }
    })();
    // 마디 끝을 이어 재생선이 끊기지 않게 (도돌이표가 있어도 마디줄까지 간다)
    map.t.push(4);
    map.x.push(info.x1 - Math.max(1, sp * 0.25));

    function xOfT(t16) {                // 박(16분 단위) → x
      var bt = t16 / 4;
      for (var i = 1; i < map.t.length; i++) {
        if (bt <= map.t[i] + 1e-6) {
          var t0 = map.t[i - 1], t1 = map.t[i], xa = map.x[i - 1], xb = map.x[i];
          return xa + (xb - xa) * ((bt - t0) / Math.max(1e-6, t1 - t0));
        }
      }
      return map.x[map.x.length - 1];
    }

    // ── 쉼표 — 배치된 제 x 자리에 그린다(시간 중간값으로 밀면 음표와 겹친다)
    evs.forEach(function (e) {
      if (e[0] !== 1) return;
      var d = e[2];
      var cx = e._x;
      if (d >= 16) out.push(glyph('restWhole', cx - sp * 0.56, midY - sp, k, 'rest'));
      else if (d >= 8) out.push(glyph('restHalf', cx - sp * 0.56, midY, k, 'rest'));
      else if (d >= 4) out.push(glyph('restQuarter', cx - sp * 0.54, midY, k, 'rest'));
      else if (d >= 2) out.push(glyph('rest8th', cx - sp * 0.5, midY, k, 'rest'));
      else out.push(glyph('rest16th', cx - sp * 0.6, midY, k, 'rest'));
    });

    // ── 음표 (붙임줄 조각 합치기)
    var notes = [];
    evs.forEach(function (e) {
      if (e[0] !== 0) return;
      notes.push({ t: e[1], d: e[2], step: e[3], acc: e[4], art: e[5], tie: e[6], trip: e[7], x: e._x });
    });
    var merged = [];
    notes.forEach(function (n) {
      var prev = merged[merged.length - 1];
      if (n.tie && prev && prev.step === n.step && prev.t + prev.d === n.t) {
        prev.d += n.d; prev.parts.push(n);
      } else {
        merged.push({ t: n.t, d: n.d, step: n.step, acc: n.acc, art: n.art, trip: n.trip, x: n.x, parts: [n] });
      }
    });
    merged.forEach(function (n) { n.y = yOf(n.step); n.stemDown = n.step >= 0; });   // 가운데줄 이상은 기둥 아래로

    // ── 빔 묶음 (한 박 안의 16분~점8분)
    var groups = [], cur = null;
    merged.forEach(function (n) {
      var beamable = n.d >= 1 && n.d <= 3;
      if (!beamable) { cur = null; return; }
      var beat = Math.floor(n.t / 4);
      if (cur && cur.beat === beat) cur.items.push(n);
      else { cur = { beat: beat, items: [n] }; groups.push(cur); }
    });
    groups.forEach(function (g) {
      if (g.items.length > 1) {
        var up = 0;
        g.items.forEach(function (n) { up += n.step; });
        g.dir = up / g.items.length >= 0 ? -1 : 1;   // -1: 기둥 아래로
        g.items.forEach(function (n) { n.group = g; });
      }
    });

    var beamTh = Math.max(2.2, sp * 0.46);
    var beamGap = Math.max(1.1, sp * 0.24);

    // ── 음표 머리·덧줄·임시표·점·기둥
    merged.forEach(function (n) {
      var open = n.d >= 8;
      var whole = n.d >= 16;
      // 음표 머리
      out.push('<ellipse class="nh" cx="' + n1(n.x) + '" cy="' + n1(n.y) + '" rx="' + n1(NH_RX) + '" ry="' + n1(NH_RY) +
        '" transform="rotate(-20 ' + n1(n.x) + ' ' + n1(n.y) + ')"' +
        (open ? ' fill="none" stroke="currentColor" stroke-width="' + Math.max(1.1, sp * 0.15).toFixed(2) + '"' : ' fill="currentColor"') + '/>');
      // 덧줄
      var led = '';
      if (n.step > 4) for (var s2 = 6; s2 <= n.step; s2 += 2) led += ledger(n.x, yOf(s2), sp);
      else if (n.step < -4) for (var s3 = -6; s3 >= n.step; s3 -= 2) led += ledger(n.x, yOf(s3), sp);
      if (led) out.push('<g class="ledger">' + led + '</g>');
      // 임시표
      if (n.acc) {
        var an = n.acc === 1 ? 'sharp' : (n.acc === 2 ? 'flat' : 'natural');
        var gw = an === 'sharp' ? sp * 0.92 : (an === 'flat' ? sp * 0.82 : sp * 0.62);
        out.push(glyph(an, n.x - sp * ACC_NECK - gw, n.y, k * 0.90, 'acc'));
      }
      // 점 (겹점 포함)
      if (n.d === 3 || n.d === 6 || n.d === 12) {
        var dotY = (n.step % 2 === 0) ? n.y - sp / 2 : n.y;
        out.push(glyph('augDot', n.x + NH_RX + sp * 0.22, dotY, k, 'dot'));
      } else if (n.d === 7) {          // 겹점 4분
        var dy = (n.step % 2 === 0) ? n.y - sp / 2 : n.y;
        out.push(glyph('augDot', n.x + NH_RX + sp * 0.22, dy, k, 'dot'));
        out.push(glyph('augDot', n.x + NH_RX + sp * 0.72, dy, k, 'dot'));
      }
      // 기둥 — 아래로 가면 음표 머리 왼쪽, 위로 가면 오른쪽에 붙는다.
      if (!whole && !n.group) {
        var down = n.stemDown;
        var sx = down ? n.x - STEM_DX : n.x + STEM_DX;
        var from = down ? n.y + STEM_EDGE : n.y - STEM_EDGE;
        var tipY = down ? n.y + sp * 3.5 : n.y - sp * 3.5;
        out.push('<line class="stem" x1="' + n1(sx) + '" y1="' + n1(from) + '" x2="' + n1(sx) + '" y2="' + n1(tipY) +
          '" stroke="currentColor" stroke-width="' + stemW.toFixed(2) + '"/>');
        if (n.d <= 2) {
          var fl = down ? 'flag8thDown' : 'flag8thUp';
          if (n.d === 1) fl = down ? 'flag16thDown' : 'flag16thUp';
          out.push(glyph(fl, sx, tipY, k, 'flag'));
        }
      }
      // 스타카토 점 (기둥 반대쪽) · 악센트(>)도 같은 쪽에
      if (n.art) {
        var stemDownHere = n.group ? (n.group.dir < 0) : n.stemDown;
        var sgn = stemDownHere ? -1 : 1;
        if (n.art & 1) {
          var ay = n.y + sgn * sp * 1.05;
          out.push('<circle class="stac" cx="' + n1(n.x) + '" cy="' + n1(ay) + '" r="' + n1(sp * 0.16) + '" fill="currentColor"/>');
        }
        if (n.art & 2) {
          var my = n.y + sgn * sp * 1.45;
          var mw = sp * 0.66, mh = sp * 0.34;
          out.push('<path class="marc" d="M' + n1(n.x - mw) + ' ' + n1(my - mh / 2) + ' L' + n1(n.x + mw) + ' ' + n1(my) +
            ' L' + n1(n.x - mw) + ' ' + n1(my + mh / 2) + '" fill="none" stroke="currentColor" stroke-width="' +
            Math.max(0.9, sp * 0.105).toFixed(2) + '" stroke-linecap="round"/>');
        }
      }
      // 붙임줄
      if (n.parts.length > 1) {
        for (var p = 1; p < n.parts.length; p++) {
          var a = n.parts[p - 1], b2 = n.parts[p];
          var xa = a.x + NH_RX * 0.8, xb = b2.x - NH_RX * 0.8;
          var ty = (n.step >= 0) ? n.y + sp * 0.6 : n.y - sp * 0.6;
          var bend = (n.step >= 0) ? sp * 0.6 : -sp * 0.6;
          out.push('<path class="tie" d="M' + n1(xa) + ' ' + n1(ty) + ' Q' + n1((xa + xb) / 2) + ' ' + n1(ty + bend * 2) +
            ' ' + n1(xb) + ' ' + n1(ty) + '" stroke="currentColor" stroke-width="' + Math.max(0.85, sp * 0.1).toFixed(2) + '" fill="none"/>');
        }
      }
    });

    // ── 빔
    groups.forEach(function (g) {
      if (g.items.length < 2) return;
      var dir = g.dir;                              // -1: 기둥 아래, +1: 기둥 위
      var items = g.items, ni = items.length;
      function sxOf(m) { return dir < 0 ? m.x - STEM_DX : m.x + STEM_DX; }
      var xA = sxOf(items[0]), xB = sxOf(items[ni - 1]);
      var span = Math.max(1, Math.abs(xB - xA));
      var sgn = (dir < 0) ? 1 : -1;                 // 빔은 음표의 아래(+) / 위(-)
      var STEM_MIN = sp * 3.55;
      // ── 기울기: 첫 음 → 마지막 음의 높이 차이를 따라간다(같은 높이면 수평).
      //    너무 가파르면 표준 악보처럼 제한한다(전체 기울기 ≤ 1.75칸).
      var rise = yOf(items[ni - 1].step) - yOf(items[0].step);
      var maxTilt = Math.min(sp * 1.75, span * 0.34);
      var slope = 0;
      if (Math.abs(rise) >= sp * 0.4) {
        slope = rise / span;
        var cap = maxTilt / span;
        if (slope > cap) slope = cap;
        if (slope < -cap) slope = -cap;
      }
      // ── 빔 높이: 어느 기둥도 3.2칸보다 짧아지지 않게 선을 잡는다
      var c = (dir < 0) ? -1e9 : 1e9;
      items.forEach(function (m) {
        var need = yOf(m.step) + sgn * STEM_MIN - slope * (sxOf(m) - xA);
        c = (dir < 0) ? Math.max(c, need) : Math.min(c, need);
      });
      function yOnBeam(px) { return c + slope * (px - xA); }
      // 셋잇단 '3' 자리를 잡을 때 같은 빔 선이 필요하다 → 묶음에 기하를 남긴다
      g.beam = { dir: dir, xA: xA, xB: xB, slope: slope, c: c, th: beamTh };
      // 모든 기둥을 빔 선에 정확히 잇는다
      items.forEach(function (m) {
        var sx = sxOf(m);
        var from = dir < 0 ? m.y + STEM_EDGE : m.y - STEM_EDGE;
        out.push('<line class="stem" x1="' + n1(sx) + '" y1="' + n1(from) + '" x2="' + n1(sx) + '" y2="' + n1(yOnBeam(sx)) +
          '" stroke="currentColor" stroke-width="' + stemW.toFixed(2) + '"/>');
      });
      // 빔은 기울어진 네모(사각형 아님)로 그린다 — 기둥 끝을 그대로 덮게
      function beamQuad(x0, x1, off, th, cls) {
        var xa = Math.min(x0, x1), xb = Math.max(x0, x1);
        var ya = yOnBeam(xa) + off, yb = yOnBeam(xb) + off;
        return '<path class="' + (cls || 'beam') + '" d="M' + n1(xa) + ' ' + n1(ya) + ' L' + n1(xb) + ' ' + n1(yb) +
          ' L' + n1(xb) + ' ' + n1(yb + th) + ' L' + n1(xa) + ' ' + n1(ya + th) + ' Z" fill="currentColor"/>';
      }
      var thOff = (dir < 0) ? 0 : -beamTh;          // 첫째 빔: 음표 쪽 변이 빔 선
      out.push(beamQuad(xA - stemW / 2, xB + stemW / 2, thOff, beamTh));
      // 16분 보조빔 — 첫째 빔과 **나란히**, 음표 쪽(안쪽)에 붙는다
      var h2 = beamTh * 0.85;
      var off2 = (dir < 0) ? -(beamGap + h2) : beamGap;
      var six = items.filter(function (m) { return m.d === 1; });
      if (six.length > 1) {
        var xs = six.map(sxOf);
        var xa2 = Math.min.apply(null, xs), xb2 = Math.max.apply(null, xs);
        if (xb2 - xa2 > 1) out.push(beamQuad(xa2 - stemW / 2, xb2 + stemW / 2, off2, h2, 'beam b2'));
      } else if (six.length === 1) {
        // 홑 16분은 이웃 음표 쪽으로 짧은 보조빔을 둔다.
        var one = six[0];
        var oi = items.indexOf(one);
        var ox = sxOf(one);
        var nbr = oi > 0 ? items[oi - 1] : items[oi + 1];
        var nx = nbr ? sxOf(nbr) : ox;
        var len = Math.min(sp * 1.1, Math.abs(nx - ox) * 0.72);
        var stub = oi > 0 ? ox - len : ox + len;
        out.push(beamQuad(ox, stub, off2, h2, 'beam b2'));
      }
    });

    // ── 셋잇단 괄호 + '3'  (v19: 기둥·빔·머리 실제 잉크의 바깥에 그린다 — tripletMarks 참고)
    out.push(tripletMarks(merged, sp, info.staffTop));

    return { svg: out.join(''), map: map };
  }

  window.BOGEY_STAFF = { layout: layout, plan: barPlan, gapNeed: gapNeed, evLeft: evLeft, evRight: evRight };
})();
