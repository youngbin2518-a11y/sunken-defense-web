/* =========================================================================
   audio.js — Web Audio API 로 만드는 스타1 감성 효과음
   ========================================================================= */
'use strict';

const SFX = (() => {
  let ac = null, master = null, muted = localStorage.getItem('sd_muted') === '1';
  let noiseBuf = null;
  const last = {};
  let playUnitRef = () => { };

  // ---- 스타1 감성 우주 전장 루프 BGM (Web Audio 신디사이저 · 외부 음원 없음) ----
  let bgmOn = localStorage.getItem('sd_bgm') !== '0';
  let bgmBus = null, bgmTimer = null, bgmStep = 0, bgmNext = 0;
  const BGM_VOL = 0.14;                 // BGM 버스 볼륨 — 효과음과 겹쳐도 시끄럽지 않게 0.16 이하
  const BGM_BPM = 96;
  const BGM_STEP = 60 / BGM_BPM / 4;    // 16분음표 간격(초)
  const BGM_ROOTS = [38, 34, 41, 36];   // Dm – Bb – F – C (MIDI) — 묵직한 테란/우주 전장 4마디 루프
  const BGM_ARP = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2];
  const BGM_SCALE = [0, 3, 7, 12];      // 단조 아르페지오 (근음 · 단3도 · 5도 · 옥타브)
  const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);

  function applyBgmGain() {
    if (!bgmBus || !ac) return;
    const v = (muted || !bgmOn) ? 0 : BGM_VOL;
    try { bgmBus.gain.setTargetAtTime(v, ac.currentTime, 0.05); }
    catch (e) { bgmBus.gain.value = v; }
  }

  function btone(freq, dur, type, gain, when, slideTo, att) {
    if (!ac || !bgmBus) return;
    const t0 = when != null ? when : ac.currentTime;
    const o = ac.createOscillator(), g = ac.createGain();
    o.type = type || 'sawtooth';
    o.frequency.setValueAtTime(Math.max(20, freq), t0);
    if (slideTo) o.frequency.exponentialRampToValueAtTime(Math.max(20, slideTo), t0 + dur);
    const a = Math.min(att != null ? att : 0.015, dur * 0.4);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0002, gain), t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g); g.connect(bgmBus);
    o.start(t0); o.stop(t0 + dur + 0.03);
  }

  function bnoise(dur, filterType, freq, gain, when, q) {
    if (!ac || !bgmBus || !noiseBuf) return;
    const t0 = when != null ? when : ac.currentTime;
    const s = ac.createBufferSource(); s.buffer = noiseBuf;
    const f = ac.createBiquadFilter(); f.type = filterType || 'highpass';
    f.frequency.setValueAtTime(freq || 6000, t0); f.Q.value = q || 0.8;
    const g = ac.createGain();
    g.gain.setValueAtTime(gain, t0);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    s.connect(f); f.connect(g); g.connect(bgmBus);
    s.start(t0); s.stop(t0 + dur + 0.03);
  }

  function bgmSchedule(step, t0) {
    const bar = Math.floor(step / 16) % 4;
    const s = ((step % 16) + 16) % 16;
    const root = BGM_ROOTS[bar];
    // 1) 묵직한 신스 베이스 — 8분음표 펄스 + 간간이 옥타브 튕김
    if (s % 2 === 0) {
      const oct = (s === 6 || s === 14) ? 12 : 0;
      const fb = mtof(root + 12 + oct);
      btone(fb, BGM_STEP * 1.85, 'sawtooth', 0.30, t0, fb * 0.985);
      btone(fb / 2, BGM_STEP * 1.9, 'triangle', 0.30, t0);
    }
    // 2) 아르페지오/리드 — 16분음표 우주 전장 테마
    if (s % 2 === 0 || s === 7 || s === 13) {
      const fi = mtof(root + 24 + BGM_SCALE[BGM_ARP[s]]);
      btone(fi, BGM_STEP * 1.5, 'square', 0.085, t0);
      btone(fi * 1.006, BGM_STEP * 1.5, 'triangle', 0.075, t0 + 0.008);
    }
    // 3) 깔끔한 리듬 펄스 — 네 박 킥 + 오프비트 하이햇/스네어
    if (s % 4 === 0) btone(118, 0.16, 'sine', 0.42, t0, 42);
    if (s % 4 === 2) bnoise(0.045, 'highpass', 6800, 0.14, t0, 0.7);
    if (s === 4 || s === 12) bnoise(0.10, 'bandpass', 1900, 0.16, t0, 0.9);
    // 4) 마디 시작 패드 — 낮게 깔리는 단조 화음 (아주 옅게)
    if (s === 0) {
      btone(mtof(root + 24), BGM_STEP * 15, 'triangle', 0.05, t0, null, 0.5);
      btone(mtof(root + 31), BGM_STEP * 15, 'sine', 0.04, t0, null, 0.5);
    }
  }

  function bgmPump() {
    if (!ac || !bgmTimer) return;
    try {
      if (ac.state === 'suspended') ac.resume();
      const horizon = ac.currentTime + 0.30;
      let guard = 0;
      while (bgmNext < horizon && guard++ < 8) {
        bgmSchedule(bgmStep, bgmNext);
        bgmStep++;
        bgmNext += BGM_STEP;
      }
    } catch (e) { }
  }

  function startBgm() {
    if (!ac || !bgmBus || bgmTimer) return;
    bgmNext = ac.currentTime + 0.08;
    bgmTimer = setInterval(bgmPump, 90);
    bgmPump();
  }

  function stopBgm() {
    if (bgmTimer) { clearInterval(bgmTimer); bgmTimer = null; }
  }

  function setBgm(on) {
    bgmOn = !!on;
    try { localStorage.setItem('sd_bgm', bgmOn ? '1' : '0'); } catch (e) { }
    if (bgmOn) {
      if (ensure()) { applyBgmGain(); startBgm(); }
    } else {
      applyBgmGain();
      stopBgm();
    }
    return bgmOn;
  }

  function toggleBgm() { return setBgm(!bgmOn); }

  function bgmStatus() {
    return {
      on: bgmOn, playing: !!bgmTimer, muted: muted,
      level: (bgmBus && ac) ? bgmBus.gain.value : 0, vol: BGM_VOL,
      step: bgmStep, bpm: BGM_BPM, ctx: ac ? ac.state : 'none', hasCtx: !!ac,
    };
  }
  const MININT = {
    scan: 0.15,
    hit: 0.045, die: 0.06, cannon: 0.05, tank: 0.09, spine: 0.07,
    tentacle: 0.05, leak: 0.35, err: 0.25, chat: 0.12, build: 0.05, coin: 0.05,
  };

  function ensure() {
    if (ac) { if (ac.state === 'suspended') ac.resume(); return true; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    ac = new AC();
    master = ac.createGain();
    master.gain.value = muted ? 0 : 0.32;
    master.connect(ac.destination);
    // 노이즈 버퍼
    const len = ac.sampleRate * 1.2;
    noiseBuf = ac.createBuffer(1, len, ac.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    // 배경음악 버스 (효과음 master 와 별도 버스 · 볼륨 0.16 이하)
    bgmBus = ac.createGain();
    bgmBus.gain.value = 0;
    bgmBus.connect(ac.destination);
    applyBgmGain();
    if (bgmOn) startBgm();
    return true;
  }

  function can(name) {
    const now = ac ? ac.currentTime : 0;
    const gap = MININT[name] || 0.02;
    if (last[name] && now - last[name] < gap) return false;
    last[name] = now;
    return true;
  }

  function tone(freq, dur, type = 'sine', gain = 0.3, slideTo = null, delay = 0) {
    const t0 = ac.currentTime + delay;
    const o = ac.createOscillator(), g = ac.createGain();
    o.type = type; o.frequency.setValueAtTime(freq, t0);
    if (slideTo) o.frequency.exponentialRampToValueAtTime(Math.max(20, slideTo), t0 + dur);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(gain, t0 + Math.min(0.02, dur * 0.3));
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g); g.connect(master);
    o.start(t0); o.stop(t0 + dur + 0.02);
  }

  function noise(dur, filterType, freq, gain = 0.3, q = 1, delay = 0, slideTo = null) {
    const t0 = ac.currentTime + delay;
    const s = ac.createBufferSource(); s.buffer = noiseBuf;
    const f = ac.createBiquadFilter(); f.type = filterType; f.frequency.setValueAtTime(freq, t0); f.Q.value = q;
    if (slideTo) f.frequency.exponentialRampToValueAtTime(slideTo, t0 + dur);
    const g = ac.createGain();
    g.gain.setValueAtTime(gain, t0);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    s.connect(f); f.connect(g); g.connect(master);
    s.start(t0); s.stop(t0 + dur + 0.02);
  }

  const play = (name, opt = {}) => {
    if (name === 'unit') { playUnitRef(opt.key); return; }
    if (muted || !ensure() || !can(name)) return;
    const v = opt.v != null ? opt.v : 1;
    switch (name) {
      case 'build':
        noise(0.16, 'lowpass', 520, 0.5 * v, 1); tone(90, 0.16, 'sine', 0.35 * v, 55); break;
      case 'upgrade':
        [0, 0.07, 0.14].forEach((d, i) => tone(420 + i * 180, 0.16, 'triangle', 0.22, 620 + i * 220, d)); break;
      case 'sell':
      case 'coin':
        tone(1180, 0.07, 'square', 0.15); tone(1560, 0.09, 'square', 0.12, 1320, 0.05); break;
      case 'tentacle':
        noise(0.1, 'bandpass', 900, 0.22 * v, 2.2); break;
      case 'cannon':
        tone(1450, 0.09, 'square', 0.14 * v, 480); noise(0.06, 'highpass', 1800, 0.12 * v); break;
      case 'tank':
        noise(0.34, 'lowpass', 900, 0.5 * v, 0.8, 0, 120); tone(120, 0.32, 'sine', 0.42 * v, 45); break;
      case 'spine':
        noise(0.12, 'highpass', 2400, 0.18 * v, 1, 0, 900); break;
      case 'hit':
        noise(0.06, 'bandpass', 1400, 0.13 * v, 1.6); break;
      case 'die':
        tone(420 + Math.random() * 160, 0.16, 'sawtooth', 0.12 * v, 110);
        noise(0.1, 'lowpass', 1200, 0.1 * v); break;
      case 'boss':
        noise(0.5, 'lowpass', 700, 0.45, 1, 0, 90); tone(80, 0.6, 'sawtooth', 0.3, 40); break;
      case 'leak':
        tone(180, 0.28, 'square', 0.3 * v, 70); tone(90, 0.4, 'sine', 0.3 * v, 50, 0.1);
        noise(0.3, 'lowpass', 500, 0.25 * v); break;
      case 'wave':
        [0, 0.24].forEach(d => {
          tone(300, 0.2, 'sawtooth', 0.18, 620, d);
          tone(150, 0.22, 'square', 0.12, 300, d);
        }); break;
      case 'clear':
        [523, 659, 784, 1046].forEach((f, i) => tone(f, 0.22, 'triangle', 0.2, null, i * 0.075)); break;
      case 'err':
        tone(150, 0.12, 'square', 0.18, 100); tone(110, 0.14, 'square', 0.14, 80, 0.1); break;
      case 'chat':
        tone(880, 0.06, 'sine', 0.12, 1180); break;
      case 'gamble':
        for (let i = 0; i < 6; i++) noise(0.05, 'highpass', 2000, 0.16, 1, i * 0.07);
        break;
      case 'jackpot':
        [0, 0.1, 0.2, 0.3].forEach((d, i) => tone(660 + i * 220, 0.18, 'triangle', 0.24, null, d));
        break;
      case 'win':
        [523, 659, 784, 1046, 1318].forEach((f, i) => tone(f, 0.4, 'triangle', 0.22, null, i * 0.13));
        break;
      case 'lose':
        [392, 330, 262, 196].forEach((f, i) => tone(f, 0.45, 'sawtooth', 0.16, f * 0.8, i * 0.16)); break;
      case 'start':
        [220, 330, 440].forEach((f, i) => tone(f, 0.25, 'square', 0.16, null, i * 0.09));
        noise(0.3, 'lowpass', 800, 0.2, 1, 0.25); break;
      case 'scan':
        tone(520, 0.5, 'sine', 0.16, 1760);
        tone(880, 0.35, 'triangle', 0.10, 2200, 0.12);
        noise(0.4, 'bandpass', 2400, 0.08, 3, 0, 5200); break;
    }
  };

  // ---- 유닛별 응답음 (종족·역할별로 구별되는 스타1 감성 신디 톤) ----
  const UNIT_VOICE = {
    zergling:    { f: [520, 760], t: 'sawtooth', d: 0.11 },
    hydralisk:   { f: [360, 620], t: 'sawtooth', d: 0.15 },
    mutalisk:    { f: [440, 880], t: 'triangle', d: 0.17 },
    guardian:    { f: [220, 170], t: 'sawtooth', d: 0.26 },
    torrasque:   { f: [140, 90], t: 'sawtooth', d: 0.34 },
    kerrigan:    { f: [660, 1320], t: 'triangle', d: 0.30, chord: true },
    lurker:      { f: [300, 240], t: 'square', d: 0.16 },
    marine:      { f: [520, 520], t: 'square', d: 0.10 },
    firebat:     { f: [300, 190], t: 'sawtooth', d: 0.20 },
    vulture:     { f: [880, 1250], t: 'square', d: 0.08 },
    goliath:     { f: [260, 200], t: 'square', d: 0.20 },
    tank:        { f: [180, 120], t: 'sawtooth', d: 0.26 },
    ghost:       { f: [700, 500], t: 'sine', d: 0.16 },
    rayner:      { f: [560, 840], t: 'square', d: 0.24, chord: true },
    battlecruiser: { f: [150, 110], t: 'sawtooth', d: 0.40, chord: true },
    zealot:      { f: [620, 930], t: 'triangle', d: 0.14 },
    dragoon:     { f: [420, 300], t: 'triangle', d: 0.20 },
    hightemplar: { f: [780, 1170], t: 'sine', d: 0.26, chord: true },
    darktemplar: { f: [240, 480], t: 'sine', d: 0.22 },
    archon:      { f: [520, 1040], t: 'triangle', d: 0.28, chord: true },
    reaver:      { f: [200, 140], t: 'triangle', d: 0.26 },
  };
  let lastSay = 0;
  function unitName(key) {
    try {
      const H = window.HUD && HUD.SHOP_INFO ? HUD.SHOP_INFO.find(q => q.key === key) : null;
      return H ? H.name : '';
    } catch (e) { return ''; }
  }
  function say(text, opt = {}) {
    if (muted || !text) return;
    if (typeof window === 'undefined' || !window.speechSynthesis) return;
    const now = performance.now();
    if (now - lastSay < (opt.gap != null ? opt.gap : 550)) return;
    lastSay = now;
    try {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = 'ko-KR';
      u.rate = opt.rate || 1.18;
      u.pitch = opt.pitch || 1.0;
      u.volume = 0.85;
      const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
      const ko = voices.find(v => /ko/i.test(v.lang));
      if (ko) u.voice = ko;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    } catch (e) { }
  }
  function playUnit(key) {
    if (muted || !ensure()) return;
    const V = UNIT_VOICE[key] || { f: [520, 660], t: 'triangle', d: 0.14 };
    const now = ac.currentTime;
    if (last['unit_' + key] && now - last['unit_' + key] < 0.07) return;
    last['unit_' + key] = now;
    tone(V.f[0], V.d, V.t, 0.2, V.f[1]);
    if (V.chord) tone(V.f[0] * 1.5, V.d * 1.1, V.t, 0.13, V.f[1] * 1.5, 0.03);
    noise(0.05, 'bandpass', 1600, 0.08, 2);
    const nm = unitName(key);
    if (nm) say(nm, { gap: 700 });
  }
  playUnitRef = playUnit;

  function setMuted(m) {
    muted = !!m;
    localStorage.setItem('sd_muted', muted ? '1' : '0');
    if (master) master.gain.value = muted ? 0 : 0.32;
    applyBgmGain();
    if (muted && window.speechSynthesis) { try { window.speechSynthesis.cancel(); } catch (e) { } }
  }
  function toggle() { setMuted(!muted); return muted; }

  return { play, playUnit, say, toggle, setMuted, muted: () => muted, ensure,
           toggleBgm, setBgm, bgm: () => bgmOn, bgmStatus, BGM_VOL };
})();
