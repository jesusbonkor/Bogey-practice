/* ─────────────────────────────────────────────────────────────
   보기 대령 행진곡 · 금관 6중주 파트 연습
   ───────────────────────────────────────────────────────────── */
(function () {
  'use strict';

  var D = window.BOGEY;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ══════════ 1. 상태 ══════════ */
  var PARTS = D.parts.map(function (p) { return p.id; });
  var state = {
    part: 'tpt1',
    mode: 'all',          // all | mine | minus
    tempo: 1,             // 0.75 | 0.85 | 1
    repeat: true,
    metro: false,
    countIn: true,
    vols: {}, mute: {}, solo: {},
    tab: 'practice',
    page: 1,
    zoom: false
  };
  PARTS.forEach(function (p) { state.vols[p] = 0.85; state.mute[p] = false; state.solo[p] = false; });
  try {
    var saved = JSON.parse(localStorage.getItem('bogey.v1') || '{}');
    if (saved && saved.vols) {
      state.vols = Object.assign(state.vols, saved.vols);
      state.mute = Object.assign(state.mute, saved.mute || {});
      state.part = saved.part && PARTS.indexOf(saved.part) >= 0 ? saved.part : 'tpt1';
      state.mode = ['all', 'mine', 'minus'].indexOf(saved.mode) >= 0 ? saved.mode : 'all';
      state.tempo = [0.75, 0.85, 1].indexOf(saved.tempo) >= 0 ? saved.tempo : 1;
      state.metro = !!saved.metro;
      state.countIn = saved.countIn !== false;
      state.repeat = saved.repeat !== false;
    }
  } catch (e) {}
  function persist() {
    try {
      localStorage.setItem('bogey.v1', JSON.stringify({
        vols: state.vols, mute: state.mute, part: state.part, mode: state.mode,
        tempo: state.tempo, metro: state.metro, countIn: state.countIn, repeat: state.repeat
      }));
    } catch (e) {}
  }

  var BPM_BASE = D.bpm;                    // 112
  var BARS = D.bars, BEATS = D.beats;      // 44, 4

  function bpm() { return BPM_BASE * state.tempo; }
  function beatDur() { return 60 / bpm(); }
  function partInfo(id) { for (var i = 0; i < D.parts.length; i++) if (D.parts[i].id === id) return D.parts[i]; return D.parts[0]; }
  function markOf(bar) {
    var m = D.marks[0];
    for (var i = 0; i < D.marks.length; i++) if (bar >= D.marks[i].bar) m = D.marks[i];
    return m;
  }
  function pageOf(bar) {
    for (var i = 0; i < D.pages.length; i++) if (bar >= D.pages[i].from && bar <= D.pages[i].to) return D.pages[i].page;
    return 1;
  }
  function pageRange(pg) {
    for (var i = 0; i < D.pages.length; i++) if (D.pages[i].page === pg) return D.pages[i];
    return D.pages[0];
  }
  function fmtBar(bar) { return bar + ' / ' + BARS + ' 마디'; }

  /* ══════════ 2. 오디오 ══════════ */
  var A = { ctx: null, master: null, bus: {}, reverb: null, revSend: null, comp: null };

  var INST = {
    tpt1: { cut: 3600, q: 1.1, atk: 0.012, dec: 0.10, sus: 0.72, rel: 0.10, amp: 0.155, pan: -0.28,
            osc: [{ type: 'sawtooth', ratio: 1, gain: 1 }, { type: 'square', ratio: 1, gain: 0.16, detune: 6 }, { type: 'sawtooth', ratio: 2, gain: 0.10, detune: -4 }] },
    tpt2: { cut: 3100, q: 1.0, atk: 0.014, dec: 0.10, sus: 0.70, rel: 0.10, amp: 0.150, pan: -0.10,
            osc: [{ type: 'sawtooth', ratio: 1, gain: 1 }, { type: 'square', ratio: 1, gain: 0.13, detune: -6 }, { type: 'sawtooth', ratio: 2, gain: 0.08, detune: 5 }] },
    euph1: { cut: 1750, q: 0.9, atk: 0.024, dec: 0.12, sus: 0.78, rel: 0.12, amp: 0.150, pan: 0.08,
            osc: [{ type: 'triangle', ratio: 1, gain: 1 }, { type: 'sawtooth', ratio: 1, gain: 0.34, detune: -3 }, { type: 'sine', ratio: 2, gain: 0.12 }] },
    euph2: { cut: 1500, q: 0.9, atk: 0.026, dec: 0.12, sus: 0.76, rel: 0.12, amp: 0.150, pan: 0.22,
            osc: [{ type: 'triangle', ratio: 1, gain: 1 }, { type: 'sawtooth', ratio: 1, gain: 0.30, detune: 4 }, { type: 'sine', ratio: 2, gain: 0.10 }] },
    tbn:   { cut: 1250, q: 1.0, atk: 0.020, dec: 0.13, sus: 0.74, rel: 0.13, amp: 0.150, pan: 0.30,
            osc: [{ type: 'sawtooth', ratio: 1, gain: 1 }, { type: 'triangle', ratio: 1, gain: 0.45, detune: 3 }, { type: 'sawtooth', ratio: 2, gain: 0.10 }] },
    tuba:  { cut: 760, q: 0.8, atk: 0.028, dec: 0.14, sus: 0.80, rel: 0.14, amp: 0.115, pan: 0.02,
            osc: [{ type: 'sine', ratio: 1, gain: 1 }, { type: 'triangle', ratio: 1, gain: 0.42, detune: -2 }, { type: 'sawtooth', ratio: 1, gain: 0.16 }] }
  };

  function makeReverb(ctx, seconds, decay) {
    var rate = ctx.sampleRate, len = Math.floor(rate * seconds);
    var buf = ctx.createBuffer(2, len, rate);
    for (var ch = 0; ch < 2; ch++) {
      var data = buf.getChannelData(ch);
      for (var i = 0; i < len; i++) {
        data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
      }
    }
    var conv = ctx.createConvolver();
    conv.buffer = buf;
    return conv;
  }

  function ensureAudio() {
    if (A.ctx) return A.ctx;
    var Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    var ctx = new Ctx();

    var comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -16; comp.knee.value = 22; comp.ratio.value = 3.2;
    comp.attack.value = 0.005; comp.release.value = 0.25;
    var master = ctx.createGain(); master.gain.value = 0.92;
    master.connect(comp); comp.connect(ctx.destination);

    var reverb = makeReverb(ctx, 1.15, 2.6);
    var revSend = ctx.createGain(); revSend.gain.value = 0.14;
    var revOut = ctx.createGain(); revOut.gain.value = 0.9;
    revSend.connect(reverb); reverb.connect(revOut); revOut.connect(master);

    A.ctx = ctx; A.master = master; A.comp = comp; A.reverb = reverb; A.revSend = revSend;

    PARTS.forEach(function (pid) {
      var cfg = INST[pid];
      var g = ctx.createGain(); g.gain.value = 0;
      var pan = (ctx.createStereoPanner ? ctx.createStereoPanner() : null);
      if (pan) { pan.pan.value = cfg.pan || 0; g.connect(pan); pan.connect(master); pan.connect(revSend); }
      else { g.connect(master); g.connect(revSend); }
      A.bus[pid] = g;
    });
    applyMix();
    return ctx;
  }

  /* 첫 터치에서 오디오 잠금 해제 (안드로이드·인앱 브라우저) */
  function beginAudio() {
    var ctx = ensureAudio();
    if (!ctx) return null;
    try {
      var src = ctx.createBufferSource();
      src.buffer = ctx.createBuffer(1, 1, ctx.sampleRate);
      src.connect(ctx.destination);
      src.start(0);
    } catch (e) {}
    if (ctx.state !== 'running') { try { ctx.resume(); } catch (e) {} }
    return ctx;
  }
  function warmAudio() {
    var ctx = ensureAudio();
    if (!ctx) return;
    try {
      var o = ctx.createOscillator(), g = ctx.createGain();
      g.gain.value = 0.0001; o.frequency.value = 220;
      o.connect(g); g.connect(A.master); o.start(); o.stop(ctx.currentTime + 0.05);
      var src = ctx.createBufferSource();
      src.buffer = ctx.createBuffer(1, 1, ctx.sampleRate);
      src.connect(A.master); src.start(0);
    } catch (e) {}
    if (ctx.state !== 'running') { try { ctx.resume(); } catch (e) {} }
  }
  function whenRunning(fn) {
    var ctx = ensureAudio();
    if (ctx && ctx.state === 'running') return fn();
    var done = false;
    function go() { if (done) return; done = true; fn(); }
    try { ctx.resume().then(go).catch(go); } catch (e) { go(); }
    setTimeout(go, 350);
  }

  /* 파트별 실효 음량 */
  function anySolo() { return PARTS.some(function (p) { return state.solo[p]; }); }
  function targetGain(pid) {
    var v = state.vols[pid];
    if (state.mute[pid]) v = 0;
    if (anySolo() && !state.solo[pid]) v = 0;
    if (state.mode === 'mine') v = (pid === state.part) ? Math.max(v, 0.8) : 0;
    else if (state.mode === 'minus') v = (pid === state.part) ? 0 : v;
    else if (state.mode === 'all' && pid === state.part) v = Math.min(1, v * 1.18);
    return v;
  }
  function applyMix() {
    if (!A.ctx) return;
    var t = A.ctx.currentTime;
    PARTS.forEach(function (pid) {
      var g = A.bus[pid]; if (!g) return;
      var v = targetGain(pid);
      g.gain.setTargetAtTime(v, t, 0.02);
      g.mute = (v === 0);
    });
  }
  function liveGain(pid) {
    var v = targetGain(pid);
    return v;
  }

  /* 한 음 */
  function voice(pid, midi, when, dur, gainScale) {
    var ctx = A.ctx, bus = A.bus[pid], cfg = INST[pid];
    if (!ctx || !bus) return;
    var t0 = when, rel = Math.min(cfg.rel, Math.max(0.055, dur * 0.55));
    var t1 = when + Math.max(0.06, dur);
    var f0 = 440 * Math.pow(2, (midi - 69) / 12);
    var amp = cfg.amp * (gainScale == null ? 1 : gainScale);
    if (amp <= 0.0005) return;

    var g = ctx.createGain();
    var peak = amp;
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0008, peak), t0 + cfg.atk);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0006, peak * cfg.sus), t0 + cfg.atk + cfg.dec);
    g.gain.setValueAtTime(Math.max(0.0006, peak * cfg.sus), Math.max(t0 + cfg.atk + cfg.dec, t1 - rel));
    g.gain.exponentialRampToValueAtTime(0.0001, t1 + rel);

    var lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.Q.value = cfg.q;
    lp.frequency.setValueAtTime(Math.min(15000, cfg.cut * 2.0), t0);
    lp.frequency.exponentialRampToValueAtTime(Math.max(220, cfg.cut * 0.85), t0 + 0.10);
    g.connect(lp); lp.connect(bus);

    for (var i = 0; i < cfg.osc.length; i++) {
      var o = cfg.osc[i];
      var osc = ctx.createOscillator();
      osc.type = o.type;
      osc.frequency.setValueAtTime(f0 * o.ratio, t0);
      if (o.detune) osc.detune.setValueAtTime(o.detune, t0);
      var og = ctx.createGain(); og.gain.value = o.gain;
      osc.connect(og); og.connect(g);
      osc.start(t0);
      osc.stop(t1 + rel + 0.06);
    }
  }

  function click(when, accent) {
    var ctx = A.ctx; if (!ctx) return;
    var g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, when);
    g.gain.exponentialRampToValueAtTime(accent ? 0.30 : 0.17, when + 0.003);
    g.gain.exponentialRampToValueAtTime(0.0001, when + (accent ? 0.085 : 0.055));
    g.connect(A.master);
    var o = ctx.createOscillator();
    o.type = 'sine';
    o.frequency.setValueAtTime(accent ? 1720 : 1180, when);
    o.connect(g); o.start(when); o.stop(when + 0.12);
  }

  /* ══════════ 3. 반주(재생) 엔진 ══════════ */
  var P = {
    resumeBar: 1,
    on: false, timer: null, startT: 0, evs: [], idx: 0, bars: [], countStart: 0, countOn: false,
    lastBar: 0, stopAt: 0
  };

  function formBars() {
    var src = state.repeat ? D.form.repeat : D.form.single;
    var out = [];
    src.forEach(function (rg) {
      for (var b = rg[0]; b <= rg[1]; b++) out.push(b);
    });
    return out;
  }

  function buildEvents() {
    P.bars = formBars();
    var evs = [];
    P.bars.forEach(function (bar, bi) {
      PARTS.forEach(function (pid) {
        var list = D.notes[pid][bar - 1] || [];
        for (var i = 0; i < list.length; i++) {
          var e = list[i];
          evs.push({ b: bi * BEATS + e.t, d: e.d, m: e.m, p: pid });
        }
      });
    });
    evs.sort(function (a, b) { return a.b - b.b; });
    P.evs = evs;
    P.idx = 0;
  }

  function start(fromBar) {
    var ctx = ensureAudio();
    if (!ctx) return;
    var bd = beatDur();
    if (fromBar == null) fromBar = 1;
    var startIdxBar = 0;
    if (fromBar > 1) {
      startIdxBar = P.bars.indexOf(fromBar);
      if (startIdxBar < 0) startIdxBar = 0;
    }
    var lead = 0.16;
    var countBeats = (state.countIn && fromBar === 1) ? 4 : 0;
    var t0 = ctx.currentTime + lead + countBeats * bd;
    P.startT = t0;
    P.countStart = ctx.currentTime + lead;
    P.countOn = countBeats > 0;
    P.on = true;
    P.lastBar = 0;
    P.baseIdx = startIdxBar * BEATS;
    // 이벤트 인덱스를 시작 지점으로
    P.idx = 0;
    while (P.idx < P.evs.length && P.evs[P.idx].b < P.baseIdx - 0.001) P.idx++;

    if (countBeats) {
      for (var i = 0; i < countBeats; i++) click(P.countStart + i * bd, i === 0);
    }
    if (state.metro) {
      for (var bb = P.baseIdx; bb < P.bars.length * BEATS; bb++) {
        click(t0 + (bb - P.baseIdx) * bd, bb % BEATS === 0);
      }
    }
    P.stopAt = t0 + (P.bars.length * BEATS - P.baseIdx) * bd;
    ui.playState(true);
    if (P.timer) clearInterval(P.timer);
    P.timer = setInterval(tick, 40);
    tick();
  }

  function tick() {
    if (!P.on || !A.ctx) return;
    var ctx = A.ctx, now = ctx.currentTime;
    var horizon = now + 0.22;
    var bd = beatDur();
    while (P.idx < P.evs.length) {
      var e = P.evs[P.idx];
      var when = P.startT + (e.b - P.baseIdx) * bd;
      if (when > horizon) break;
      var amp = liveGain(e.p);
      if (amp > 0.005) voice(e.p, e.m, Math.max(when, now + 0.005), e.d * bd, amp);
      P.idx++;
    }
    if (now > P.stopAt + 0.4) { stop(true); }
  }

  function stop(ended) {
    if (!ended && P.on && P.lastBar) { P.resumeBar = P.lastBar; RESUME.bar = P.lastBar; }
    if (ended) { P.resumeBar = 1; RESUME.bar = 1; }
    P.on = false;
    if (P.timer) { clearInterval(P.timer); P.timer = null; }
    // 예약된 소리를 끊기 위해 파트 버스를 잠깐 닫는다
    if (A.ctx) {
      var t = A.ctx.currentTime;
      PARTS.forEach(function (pid) {
        var g = A.bus[pid]; if (!g) return;
        try {
          g.gain.cancelScheduledValues(t);
          g.gain.setTargetAtTime(0.0001, t, 0.012);
        } catch (err) {}
      });
      setTimeout(function () { applyMix(); }, 90);
    }
    ui.playState(false);
    ui.beats(-1, false);
    STAFF.prog = 0; staffDraw();
    ui.barInfo(P.lastBar || 1);
  }

  var RESUME = { bar: 1 };
  function toggle() {
    if (P.on) { stop(); return; }
    whenRunning(function () {
      buildEvents();
      start(RESUME.bar || 1);
    });
  }

  /* 현재 재생 위치(마디) */
  function curBar() {
    if (!P.on || !A.ctx) return 0;
    var bd = beatDur();
    var beats = (A.ctx.currentTime - P.startT) / bd;
    if (beats < 0) return P.bars[P.baseIdx / BEATS] || 1;
    var bi = Math.floor(beats / BEATS) + (P.baseIdx / BEATS);
    if (bi >= P.bars.length) return P.bars[P.bars.length - 1];
    return P.bars[bi];
  }


  /* ══════════ 3-2. 오선 미리보기 ══════════ */
  var RANGE = {};
  (function () {
    PARTS.forEach(function (p) {
      var lo = 999, hi = -999;
      D.notes[p].forEach(function (bar) {
        bar.forEach(function (e) { if (e.m < lo) lo = e.m; if (e.m > hi) hi = e.m; });
      });
      RANGE[p] = { lo: lo - 2, hi: hi + 2 };
    });
  })();

  var STAFF = { canvas: null, ctx: null, w: 0, h: 0, dpr: 1, bar: 1, part: 'tpt1', prog: 0 };

  function staffResize() {
    var cv = STAFF.canvas; if (!cv) return;
    var r = cv.getBoundingClientRect();
    var dpr = Math.min(3, window.devicePixelRatio || 1);
    if (!r.width || !r.height) return;
    if (STAFF.w === Math.round(r.width) && STAFF.h === Math.round(r.height) && STAFF.dpr === dpr) return;
    STAFF.w = Math.round(r.width); STAFF.h = Math.round(r.height); STAFF.dpr = dpr;
    cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr);
    STAFF.ctx = cv.getContext('2d');
    staffDraw();
  }

  function staffDraw() {
    var ctx = STAFF.ctx, w = STAFF.w, h = STAFF.h;
    if (!ctx || !w) return;
    ctx.setTransform(STAFF.dpr, 0, 0, STAFF.dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    var padX = 6, padY = 6, labelW = 22;
    var x0 = padX + labelW, x1 = w - padX;
    var laneH = (h - padY * 2) / 6;
    var beatW = (x1 - x0) / BEATS;

    // 선택 파트 배경
    var selIdx = PARTS.indexOf(STAFF.part);
    ctx.fillStyle = 'rgba(242,193,78,.16)';
    ctx.fillRect(padX, padY + laneH * selIdx, w - padX * 2, laneH - 1);

    for (var k = 0; k < 6; k++) {
      var pid = PARTS[k];
      var top = padY + laneH * k, bot = top + laneH - 2;
      var mid = (top + bot) / 2;
      // 한 줄 오선(가운데선)
      ctx.strokeStyle = k === selIdx ? 'rgba(150,120,40,.45)' : 'rgba(150,135,100,.25)';
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x0, Math.round(mid) + .5); ctx.lineTo(x1, Math.round(mid) + .5); ctx.stroke();

      // 라벨
      ctx.fillStyle = k === selIdx ? '#6b5312' : 'rgba(120,105,70,.75)';
      ctx.font = (k === selIdx ? '800 ' : '600 ') + Math.max(7, Math.min(10, laneH * 0.34)) + 'px system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(partInfo(pid).short, padX, mid);

      var notes = D.notes[pid][STAFF.bar - 1] || [];
      var rg = RANGE[pid];
      var span = Math.max(5, rg.hi - rg.lo);
      var d = Math.max(2.6, Math.min(5.2, laneH * 0.20));
      for (var n = 0; n < notes.length; n++) {
        var e = notes[n];
        var nx = x0 + beatW * e.t + d * 1.2;
        var ny = bot - laneH * 0.18 - ((e.m - rg.lo) / span) * (laneH * 0.62);
        ctx.fillStyle = k === selIdx ? partInfo(pid).color : 'rgba(165,150,115,.75)';
        ctx.beginPath();
        ctx.ellipse(nx, ny, d, d * .8, -0.25, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // 박 눈금
    ctx.strokeStyle = 'rgba(120,100,55,.16)';
    ctx.setLineDash([2, 3]);
    for (var b = 1; b < BEATS; b++) {
      var gx = x0 + beatW * b;
      ctx.beginPath(); ctx.moveTo(gx, padY); ctx.lineTo(gx, h - padY); ctx.stroke();
    }
    ctx.setLineDash([]);

    // 재생선
    var px = x0 + beatW * Math.min(1, (STAFF.prog || 0) / BEATS);
    ctx.strokeStyle = 'rgba(192,50,44,.82)';
    ctx.lineWidth = 1.8;
    ctx.beginPath(); ctx.moveTo(px, padY - 2); ctx.lineTo(px, h - padY + 2); ctx.stroke();
  }

  function staffSet(bar, part) {
    if (bar) STAFF.bar = bar;
    if (part) STAFF.part = part;
    staffDraw();
  }

  /* ══════════ 4. 화면 ══════════ */
  var ui = {
    playState: function (on) {
      var b = $('#playBtn');
      b.classList.toggle('is-playing', !!on);
      $('#playIcon').textContent = on ? '■' : '▶';
      b.setAttribute('aria-label', on ? '멈춤' : '재생');
    },
    beats: function (n, acc) {
      $$('#beatRow i').forEach(function (el, i) {
        el.classList.toggle('on', i === n);
        el.classList.toggle('acc', i === n && !!acc);
      });
    },
    barInfo: function (bar) {
      var m = markOf(bar);
      $('#markTag').textContent = m.label;
      $('#barText').textContent = fmtBar(bar);
      $('#barNum').textContent = bar;
      staffSet(bar);
      $$('#jumpRow .jump').forEach(function (el) {
        el.classList.toggle('is-on', m.label === el.dataset.label);
      });
      if (!P.on) $('#progFill').style.width = '0%';
      ui.scoreNow(bar);
    },
    scoreNow: function (bar) {
      var pg = pageOf(bar);
      $('#scoreNow').textContent = '지금: ' + pg + '쪽 · ' + bar + '마디 (' + markOf(bar).label + ')';
      if (state.tab === 'score' && P.on) setPage(pg, true);
    },
    part: function () {
      $$('#partRow .part').forEach(function (el) {
        el.classList.toggle('is-on', el.dataset.part === state.part);
      });
      $('#nowPart').textContent = partInfo(state.part).kr;
      staffSet(null, state.part);
    },
    mode: function () {
      $$('#modeRow .mode').forEach(function (el) {
        el.classList.toggle('is-on', el.dataset.mode === state.mode);
        el.setAttribute('aria-pressed', el.dataset.mode === state.mode);
      });
    },
    tempo: function () {
      $$('#tempoRow .tempo').forEach(function (el) {
        el.classList.toggle('is-on', parseFloat(el.dataset.tempo) === state.tempo);
      });
    },
    toggles: function () {
      setTg('#repeatBtn', state.repeat);
      setTg('#metroBtn', state.metro);
      setTg('#countBtn', state.countIn);
    }
  };
  function setTg(sel, on) {
    var el = $(sel); if (!el) return;
    el.classList.toggle('is-on', !!on);
    el.setAttribute('aria-pressed', on ? 'true' : 'false');
  }

  /* 파트 칩 */
  (function buildParts() {
    var row = $('#partRow');
    D.parts.forEach(function (p) {
      var b = document.createElement('button');
      b.className = 'part';
      b.dataset.part = p.id;
      b.innerHTML = '<i style="background:' + p.color + '"></i>' + p.kr;
      b.addEventListener('click', function () {
        state.part = p.id; ui.part(); applyMix(); persist();
      });
      row.appendChild(b);
    });
  })();

  /* 리허설 점프 칩 */
  (function buildJumps() {
    var row = $('#jumpRow');
    D.marks.forEach(function (m) {
      var b = document.createElement('button');
      b.className = 'jump';
      b.dataset.label = m.label;
      b.textContent = m.label + ' ' + m.bar;
      b.addEventListener('click', function () {
        if (P.on) stop(true);
        RESUME.bar = m.bar;
        buildEvents();
        whenRunning(function () { start(m.bar); });
        ui.barInfo(m.bar);
      });
      row.appendChild(b);
    });
  })();

  /* 모드 */
  $$('#modeRow .mode').forEach(function (el) {
    el.addEventListener('click', function () {
      state.mode = el.dataset.mode; ui.mode(); applyMix(); persist();
    });
  });

  /* 빠르기 */
  $$('#tempoRow .tempo').forEach(function (el) {
    el.addEventListener('click', function () {
      var next = parseFloat(el.dataset.tempo);
      var wasOn = P.on, at = curBar();
      state.tempo = next; ui.tempo(); persist();
      if (wasOn) {
        stop();
        whenRunning(function () { buildEvents(); start(at || 1); });
      }
    });
  });

  /* 토글 */
  $('#repeatBtn').addEventListener('click', function () {
    state.repeat = !state.repeat; ui.toggles(); persist();
    if (P.on) {
      var at = curBar(); stop();
      whenRunning(function () { buildEvents(); start(at || 1); });
    }
  });
  $('#metroBtn').addEventListener('click', function () {
    state.metro = !state.metro; ui.toggles(); persist();
    if (P.on) { var at = curBar(); stop(); whenRunning(function () { buildEvents(); start(at || 1); }); }
  });
  $('#countBtn').addEventListener('click', function () {
    state.countIn = !state.countIn; ui.toggles(); persist();
  });

  /* 재생 버튼 */
  $('#playBtn').addEventListener('click', function () {
    beginAudio(); warmAudio();
    toggle();
  });

  /* 파트 음량 탭 */
  (function buildMix() {
    var list = $('#mixList');
    D.parts.forEach(function (p) {
      var row = document.createElement('div');
      row.className = 'mix-row';
      row.innerHTML =
        '<span class="mix-name"><i style="background:' + p.color + '"></i>' + p.kr + '</span>' +
        '<input type="range" min="0" max="100" value="' + Math.round(state.vols[p.id] * 100) + '" aria-label="' + p.kr + ' 음량">' +
        '<span class="mix-btns"><button data-k="m">M</button><button data-k="s">S</button></span>';
      var slider = row.querySelector('input');
      slider.addEventListener('input', function () {
        state.vols[p.id] = slider.value / 100;
        if (state.vols[p.id] > 0 && state.mute[p.id]) { state.mute[p.id] = false; reflect(); }
        applyMix(); persist();
      });
      row.querySelectorAll('button').forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (btn.dataset.k === 'm') state.mute[p.id] = !state.mute[p.id];
          else state.solo[p.id] = !state.solo[p.id];
          reflect(); applyMix(); persist();
        });
      });
      function reflect() {
        var mb = row.querySelector('button[data-k="m"]'), sb = row.querySelector('button[data-k="s"]');
        mb.classList.toggle('on', !!state.mute[p.id]);
        sb.classList.toggle('on', !!state.solo[p.id]);
        sb.classList.toggle('solo', !!state.solo[p.id]);
        row.style.opacity = state.mute[p.id] ? '.55' : '1';
      }
      row._reflect = reflect;
      reflect();
      list.appendChild(row);
    });
    $('#mixReset').addEventListener('click', function () {
      PARTS.forEach(function (p) { state.vols[p] = 0.85; state.mute[p] = false; state.solo[p] = false; });
      $$('#mixList .mix-row').forEach(function (row, i) {
        row.querySelector('input').value = 85;
        if (row._reflect) row._reflect();
      });
      applyMix(); persist();
    });
  })();

  /* 탭 */
  $$('.tab').forEach(function (t) {
    t.addEventListener('click', function () {
      state.tab = t.dataset.tab;
      $$('.tab').forEach(function (x) { x.classList.toggle('is-on', x === t); });
      ['practice', 'mix', 'score'].forEach(function (k) {
        var el = $('#tab-' + k);
        if (el) el.hidden = (k !== state.tab);
      });
      if (state.tab === 'score') {
        var cb = curBar();
        if (P.on && cb) { setPage(pageOf(cb), true); ui.scoreNow(cb); }
        else setPage(state.page, false);
      }
    });
  });

  /* 총보 */
  function setPage(n, follow) {
    n = Math.max(1, Math.min(D.pages.length, n));
    state.page = n;
    var img = $('#scoreImg');
    img.src = 'score/page-' + n + '.png';
    img.alt = '보기 대령 행진곡 총보 ' + n + '쪽';
    $('#pgText').textContent = n + ' / ' + D.pages.length + '쪽';
    if (!follow) {
      var r = pageRange(n);
      $('#scoreNow').textContent = n + '쪽 · ' + r.from + '–' + r.to + '마디';
    }
  }
  $('#prevPg').addEventListener('click', function () { setPage(state.page - 1, false); });
  $('#nextPg').addEventListener('click', function () { setPage(state.page + 1, false); });
  $('#zoomBtn').addEventListener('click', function () {
    state.zoom = !state.zoom;
    $('#scoreView').classList.toggle('zoom', state.zoom);
    $('#zoomBtn').textContent = state.zoom ? '🔍 원래 크기' : '🔍 크게 보기';
  });

  /* ══════════ 5. 표지 → 앱 ══════════ */
  $('#startBtn').addEventListener('click', function () {
    ensureAudio(); beginAudio(); warmAudio();
    var cover = $('#cover');
    cover.classList.add('is-out');
    $('#app').hidden = false;
    buildEvents();
    ui.part(); ui.mode(); ui.tempo(); ui.toggles();
    ui.barInfo(1);
    STAFF.canvas = $('#staff');
    staffResize();
    setTimeout(function () { cover.style.display = 'none'; staffResize(); }, 460);
  });

  /* ══════════ 6. 표시 루프 ══════════ */
  function raf() {
    if (P.on && A.ctx) {
      var bd = beatDur();
      var rel = (A.ctx.currentTime - P.startT) / bd;   // 시작 기준 박
      if (rel < 0) {
        // 예비 박
        var countIdx = Math.floor((A.ctx.currentTime - P.countStart) / bd);
        var cnt = 4 - Math.max(0, Math.min(3, countIdx));
        ui.beats(-1, false);
        $('#markTag').textContent = '예비';
        $('#barNum').textContent = (cnt > 0 ? cnt : 1);
        $('#barText').textContent = '예비 박 · ' + (P.bars[0] || 1) + '마디부터';
        if (countIdx >= 4) { $('#barText').textContent = fmtBar(P.bars[0] || 1); $('#barNum').textContent = P.bars[0] || 1; }
      } else {
        var absBeats = rel + P.baseIdx;
        var bi = Math.floor(absBeats / BEATS);
        var bar = P.bars[Math.min(bi, P.bars.length - 1)] || 1;
        var beat = Math.floor(absBeats % BEATS + 0.0001);
        if (bar !== P.lastBar) { P.lastBar = bar; ui.barInfo(bar); }
        ui.beats(beat, beat === 0);
        STAFF.prog = absBeats % BEATS;
        $('#progFill').style.width = Math.min(100, (absBeats / Math.max(1, P.bars.length * BEATS)) * 100) + '%';
        staffDraw();
      }
    }
    requestAnimationFrame(raf);
  }
  requestAnimationFrame(raf);

  /* 첫 화면 상태 */
  ui.part(); ui.mode(); ui.tempo(); ui.toggles(); ui.barInfo(1);
  setPage(1, false);

  /* 화면 스크롤 잠금 (연습·표지) */
  document.addEventListener('touchmove', function (e) {
    var sc = e.target.closest ? e.target.closest('.score-view, .pane-mix') : null;
    if (!sc) e.preventDefault();
  }, { passive: false });

  window.addEventListener('pagehide', function () { if (P.on) stop(true); });
  window.addEventListener('resize', function () { staffResize(); });
  STAFF.canvas = $('#staff');
  staffResize();

  /* ══════════ 7. 검수용 훅 (화면 영향 없음) ══════════ */
/* 테스트용 훅(개발 검수용, 화면에는 영향 없음) */
window.__bogey = {
  state: state, A: A, P: P,
  start: start, stop: stop, buildEvents: buildEvents, formBars: formBars,
  beatDur: beatDur, targetGain: targetGain, curBar: curBar, markOf: markOf, pageOf: pageOf,
  voice: voice, applyMix: applyMix, INST: INST,
  tap: function (pid) {
    var ctx = A.ctx; if (!ctx) return null;
    var an = ctx.createAnalyser(); an.fftSize = 1024;
    (pid ? A.bus[pid] : A.master).connect(an);
    return an;
  },
  rms: function (an) {
    if (!an) return 0;
    var buf = new Float32Array(an.fftSize);
    an.getFloatTimeDomainData(buf);
    var s = 0; for (var i = 0; i < buf.length; i++) s += buf[i] * buf[i];
    return Math.sqrt(s / buf.length);
  },
  peakRMS: function (an, ms) {
    var self = this, best = 0, t0 = performance.now();
    return new Promise(function (res) {
      (function loop() {
        best = Math.max(best, self.rms(an));
        if (performance.now() - t0 < ms) requestAnimationFrame(loop);
        else res(best);
      })();
    });
  }
};
})();