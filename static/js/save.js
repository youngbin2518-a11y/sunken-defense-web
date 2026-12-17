/* =========================================================================
   save.js — 개인 진행 상태를 브라우저(localStorage)에 저장/복원
   스테이지 전환 · 건설/판매/업글 · 주기적 · pagehide/visibilitychange 마다 저장.
   ========================================================================= */
'use strict';

const Save = (() => {
  const KEY = 'sd_solo_v2';
  const BEST = 'sd_best_v2';
  let lastWrite = 0;
  let pending = null;

  function read() {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) return null;
      const s = JSON.parse(raw);
      if (!s || typeof s.stage !== 'number' || s.stage < 1) return null;
      return s;
    } catch (e) { return null; }
  }

  function stage() {
    const s = read();
    return s ? Math.max(1, Math.min(30, s.stage)) : 0;
  }

  function best() {
    const s = read();
    const b = parseInt(localStorage.getItem(BEST) || '0', 10) || 0;
    return Math.max(b, s ? (s.best || 0) : 0);
  }

  function setBest(v) {
    const b = Math.max(best(), v | 0);
    try { localStorage.setItem(BEST, String(b)); } catch (e) { }
    return b;
  }

  /** 현재 게임 상태 → 세이브 객체 (없으면 null) */
  function snapshot(G) {
    const me = G && G.me;
    if (!me || !me.st) return null;
    const stage = Math.max(1, Math.min(30, G.stage || 1));
    const towers = Object.values(me.towers || {}).map(t => {
      const key = ['sunken', 'greater', 'king', 'cannon', 'tank', 'lurker', 'detector'][t.type] || 'sunken';
      return [key, Math.floor(t.x), Math.floor(t.y)];
    });
    const units = (me.units || []).map(u => [u.key, Math.floor(u.x), Math.floor(u.y)]);
    return {
      v: 2, stage: Math.min(30, stage),
      best: Math.max(me.bw || 0, G.stage || 0),
      lives: me.l, minerals: me.m, gas: me.g, civ: me.civ || 0,
      weapon: me.wp, adrenal: me.ad, kills: me.k,
      nick: me.n, race: me.r, color: me.c,
      towers, units, ts: Date.now(),
    };
  }

  function write(G, force) {
    const now = Date.now();
    if (!force && now - lastWrite < 2500) return;
    const s = snapshot(G);
    if (!s) return;
    pending = s;
    lastWrite = now;
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { }
  }

  function clear() {
    try { localStorage.removeItem(KEY); } catch (e) { }
    pending = null;
  }

  function flush() {
    if (pending) {
      try { localStorage.setItem(KEY, JSON.stringify(pending)); } catch (e) { }
    }
  }

  /** 서버 백업(선택) — 실패해도 로컬 세이브가 원본이다 */
  function backup(token) {
    const s = read();
    if (!s) return;
    try {
      fetch('/api/solo/save', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, save: s }),
        keepalive: true,
      }).catch(() => { });
    } catch (e) { }
  }

  function init(G) {
    window.addEventListener('pagehide', () => { write(G, true); flush(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden) { write(G, true); flush(); } });
    window.addEventListener('beforeunload', () => { write(G, true); flush(); });
    setInterval(() => { if (G && G.phase === 'play') write(G, false); }, 4000);
  }

  return { read, stage, best, setBest, snapshot, write, clear, init, backup };
})();
