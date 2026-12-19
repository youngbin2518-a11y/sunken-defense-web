/* =========================================================================
   save.js — 개인 진행 상태를 브라우저(localStorage)에 저장/복원
   스테이지 전환 · 건설/판매/업글 · 주기적 · pagehide/visibilitychange 마다 저장.
   ========================================================================= */
'use strict';

const Save = (() => {
  const KEY = 'sd_solo_v13';  // v13: 4종족/분류(저그·프로토스·테란 보병·테란 기계) × 공격력·방어력 8종 업그레이드 — 구 v12 세이브는 새 판으로 안전 리셋(최고 기록 유지)
  const BEST = 'sd_best_v5';  // 최고 기록 키는 유지 — 개편 후에도 역대 최고 기록을 보존한다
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
    return s ? Math.max(1, Math.min(23, s.stage)) : 0;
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
    const stage = Math.max(1, Math.min(23, G.stage || 1));
    // 유닛 1기 = 2×2 슬롯 — 저장은 슬롯 앵커(짝수 정렬 좌표, ax = round(x)-1)
    const units = (me.units || []).map(u => [u.key, Math.round(u.x) - 1, Math.round(u.y) - 1, Math.round((u.hp == null ? 1 : u.hp) * 100) / 100]);
    const u = me.up || {};
    return {
      v: 13, stage: Math.min(23, stage),
      best: Math.max(me.bw || 0, G.stage || 0),
      lives: Math.max(1, Math.round(me.l || 1)), minerals: me.m, civ: 0,
      zerg_atk: u.zerg_atk || 0, zerg_def: u.zerg_def || 0,
      protoss_atk: u.protoss_atk || 0, protoss_def: u.protoss_def || 0,
      terran_bio_atk: u.terran_bio_atk || 0, terran_bio_def: u.terran_bio_def || 0,
      terran_mech_atk: u.terran_mech_atk || 0, terran_mech_def: u.terran_mech_def || 0,
      speed: me.sp || 1, kills: me.k, tickets: me.tk || 0,
      picks: (me.pk || [-1, -1, -1, -1]).slice(),
      nick: me.n, color: me.c,
      units, ts: Date.now(),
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
