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
    repeatCount: 1,       // 전체 연습 반복 횟수: 1 | 2 | 3 | 0(계속) — 악보 도돌이는 늘 켜짐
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
      state.repeatCount = [0, 1, 2, 3].indexOf(saved.repeatCount) >= 0 ? saved.repeatCount : 1;
    }
  } catch (e) {}
  /* 예비 박은 1마디부터 시작할 때 늘 4박으로 나간다 — 끄는 버튼 없음 */
  state.countIn = true;
  function persist() {
    try {
      localStorage.setItem('bogey.v1', JSON.stringify({
        vols: state.vols, mute: state.mute, part: state.part, mode: state.mode,
        tempo: state.tempo, metro: state.metro,
        repeatCount: state.repeatCount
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
  var A = { ctx: null, master: null, bus: {}, reverb: null, revSend: null, comp: null,
            metro: null, clickNodes: [], clickLog: [] };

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
    // 메트로놈 전용 버스 — 멈출 때 이 버스에 예약된 클릭을 한꺼번에 끊는다
    var metro = ctx.createGain(); metro.gain.value = 1; metro.connect(master);
    A.metro = metro; A.clickNodes = [];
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
    g.connect(A.metro || A.master);
    var o = ctx.createOscillator();
    o.type = 'sine';
    o.frequency.setValueAtTime(accent ? 1720 : 1180, when);
    o.connect(g); o.start(when); o.stop(when + 0.12);
    // 멈춤·빠르기 변경 때 확실히 끊으려고 예약한 클릭을 기억해 둔다
    var now = ctx.currentTime;
    A.clickNodes.push({ o: o, g: g, when: when });
    A.clickLog.push(when);
    if (A.clickLog.length > 400) A.clickLog.shift();
    if (A.clickNodes.length > 4) {
      A.clickNodes = A.clickNodes.filter(function (n) { return n.when > now - 1; });
    }
  }

  /* 예약된 메트로놈 클릭을 모두 끊는다 */
  function killClicks() {
    if (!A.ctx) { A.clickNodes = []; return; }
    var t = A.ctx.currentTime;
    (A.clickNodes || []).forEach(function (n) {
      try { n.g.gain.cancelScheduledValues(t); n.g.gain.setTargetAtTime(0.0001, t, 0.008); } catch (e) {}
      try { n.o.stop(t + 0.06); } catch (e) {}
    });
    A.clickNodes = [];
    A.clickLog = [];            /* 진단용 기록도 지운다(멈춘 뒤 옛 기록이 섞이지 않게) */
  }

  /* ══════════ 3. 반주(재생) 엔진 ══════════ */
  var P = {
    resumeBar: 1,
    on: false, timer: null, startT: 0, evs: [], idx: 0, bars: [], countStart: 0, countOn: false,
    lastBar: 0, stopAt: 0,
    /* 전체 연습 반복(회차) 상태 */
    passLen: 0,          // 한 바퀴(도돌이 포함 66마디)의 박 수
    p0: 0,               // 첫 회차를 시작한 박(마디 점프하면 0이 아님)
    rounds: 1,           // 이번 재생에서 돌 횟수(Infinity = 계속)
    round: 0,            // 지금 회차(0부터)
    segStart: 0,         // 지금 회차가 시작하는 오디오 시각
    segFrom: 0,          // 지금 회차를 시작한 박
    segIdx: 0,           // 지금 회차에서 예약할 음표 위치
    metroIdx: 0,         // 지금 회차에서 찍을 박 위치
    roundShown: 0
  };

  /* 악보의 도돌이표는 늘 켜져 있다 — 인쇄본 그대로 66마디 */
  function formBars() {
    var out = [];
    (D.form.repeat || D.form.single).forEach(function (rg) {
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
    P.passLen = P.bars.length * BEATS;
    P.segIdx = 0;
    P.metroIdx = 0;
  }

  /* roundsLeft: 남은 회차(0 = 계속). 생략하면 설정된 repeatCount를 쓴다. */
  function start(fromBar, roundsLeft) {
    var ctx = ensureAudio();
    if (!ctx) return;
    // 일시정지·정지로 닫아 둔 파트 버스를 지금 설정대로 다시 연다
    applyMix();
    var bd = beatDur();
    if (fromBar == null) fromBar = 1;
    if (!P.bars.length) P.bars = formBars();
    P.passLen = P.bars.length * BEATS;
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
    P.roundShown = 0;
    P.p0 = startIdxBar * BEATS;
    var n = (roundsLeft == null) ? state.repeatCount : roundsLeft;
    P.rounds = (n === 0) ? Infinity : n;
    P.round = 0;
    P.segStart = t0;
    P.segFrom = P.p0;
    P.segIdx = 0;
    // 이벤트 인덱스를 시작 지점으로
    while (P.segIdx < P.evs.length && P.evs[P.segIdx].b < P.p0 - 0.001) P.segIdx++;

    if (countBeats) {
      for (var i = 0; i < countBeats; i++) click(P.countStart + i * bd, i === 0);
    }
    // 메트로놈은 tick()에서 악기 소리와 같은 예고 범위(horizon) 안에서만 예약한다
    // → 멈추거나 빠르기를 바꿔도 옛 빠르기의 클릭이 뒤에 남지 않는다.
    P.metroIdx = 0;
    /* 전체 길이: 첫 회차는 시작 지점부터, 나머지 회차는 한 바퀴씩 */
    P.endT = t0 + (P.passLen - P.p0) * bd +
             (P.rounds === Infinity ? 0 : (P.rounds - 1) * P.passLen * bd);
    P.stopAt = (P.rounds === Infinity) ? Infinity : P.endT;
    ui.playState('playing');
    ui.stopState(true);
    ui.repeatLabel();
    if (P.timer) clearInterval(P.timer);
    P.timer = setInterval(tick, 40);
    tick();
  }

  /* 지금 오디오 시각이 몇 번째 회차인지(-1이면 예비 박) */
  function roundAt(t) {
    if (!P.on) return -1;
    var bd = beatDur();
    var el = t - P.startT;
    if (el < 0) return -1;
    var firstLen = (P.passLen - P.p0) * bd;
    if (el < firstLen) return 0;
    return 1 + Math.floor((el - firstLen) / (P.passLen * bd));
  }

  /* 지금 오디오 시각의 악보 위치(박, 한 바퀴 기준). 예비 박이면 -1 */
  function passBeatAt(t) {
    var bd = beatDur();
    var k = roundAt(t);
    if (k < 0) return -1;
    var firstLen = (P.passLen - P.p0) * bd;
    var local = (k === 0)
      ? (t - P.startT)
      : (t - P.startT - firstLen - (k - 1) * P.passLen * bd);
    return (k === 0 ? P.p0 : 0) + local / bd;
  }

  function tick() {
    if (!P.on || !A.ctx) return;
    var ctx = A.ctx, now = ctx.currentTime;
    var horizon = now + 0.22;
    var bd = beatDur();
    /* 회차 경계는 이음매 없이 넘어간다 — 예고 범위(horizon) 안에 다음 회차가
       들어오면 곧바로 그 회차의 첫 음표·첫 박을 예약한다. */
    for (var guard = 0; guard < 8; guard++) {
      var roundEndT = P.segStart + (P.passLen - P.segFrom) * bd;
      // 악기 소리
      while (P.segIdx < P.evs.length) {
        var e = P.evs[P.segIdx];
        var when = P.segStart + (e.b - P.segFrom) * bd;
        if (when > horizon) break;
        var amp = liveGain(e.p);
        if (amp > 0.005) voice(e.p, e.m, Math.max(when, now + 0.005), e.d * bd, amp);
        P.segIdx++;
      }
      // 메트로놈: 예고 범위 안의 박만 지금 빠르기로 찍는다
      if (state.metro) {
        while (P.segFrom + P.metroIdx < P.passLen) {
          var wt = P.segStart + P.metroIdx * bd;
          if (wt > horizon) break;
          click(Math.max(wt, now + 0.005), (Math.round(P.segFrom) + P.metroIdx) % BEATS === 0);
          P.metroIdx++;
        }
      }
      if (roundEndT <= horizon && (P.rounds === Infinity || P.round + 1 < P.rounds)) {
        P.round++;
        P.segStart = roundEndT;
        P.segFrom = 0;
        P.segIdx = 0;
        P.metroIdx = 0;
        continue;
      }
      break;
    }
    if (P.stopAt !== Infinity && now > P.stopAt + 0.4) { stopHard(); return; }
  }

  /* 소리만 즉시 끊는다 — 화면의 마디 위치는 건드리지 않는다(일시정지·정지 공통) */
  function halt() {
    P.on = false;
    P.round = 0; P.segIdx = 0; P.metroIdx = 0; P.segFrom = 0; P.roundShown = 0;
    if (P.timer) { clearInterval(P.timer); P.timer = null; }
    killClicks();
    // 이미 예약된 소리를 끊기 위해 파트 버스를 닫아 둔다
    // (다시 재생할 때 start()가 지금 설정대로 버스를 연다)
    if (A.ctx) {
      var t = A.ctx.currentTime;
      PARTS.forEach(function (pid) {
        var g = A.bus[pid]; if (!g) return;
        try {
          g.gain.cancelScheduledValues(t);
          g.gain.setTargetAtTime(0.0001, t, 0.012);
        } catch (err) {}
      });
    }
  }

  /* ⏸ 일시정지: 지금 마디에 그대로 세운다. ▶를 누르면 그 마디부터 이어진다. */
  function pause() {
    if (!P.on || !A.ctx) return;
    var now = A.ctx.currentTime;
    var pb = passBeatAt(now);
    var bar = curBar() || (P.bars[0] || 1);
    var beatProg = pb >= 0 ? (pb % BEATS) : 0;
    halt();
    P.resumeBar = bar; RESUME.bar = bar;
    // 그 마디의 노란 강조·단 위치·재생선을 그대로 두고 진행률도 그 자리에 멈춘다
    STAFF.prog = beatProg;
    ui.barInfo(bar);
    ui.beats(Math.floor(beatProg + 0.0001), false);
    $('#progFill').style.width =
      (pb >= 0 ? Math.min(100, (pb / Math.max(1, P.passLen)) * 100) : 0).toFixed(2) + '%';
    staffDraw();
    ui.playState(bar > 1 ? 'paused' : 'idle');
    ui.stopState(bar > 1);
    ui.repeatLabel();
  }

  /* ⏹ 정지(처음으로): 소리를 끊고 1마디로 되돌린다 */
  function stopHard() {
    if (P.on) halt();
    killClicks();
    P.resumeBar = 1; RESUME.bar = 1;
    P.round = 0;
    STAFF.prog = 0;
    ui.barInfo(1);
    $('#progFill').style.width = '0%';
    ui.beats(-1, false);
    ui.playState('idle');
    ui.stopState(false);
    ui.repeatLabel();
    staffDraw();
  }

  var RESUME = { bar: 1 };
  function toggle() {
    if (P.on) { pause(); return; }
    whenRunning(function () {
      buildEvents();
      start(RESUME.bar || 1);
    });
  }

  /* 현재 재생 위치(마디) */
  function curBar() {
    if (!P.on || !A.ctx) return 0;
    var pb = passBeatAt(A.ctx.currentTime);
    if (pb < 0) return P.bars[0] || 1;
    var bi = Math.floor(pb / BEATS);
    if (bi >= P.bars.length) bi = P.bars.length - 1;
    return P.bars[bi] || 1;
  }


  /* ══════════ 3-2. 실제 오선 파트보 (자동 넘김) ══════════ */
  var SCORE = window.BOGEY_SCORE || { parts: {}, marks: [] };
  var ENDINGS = [{ from: 18, to: 18, n: 1 }, { from: 19, to: 19, n: 2 },
                 { from: 27, to: 27, n: 1 }, { from: 28, to: 28, n: 2 }];
  var STAFF = { geo: null, bar: 1, part: 'tpt1', prog: 0, sys: -1, W: 0, H: 0, track: null, ph: null, idx: 0 };

  function staffBuild() {
    var wrap = $('#staffWrap');
    if (!wrap || !window.BOGEY_STAFF) return;
    var W = Math.round(wrap.clientWidth), H = Math.round(wrap.clientHeight);
    var part = SCORE.parts[state.part];
    if (!W || !H || !part) return;
    if (STAFF.geo && STAFF.W === W && STAFF.H === H && STAFF.part === state.part) return;
    var geo = window.BOGEY_STAFF.layout({
      width: W, height: H, bars: part.bars, clef: part.clef, fifths: part.fifths,
      marks: SCORE.marks, dyn: SCORE.dyn,
      repeatStarts: SCORE.repeatStarts, repeatEnds: SCORE.repeatEnds,
      endings: ENDINGS
    });
    STAFF.geo = geo; STAFF.W = W; STAFF.H = H; STAFF.part = state.part; STAFF.sys = -1;
    var track = $('#staffTrack');
    track.innerHTML = geo.svg;
    track.style.height = geo.height + 'px';
    STAFF.track = track;
    STAFF.ph = track.querySelector('.ph');
    staffPlace(STAFF.bar);
  }

  /* 지금 마디가 있는 단으로 넘기고, 그 마디를 밝힌다 */
  function staffPlace(bar) {
    var geo = STAFF.geo;
    if (!geo) return;
    var g = geo.bars[bar - 1];
    if (!g) { g = geo.bars[0]; bar = 1; }
    if (!g) return;
    STAFF.bar = bar;
    STAFF.idx = bar - 1;
    if (STAFF.sys !== g.sys) {
      STAFF.sys = g.sys;
      if (STAFF.track) STAFF.track.style.transform = 'translate3d(0,' + (-g.sys * geo.sysH) + 'px,0)';
    }
    var hls = STAFF.track ? STAFF.track.querySelectorAll('.barhl') : [];
    for (var i = 0; i < hls.length; i++) {
      var on = (i === STAFF.idx);
      if (hls[i].classList.contains('on') !== on) hls[i].classList.toggle('on', on);
    }
    staffHead(g, STAFF.prog || 0);
  }

  /* 재생선 위치 (prog = 그 마디 안에서 지난 박) */
  function staffHead(g, prog) {
    var ph = STAFF.ph;
    if (!ph || !g || !g.map) return;
    var geo = STAFF.geo;
    var map = g.map, n = map.t.length;
    var x = map.x[n - 1];
    if (prog <= map.t[0]) x = map.x[0];
    else {
      for (var i = 1; i < n; i++) {
        if (prog <= map.t[i] + 1e-6) {
          var t0 = map.t[i - 1], t1 = map.t[i];
          x = map.x[i - 1] + (map.x[i] - map.x[i - 1]) * ((prog - t0) / Math.max(1e-6, t1 - t0));
          break;
        }
      }
    }
    var sp = geo.sp;
    var y1 = g.staffTop - sp * 0.75, y2 = g.staffBot + sp * 0.75;
    ph.setAttribute('x1', x.toFixed(1));
    ph.setAttribute('x2', x.toFixed(1));
    ph.setAttribute('y1', y1.toFixed(1));
    ph.setAttribute('y2', y2.toFixed(1));
  }

  function staffDraw() {
    if (!STAFF.geo) { staffBuild(); return; }
    var g = STAFF.geo.bars[STAFF.idx];
    if (!g) return;
    if (STAFF.sys !== g.sys) staffPlace(STAFF.bar);
    else staffHead(g, STAFF.prog || 0);
  }

  function staffSet(bar, part) {
    if (part && part !== STAFF.part) { STAFF.part = ''; }
    if (part && part !== state.part) state.part = part;
    if (STAFF.part !== state.part) { staffBuild(); return; }
    if (!STAFF.geo) { staffBuild(); }
    if (bar) staffPlace(bar);
    else staffDraw();
  }

  /* 창 크기·회전 */
  var staffTimer = null;
  function staffResize() {
    if (staffTimer) clearTimeout(staffTimer);
    staffTimer = setTimeout(function () {
      STAFF.geo = null; STAFF.W = 0; STAFF.H = 0;
      staffBuild();
    }, 60);
  }

  /* ══════════ 4. 화면 ══════════ */
  var ui = {
    /* 'idle'(▶) · 'playing'(⏸ 일시정지) · 'paused'(▶ 이어서 재생) */
    playState: function (mode) {
      var b = $('#playBtn');
      if (!b) return;
      var playing = mode === 'playing';
      b.classList.toggle('is-playing', playing);
      b.classList.toggle('is-paused', mode === 'paused');
      var ic = $('#playIcon');
      if (ic) {
        if (playing) ic.innerHTML = '<i class="pb"></i><i class="pb"></i>';
        else ic.textContent = '▶';
      }
      b.dataset.mode = mode;
      b.setAttribute('aria-label', playing ? '일시정지' : (mode === 'paused' ? '이어서 재생' : '재생'));
      b.setAttribute('aria-pressed', playing ? 'true' : 'false');
      b.title = b.getAttribute('aria-label');
    },
    /* ⏹ 정지 버튼: 1마디에서 멈춰 있으면 흐리게(누를 것이 없음) */
    stopState: function (enabled) {
      var b = $('#stopBtn');
      if (!b) return;
      b.disabled = !enabled;
      b.setAttribute('aria-disabled', enabled ? 'false' : 'true');
    },
    /* 반복 버튼: 1회 반복 · 2회 반복 · 3회 반복 · 계속 반복 (재생 중에도 같은 글자) */
    repeatLabel: function () {
      var el = $('#repeatNum'), btn = $('#repeatBtn');
      var n = state.repeatCount;
      var txt = n === 0 ? '계속 반복' : n + '회 반복';
      var aria = n === 0 ? '계속 반복' : '전체 반복 ' + n + '회';
      if (P.on) {
        var rd = Math.max(1, P.round + 1);
        aria += ', 지금 ' + rd + '회째';
      }
      if (el) el.textContent = txt;
      if (btn) {
        btn.classList.toggle('is-on', n !== 1);
        btn.setAttribute('aria-pressed', n !== 1 ? 'true' : 'false');
        btn.setAttribute('aria-label', aria);
        btn.title = aria;
      }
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
    summary: function () {
      var who = partInfo(state.part).kr;
      var mode = state.mode === 'mine' ? '내 파트만' : (state.mode === 'minus' ? '내 파트 빼고' : '전체');
      var t = state.tempo === 1 ? '1.0x' : (state.tempo === 0.85 ? '0.85x' : '0.75x');
      var a = $('#sumWho'), b = $('#sumMode'), c = $('#sumTempo');
      if (a) a.textContent = who;
      if (b) b.textContent = mode;
      if (c) c.textContent = t;
      /* 가로 모드에서는 설정 알약이 좁아 듣기 모드를 악보 머리줄에 보여 준다 */
      var nm = $('#nowMode');
      if (nm) nm.textContent = mode;
    },
    part: function () {
      $$('#partRow .part').forEach(function (el) {
        el.classList.toggle('is-on', el.dataset.part === state.part);
      });
      $('#nowPart').textContent = partInfo(state.part).kr;
      ui.summary();
      staffSet(null, state.part);
    },
    mode: function () {
      $$('#modeRow .mode').forEach(function (el) {
        el.classList.toggle('is-on', el.dataset.mode === state.mode);
        el.setAttribute('aria-pressed', el.dataset.mode === state.mode);
      });
      ui.summary();
    },
    tempo: function () {
      $$('#tempoRow .tempo').forEach(function (el) {
        el.classList.toggle('is-on', parseFloat(el.dataset.tempo) === state.tempo);
      });
      ui.summary();
    },
    toggles: function () {
      ui.repeatLabel();
      setTg('#metroBtn', state.metro);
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
        closeSheet();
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
        halt();
        RESUME.bar = m.bar; P.resumeBar = m.bar;
        buildEvents();
        STAFF.prog = 0;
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
      closeSheet();
    });
  });

  /* 빠르기 */
  $$('#tempoRow .tempo').forEach(function (el) {
    el.addEventListener('click', function () {
      var next = parseFloat(el.dataset.tempo);
      var wasOn = P.on, at = curBar(), rd = P.round;
      state.tempo = next; ui.tempo(); persist();
      if (wasOn) {
        halt();
        whenRunning(function () {
          buildEvents();
          var remain = state.repeatCount === 0 ? 0 : Math.max(1, state.repeatCount - rd);
          start(at || 1, remain);
        });
      }
      closeSheet();
    });
  });

  /* 전체 연습 반복 횟수: 1회 → 2회 → 3회 → 계속 → 1회 */
  $('#repeatBtn').addEventListener('click', function () {
    var order = [1, 2, 3, 0];
    var i = order.indexOf(state.repeatCount);
    state.repeatCount = order[(i + 1) % order.length];
    persist();
    if (P.on) {
      var bd = beatDur();
      P.rounds = state.repeatCount === 0 ? Infinity : state.repeatCount;
      if (P.rounds === Infinity) {
        P.stopAt = Infinity;
      } else {
        // 지금 회차를 포함해 남은 횟수로 다시 계산한다(이미 지난 회차는 세지 않음)
        var remain = Math.max(1, P.rounds - P.round);
        P.stopAt = P.segStart + (P.passLen - P.segFrom) * bd + (remain - 1) * P.passLen * bd;
      }
      P.endT = P.stopAt;
    }
    ui.toggles();
  });
  $('#metroBtn').addEventListener('click', function () {
    state.metro = !state.metro; ui.toggles(); persist();
    if (P.on) {
      var at = curBar(), rd = P.round; halt();
      whenRunning(function () {
        buildEvents();
        var remain = state.repeatCount === 0 ? 0 : Math.max(1, state.repeatCount - rd);
        start(at || 1, remain);
      });
    }
  });

  /* 재생(▶)/일시정지(⏸) 버튼 */
  $('#playBtn').addEventListener('click', function () {
    beginAudio(); warmAudio();
    toggle();
  });

  /* 정지(⏹ 처음으로) 버튼 */
  $('#stopBtn').addEventListener('click', function () {
    if (!P.on && (RESUME.bar || 1) <= 1) return;
    stopHard();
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

  /* 설정 시트 */
  var SHEET = $('#setSheet');
  function openSheet() {
    if (!SHEET) return;
    SHEET.hidden = false;
    ui.summary();
  }
  function closeSheet() {
    if (!SHEET || SHEET.hidden) return;
    setTimeout(function () { SHEET.hidden = true; staffResize(); }, 90);
  }
  if ($('#sumPill')) $('#sumPill').addEventListener('click', openSheet);
  if ($('#setClose')) $('#setClose').addEventListener('click', function () { SHEET.hidden = true; staffResize(); });
  if ($('#setDone')) $('#setDone').addEventListener('click', function () { SHEET.hidden = true; staffResize(); });
  if ($('#setBg')) $('#setBg').addEventListener('click', function () { SHEET.hidden = true; staffResize(); });

  /* 탭 */
  $$('.tab').forEach(function (t) {
    t.addEventListener('click', function () {
      state.tab = t.dataset.tab;
      $$('.tab').forEach(function (x) { x.classList.toggle('is-on', x === t); });
      ['practice', 'mix', 'score'].forEach(function (k) {
        var el = $('#tab-' + k);
        if (el) el.hidden = (k !== state.tab);
      });
      /* 가로 모드에서 악보·음량 판이 화면 전체를 쓰도록 — :has()를 못 쓰는 브라우저도 있으니
         같은 뜻의 class를 앱에 붙여 둔다(styles.css 의 .app.is-pane-tab) */
      $('#app').classList.toggle('is-pane-tab', state.tab !== 'practice');
      if (state.tab === 'score') {
        var cb = curBar();
        if (P.on && cb) { setPage(pageOf(cb), true); ui.scoreNow(cb); }
        else setPage(state.page, false);
        scoreTop();
      }
    });
  });

  /* 총보 */
  /* 가로로 아주 짧은 화면(≈385×162)에서는 악보창이 쪽 전체의 1/5밖에 안 된다 —
     그대로 두면 쪽 맨 위의 제목·여백만 보이고 음표가 화면 밖에 있다. 악보 그림에서
     오선(가로로 긴 검은 줄)이 처음 나오는 높이를 찾아, 한 쪽이 악보창에 거의 다
     들어오지 않을 때만 그 자리로 내려 첫 단부터 보이게 한다. */
  var inkTop = {};
  function firstStaffRatio(img, n, cb) {
    if (inkTop[n] != null) { cb(inkTop[n]); return; }
    if (!img.naturalWidth) { cb(0); return; }
    try {
      var W = 300, H = Math.max(1, Math.round(W * img.naturalHeight / img.naturalWidth));
      var cv = document.createElement('canvas'); cv.width = W; cv.height = H;
      var cx = cv.getContext('2d');
      cx.drawImage(img, 0, 0, W, H);
      var d = cx.getImageData(0, 0, W, H).data, y, x, dark, i;
      for (y = 0; y < H; y++) {
        dark = 0;
        for (x = 0; x < W; x++) {
          i = (y * W + x) * 4;
          if ((d[i] + d[i + 1] + d[i + 2]) / 3 < 210) dark++;
        }
        if (dark > W * 0.5) { inkTop[n] = y / H; cb(inkTop[n]); return; }
      }
    } catch (e) {}
    inkTop[n] = 0; cb(0);
  }
  function scoreTop() {
    var sv = $('#scoreView'), img = $('#scoreImg');
    if (!sv || !img || !sv.clientHeight) return;
    if (!img.complete || !img.naturalWidth) {
      img.addEventListener('load', function () { scoreTop(); }, { once: true });
      return;
    }
    if (!img.clientHeight) return;
    if (sv.clientHeight >= img.clientHeight * 0.6) return;  /* 쪽이 다 들어오면 그대로 둔다 */
    sv.scrollTop = 0;
    firstStaffRatio(img, state.page, function (r) {
      if (r) sv.scrollTop = Math.max(0, Math.round(r * img.clientHeight) - 2);
    });
  }
  function setPage(n, follow) {
    n = Math.max(1, Math.min(D.pages.length, n));
    var changed = n !== state.page;
    state.page = n;
    var img = $('#scoreImg'), sv = $('#scoreView');
    if (changed || !img.getAttribute('src')) {
      img.src = 'score/page-' + n + '.png';
      img.alt = '보기 대령 행진곡 총보 ' + n + '쪽';
      /* 쪽을 넘기면 늘 그 쪽 첫 단부터 보이게 — 앞 쪽에서 내려 둔 스크롤이 남지 않게 */
      if (sv) sv.scrollTop = 0;
      if (img.complete && img.naturalWidth) scoreTop();
      else img.addEventListener('load', function () { scoreTop(); }, { once: true });
    }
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
    var lab = $('#zoomBtn .zm-lb');
    var txt = state.zoom ? '원래 크기' : '크게 보기';
    if (lab) lab.textContent = ' ' + txt; else $('#zoomBtn').textContent = '🔍 ' + txt;
    $('#zoomBtn').setAttribute('aria-label', txt);
  });

  /* ══════════ 5. 표지 → 앱 ══════════ */
  $('#startBtn').addEventListener('click', function () {
    ensureAudio(); beginAudio(); warmAudio();
    var cover = $('#cover');
    cover.classList.add('is-out');
    $('#app').hidden = false;
    buildEvents();
    ui.part(); ui.mode(); ui.tempo(); ui.toggles(); ui.summary();
    ui.barInfo(1);
    staffBuild();
    setTimeout(function () { cover.style.display = 'none'; staffResize(); }, 460);
  });

  /* ══════════ 6. 표시 루프 ══════════ */
  function raf() {
    if (P.on && A.ctx) {
      var bd = beatDur();
      var now = A.ctx.currentTime;
      if (now < P.startT) {
        // 예비 박
        var countIdx = Math.floor((now - P.countStart) / bd);
        var cnt = 4 - Math.max(0, Math.min(3, countIdx));
        ui.beats(-1, false);
        $('#markTag').textContent = '예비';
        $('#barNum').textContent = (cnt > 0 ? cnt : 1);
        $('#barText').textContent = '예비 박 · ' + (P.bars[0] || 1) + '마디부터';
        if (countIdx >= 4) { $('#barText').textContent = fmtBar(P.bars[0] || 1); $('#barNum').textContent = P.bars[0] || 1; }
      } else {
        var pb = passBeatAt(now);              // 한 바퀴(66마디) 기준 박
        if (pb < 0) pb = 0;
        var bi = Math.floor(pb / BEATS);
        var bar = P.bars[Math.min(bi, P.bars.length - 1)] || 1;
        var beat = Math.floor(pb % BEATS + 0.0001);
        var rd = Math.max(0, roundAt(now));
        if (rd !== P.roundShown) { P.roundShown = rd; ui.repeatLabel(); }
        if (bar !== P.lastBar) { P.lastBar = bar; ui.barInfo(bar); }
        ui.beats(beat, beat === 0);
        STAFF.prog = pb % BEATS;
        $('#progFill').style.width =
          Math.min(100, (pb / Math.max(1, P.passLen)) * 100) + '%';
        staffDraw();
      }
    }
    requestAnimationFrame(raf);
  }
  requestAnimationFrame(raf);

  /* 첫 화면 상태 */
  ui.part(); ui.mode(); ui.tempo(); ui.toggles(); ui.summary(); ui.barInfo(1);
  ui.playState('idle'); ui.stopState(false);
  setPage(1, false);

  /* 화면 스크롤 잠금 (연습·표지) — 스크롤이 되어야 하는 곳만 예외로 둔다.
     v18: 설정 시트(.sheet-card)를 예외에 넣지 않아 가로 162px에서 설정 창을
     손가락으로 밀어 내릴 수 없었다(내용이 잘린 채 멈춤). */
  document.addEventListener('touchmove', function (e) {
    var sc = e.target.closest ? e.target.closest('.score-view, .pane-mix, .sheet-card, .cover') : null;
    if (!sc) e.preventDefault();
  }, { passive: false });

  window.addEventListener('pagehide', function () { if (P.on) halt(); });
  window.addEventListener('resize', function () { staffResize(); });
  staffBuild();

  /* ══════════ 7. 검수용 훅 (화면 영향 없음) ══════════ */
/* 테스트용 훅(개발 검수용, 화면에는 영향 없음) */
window.__bogey = {
  state: state, A: A, P: P,
  start: start, stop: stopHard, pause: pause, halt: halt, buildEvents: buildEvents, formBars: formBars,
  toggle: toggle, resumeBar: function () { return RESUME.bar; },
  beatDur: beatDur, targetGain: targetGain, curBar: curBar, markOf: markOf, pageOf: pageOf,
  roundAt: roundAt, passBeatAt: passBeatAt, repeatLabel: ui.repeatLabel,
  voice: voice, applyMix: applyMix, INST: INST,
  openSheet: openSheet, closeSheet: closeSheet,
  /* 파트보(오선) 검수용 */
  scoreData: SCORE,
  staff: STAFF,
  staffPlace: staffPlace,
  score: function () {
    var g = STAFF.geo;
    var track = STAFF.track;
    var onIdx = -1, nbars = 0;
    if (track) {
      var hls = track.querySelectorAll('.barhl');
      nbars = hls.length;
      for (var i = 0; i < hls.length; i++) if (hls[i].classList.contains('on')) { onIdx = i; break; }
    }
    return {
      part: state.part,
      bar: STAFF.bar,
      sys: STAFF.sys,
      idx: STAFF.idx,
      onIndex: onIdx,
      barsInTrack: nbars,
      transform: track ? (track.style.transform || '') : '',
      sp: g ? g.sp : 0,
      sysH: g ? g.sysH : 0,
      bps: g ? g.bps : 0,
      systems: g ? g.systems : 0,
      clef: g ? g.clef : null,
      fifths: g ? g.fifths : 0,
      playhead: STAFF.ph ? [+STAFF.ph.getAttribute('x1'), +STAFF.ph.getAttribute('y1'), +STAFF.ph.getAttribute('y2')] : null,
      svgClefs: track ? track.querySelectorAll('.clef').length : 0,
      svgKeyAcc: track ? track.querySelectorAll('.keyacc').length : 0,
      svgNotes: track ? track.querySelectorAll('.nh').length : 0,
      svgRests: track ? track.querySelectorAll('.rest').length : 0,
      svgStems: track ? track.querySelectorAll('.stem').length : 0,
      svgBeams: track ? track.querySelectorAll('.beam').length : 0,
      svgMarks: track ? track.querySelectorAll('.mark').length : 0,
      svgEndings: track ? track.querySelectorAll('.ending').length : 0,
      svgRepeat: track ? track.querySelectorAll('.bl').length : 0
    };
  },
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