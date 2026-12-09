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

  function glyph(name, x, y, k, cls) {
    var d = G[name];
    if (!d) return '';
    return '<g transform="translate(' + n1(x) + ',' + n1(y) + ') scale(' + k.toFixed(4) + ',' + (-k).toFixed(4) + ')"' +
      (cls ? ' class="' + cls + '"' : '') + '><path d="' + d + '"/></g>';
  }

  /* ─────────── 배치 계산 ─────────── */
  function layout(cfg) {
    var W = cfg.width, H = cfg.height;
    var bars = cfg.bars;
    var firstBarNo = cfg.firstBar || 1;
    var NB = bars.length;
    var bps = cfg.bps || (W < 430 ? 2 : (W < 640 ? 3 : 4));
    var slots = cfg.slots || Math.max(2, Math.min(6, Math.floor(H / 80)));
    var sysH = H / slots;
    var systems = Math.ceil(NB / bps);

    var marginL = 2, marginR = 2;
    var clefW = 2.75, timeW = 1.5;
    var fifths = cfg.fifths || 0;
    var keyW = Math.abs(fifths) * 0.6;
    var leftSp = 0.55 + clefW + keyW + 0.45 + timeW + 0.8;   // 첫 단 기준(오선 칸)
    var sp = Math.min((W - marginR - marginL) / (bps * 13.4 + leftSp), (sysH - 6) / 9.4);
    sp = Math.max(5.0, Math.min(13.2, sp));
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

    var out = [];
    out.push('<svg class="score-svg" xmlns="http://www.w3.org/2000/svg" width="' + n1(W) + '" height="' + n1(sysH * systems) +
      '" viewBox="0 0 ' + n1(W) + ' ' + n1(sysH * systems) + '"' +
      ' shape-rendering="geometricPrecision" text-rendering="geometricPrecision"' +
      ' font-family="system-ui,-apple-system,Segoe UI,Roboto,Noto Sans KR,sans-serif"' +
      ' style="color-scheme:light">');

    for (var s = 0; s < systems; s++) {
      var sysTop = s * sysH;
      var staffTop = sysTop + Math.max(3.75 * sp, (sysH - 4 * sp) / 2);
      var midY = staffTop + 2 * sp;
      var staffBot = staffTop + 4 * sp;
      var firstBar = s * bps + firstBarNo;
      var lastBar = Math.min(firstBarNo + NB - 1, firstBar + bps - 1);
      var isFirst = (s === 0);
      var lw = Math.max(0.7, sp * 0.085);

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
        var padL = Math.max(6, sp * 1.45);
        // 마디 첫 음에 임시표가 붙으면 그 자리만큼 더 비운다(마디줄에 걸리지 않게)
        var leadAcc = (bars[bi] || []).some(function (e) { return e[0] === 0 && e[4] && e[1] === 0; });
        if (leadAcc) padL += sp * 0.95;
        // 도돌이표(굵은 줄 + 점)가 있는 마디는 그만큼 더
        if (geo.repeatStarts.indexOf(b) >= 0) padL += sp * 1.5;
        // 마디 오른쪽: 마디줄 앞에 도돌이표(:‖)나 끝마디줄이 서면 그 잉크 폭만큼
        // 오른쪽을 비워 마지막 음표 머리·기둥·깃발·점이 절대 닿지 않게 한다
        var rightPad = Math.max(2.5, sp * 0.7);
        var isRepeatEnd = geo.repeatEnds.indexOf(b) >= 0;
        var isFinalBar = (b === firstBarNo + NB - 1);
        if (isRepeatEnd) rightPad = Math.max(rightPad, sp * 4.2);   // 점(1.85칸) + 음표 잉크(1.0칸) + 틈
        else if (isFinalBar) rightPad = Math.max(rightPad, sp * 3.0); // 겹마디줄(0.68칸) + 음표 잉크 + 틈
        var usable = Math.max(10, barW - padL - rightPad);

        var info = { bar: b, sys: s, x0: bx0, x1: bx1, padL: padL, usable: usable,
                     midY: midY, staffTop: staffTop, staffBot: staffBot, map: null };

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
    return '<line x1="' + n1(x) + '" y1="' + n1(top) + '" x2="' + n1(x) + '" y2="' + n1(bot) +
      '" stroke="currentColor" stroke-width="' + w.toFixed(2) + '"/>';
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
    var evs = bar.slice().sort(function (a, b) { return (a[1] - b[1]) || (a[0] - b[0]); });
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
        var g = sp * 1.62;                       // 머리 폭(약 1.14칸) + 틈
        if (evs[i][0] === 0 && evs[i][4]) g += sp * 1.05;      // 임시표 자리
        if (evs[i - 1][0] === 0 && evs[i - 1][2] === 3) g += sp * 0.42;  // 점음표의 점
        // 쉼표는 잉크가 넓어(약 1칸) 음표 머리와 부딪히기 쉽다 → 넉넉히 띄운다
        if (evs[i][0] === 1 || evs[i - 1][0] === 1) g = Math.max(g, sp * 2.0);
        return g;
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
        out.push(glyph(an, n.x - NH_RX - sp * 0.14 - gw, n.y, k * 0.90, 'acc'));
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
      var best = g.items[0];
      g.items.forEach(function (m) { if (dir < 0 ? m.step < best.step : m.step > best.step) best = m; });
      var by = dir < 0 ? yOf(best.step) + sp * 3.5 : yOf(best.step) - sp * 3.5;
      g.items.forEach(function (m) {
        var sx = dir < 0 ? m.x - STEM_DX : m.x + STEM_DX;
        var from = dir < 0 ? m.y + STEM_EDGE : m.y - STEM_EDGE;
        out.push('<line class="stem" x1="' + n1(sx) + '" y1="' + n1(from) + '" x2="' + n1(sx) + '" y2="' + n1(by) +
          '" stroke="currentColor" stroke-width="' + stemW.toFixed(2) + '"/>');
      });
      var sx1 = (dir < 0 ? g.items[0].x - STEM_DX : g.items[0].x + STEM_DX);
      var sx2 = (dir < 0 ? g.items[g.items.length - 1].x - STEM_DX : g.items[g.items.length - 1].x + STEM_DX);
      var bx0 = Math.min(sx1, sx2) - stemW / 2;
      var bxw = Math.abs(sx2 - sx1) + stemW;        // 기둥 굵기만큼 양끝을 덮어 이음매 없이
      var beamY = dir < 0 ? by : by - beamTh;       // 첫째 빔의 윗변
      out.push('<rect class="beam" x="' + n1(bx0) + '" y="' + n1(beamY) + '" width="' + n1(Math.max(1, bxw)) +
        '" height="' + n1(beamTh) + '" fill="currentColor"/>');
      // 16분 보조빔 — 첫째 빔에서 음표 머리 반대쪽으로 나란히
      var y2 = beamY + beamTh + beamGap;
      var h2 = beamTh * 0.85;
      var six = g.items.filter(function (m) { return m.d === 1; });
      if (six.length > 1) {
        var xs = six.map(function (m) { return dir < 0 ? m.x - STEM_DX : m.x + STEM_DX; });
        var xa = Math.min.apply(null, xs), xb = Math.max.apply(null, xs);
        if (xb - xa > 1) {
          out.push('<rect class="beam" x="' + n1(xa - stemW / 2) + '" y="' + n1(y2) + '" width="' + n1(xb - xa + stemW) +
            '" height="' + n1(h2) + '" fill="currentColor"/>');
        }
      } else if (six.length === 1) {
        // 홑 16분은 이웃 음표 쪽으로 짧은 보조빔을 둔다.
        var one = six[0];
        var oi = g.items.indexOf(one);
        var ox = dir < 0 ? one.x - STEM_DX : one.x + STEM_DX;
        var nbr = oi > 0 ? g.items[oi - 1] : g.items[oi + 1];
        var nx = nbr ? (dir < 0 ? nbr.x - STEM_DX : nbr.x + STEM_DX) : ox;
        var len = Math.min(sp * 1.1, Math.abs(nx - ox) * 0.72);
        var stub = oi > 0 ? ox - len : ox + len;
        out.push('<rect class="beam" x="' + n1(Math.min(ox, stub) - (oi > 0 ? 0 : stemW / 2)) + '" y="' + n1(y2) +
          '" width="' + n1(Math.abs(stub - ox) + stemW / 2) + '" height="' + n1(h2) + '" fill="currentColor"/>');
      }
    });

    // ── 셋잇단 괄호 + '3'
    (function () {
      var i = 0;
      while (i < merged.length) {
        if (!merged[i].trip) { i++; continue; }
        var j = i;
        while (j + 1 < merged.length && merged[j + 1].trip &&
               Math.floor(merged[j + 1].t / 4) === Math.floor(merged[i].t / 4)) j++;
        var run = merged.slice(i, j + 1);
        if (run.length >= 2) {
          var g = run[0].group;
          var up = g ? (g.dir > 0) : !run[0].stemDown;
          var xs = run.map(function (m) { return m.x; });
          var xa = Math.min.apply(null, xs) - sp * 0.42, xb = Math.max.apply(null, xs) + sp * 0.42;
          var yTop = 1e9, yBot = -1e9;
          run.forEach(function (m) { yTop = Math.min(yTop, m.y); yBot = Math.max(yBot, m.y); });
          var by = up ? yTop - sp * 2.35 : yBot + sp * 2.35;
          var tick = sp * 0.5;
          out.push('<g class="trip"><path d="M' + n1(xa) + ' ' + n1(by + (up ? tick : -tick)) + ' L' + n1(xa) + ' ' + n1(by) +
            ' L' + n1(xb) + ' ' + n1(by) + ' L' + n1(xb) + ' ' + n1(by + (up ? tick : -tick)) +
            '" fill="none" stroke="currentColor" stroke-width="' + Math.max(0.8, sp * 0.09).toFixed(2) + '"/>' +
            '<text x="' + n1((xa + xb) / 2) + '" y="' + n1(by + (up ? -sp * 0.42 : sp * 1.2)) +
            '" text-anchor="middle" font-size="' + n1(sp * 1.7) + '" font-style="italic">3</text></g>');
        }
        i = j + 1;
      }
    })();

    return { svg: out.join(''), map: map };
  }

  window.BOGEY_STAFF = { layout: layout };
})();
