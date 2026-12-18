/* =========================================================================
   main.js — 상태 관리 / 네트워크 / 입력 / 메인 루프 (XY 성큰디펜스)
   ========================================================================= */
'use strict';

const SPAWN_TILE = [0, 2], EXIT_TILE = [14, 12];
const MAP_GX = 28, MAP_GY = 24;

const G = {
  me: null,
  phase: 'lobby',
  stage: 1,
  prep: 0,
  waveActive: 0,
  stageName: '',
  path: null,
  pathv: -1,
  buildMode: null,
  sel: null,
  lastEv: 0,
  buildable: null,
  walkable: null,
  lay: null,
  online: [],
  rdy: 0,
  auto: 0,
  scanT: 0,
  myTowersAt: new Set(),
  myUnitsAt: new Set(),
  lb: [],
  ann: [],
  pendingSave: null,
  joinedOnce: false,

  doCommand(c) {
    const me = G.me;
    const alive = me && me.al && G.phase === 'play';
    if (c.k === 'build') {
      if (!alive) { HUD.toast('게임이 진행 중일 때 건설할 수 있습니다', 'warn'); return; }
      const info = HUD.TOWER_INFO[c.type];
      const disc = me && ((me.r === 'zerg' && c.key === 'sunken') || (me.r === 'terran' && c.key === 'tank') || (me.r === 'protoss' && c.key === 'cannon'));
      const m = Math.round(info.cost[0] * (disc ? 0.9 : 1)), g = info.cost[1];
      if (me.m < m || me.g < g) { HUD.toast('자원이 부족합니다', 'warn'); SFX.play('err'); return; }
      G.buildMode = { kind: 'tower', key: c.key, type: c.type, range: info.detect || info.range, name: info.name, cost: [m, g] };
      G.sel = null;
      HUD.hint(`${info.name} — 지을 타일을 선택하세요 (입구→출구 길이 막히면 안 됩니다)`, false);
      SFX.play('chat');
      return;
    }
    if (c.k === 'summon') {
      if (!alive) { HUD.toast('게임 중에만 구매할 수 있습니다', 'warn'); return; }
      const s = HUD.SHOP_INFO.find(q => q.key === c.key);
      if (!s) return;
      if (me.m < s.cost[0] || me.g < s.cost[1]) { HUD.toast('자원이 부족합니다', 'warn'); SFX.play('err'); return; }
      G.buildMode = { kind: 'unit', key: c.key, name: s.name, range: s.range, cost: s.cost, desc: s.desc };
      G.sel = null;
      HUD.hint(`${s.name} (${s.cost[0]} 미네랄${s.cost[1] ? ' + ' + s.cost[1] + ' 가스' : ''}) — 빈 타일을 선택하세요`, false);
      SFX.play('unit', { key: c.key });
      return;
    }
    if (c.k === 'lotto') {
      if (!alive) { HUD.toast('게임 중에만 복권을 긁을 수 있습니다', 'warn'); return; }
      Net.send({ t: 'lotto', kind: c.kind });
      SFX.play('gamble');
      return;
    }
    if (c.k === 'gacha') {
      if (!alive) { HUD.toast('게임 중에만 뽑을 수 있습니다', 'warn'); return; }
      Net.send({ t: 'gacha', kind: c.kind || 'unit' });
      SFX.play('gamble');
      return;
    }
    if (c.k === 'scan') {
      if (!alive) { HUD.toast('게임 중에만 사용할 수 있습니다', 'warn'); return; }
      Net.send({ t: 'scan' });
      return;
    }
    if (c.k === 'start') {
      if (!alive || G.waveActive) return;
      Net.send({ t: 'start' });
      SFX.play('start');
      return;
    }
    if (c.k === 'auto') {
      Net.send({ t: 'auto', on: G.auto ? 0 : 1 });
      return;
    }
    if (!alive) { HUD.toast('게임이 진행 중일 때만 사용할 수 있습니다', 'warn'); return; }
    if (c.k === 'upgrade') {
      if (!G.sel || G.sel.kind !== 'tower') { HUD.toast('성큰을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      Net.send({ t: 'upgrade', id: G.sel.id });
      return;
    }
    if (c.k === 'sell') {
      if (!G.sel) { HUD.toast('대상을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      Net.send({ t: 'sell', id: G.sel.kind === 'unit' ? -G.sel.id : G.sel.id });
      G.sel = null;
      return;
    }
    if (c.k === 'up') { Net.send({ t: 'up', kind: c.kind }); return; }
    if (c.k === 'gamble') { Net.send({ t: 'gamble' }); SFX.play('gamble'); return; }
  },
};

// ---------------------------------------------------------------------------
// 스냅샷
// ---------------------------------------------------------------------------
function applySnapshot(snap) {
  if (snap.map && !G.buildable) {
    G.buildable = snap.map.split('/').map(row => row.split('').map(v => v === '1'));
  }
  if (snap.walk && !G.walkable) {
    G.walkable = snap.walk.split('/').map(row => row.split('').map(v => v === '1'));
  }
  if (snap.lay && G.lay !== snap.lay) {
    G.lay = snap.lay;
    try { ART.setLayout(snap.lay.split('/')); } catch (e) { }
  }
  const prevPhase = G.phase;
  const prevStage = G.stage;
  G.phase = snap.ph === 'play' ? 'play' : snap.ph === 'over' ? 'over' : 'lobby';
  G.stage = Math.max(1, snap.stage || (snap.p && snap.p.wv) || 1);
  G.stageName = snap.sn || '';
  G.prep = snap.prep || 0;
  G.waveActive = snap.wa || 0;
  G.rdy = snap.rdy || 0;
  G.auto = snap.auto || 0;
  G.online = snap.online || [];
  G.lb = snap.lb || [];
  G.ann = snap.ann || [];
  if (snap.path && snap.pathv !== G.pathv) { G.path = snap.path; G.pathv = snap.pathv; }

  const np = snap.p;
  if (np) {
    const old = G.me || { towers: {}, units: [], monsters: [] };
    const towers = {};
    for (const tw of (np.to || [])) {
      const [id, type, x, y, kills] = tw;
      const om = old.towers[id] || {};
      towers[id] = {
        id, type, x, y, kills,
        fa: om.fa != null ? om.fa : -99,
        aim: om.aim != null ? om.aim : -1.2,
        range: HUD.TOWER_INFO[type].range,
      };
    }
    const oldUnits = new Map((old.units || []).map(u => [u.id, u]));
    const units = (np.un || []).map(u => {
      const [id, si, x, y, kills] = u;
      const ou = oldUnits.get(id) || {};
      return { id, key: SHOP_KEYS[si] || 'zergling', x, y, kills, aim: ou.aim != null ? ou.aim : -1.2,
        range: (HUD.SHOP_INFO[si] || {}).range || 2 };
    });
    const cur = new Map((old.monsters || []).map(m => [m.id, m]));
    const list = [];
    for (const mo of (np.mo || [])) {
      const [id, ti, d, hp, det] = mo;
      let m = cur.get(id);
      if (!m) m = { id, ti, d, dispD: d, hp, det: det == null ? 1 : det, ph: Math.random() * 6 };
      else { m.d = d; m.hp = hp; m.det = det == null ? 1 : det; if (Math.abs(m.dispD - d) > 2.5) m.dispD = d; }
      list.push(m);
    }
    G.me = {
      i: np.i, n: np.n, r: np.r, c: np.c, l: np.l, k: np.k, m: np.m, g: np.g, civ: np.civ,
      wv: np.wv, bw: np.bw, al: np.al, st: np.st, wp: np.wp, ad: np.ad,
      tv: np.tv, rem: np.rem, ov: np.ov, vic: np.vic,
      au: np.au || 0, rdy: np.rdy || 0, sc: np.sc || 0,
      towers, units, monsters: list,
    };
    G.myTowersAt = new Set();
    for (const tw of Object.values(towers)) G.myTowersAt.add(Math.floor(tw.x) + ',' + Math.floor(tw.y));
    G.myUnitsAt = new Set();
    for (const u of units) G.myUnitsAt.add(Math.floor(u.x) + ',' + Math.floor(u.y));
    if (G.sel) {
      if (G.sel.kind === 'tower' && !towers[G.sel.id]) G.sel = null;
      if (G.sel.kind === 'unit' && !units.find(u => u.id === G.sel.id)) G.sel = null;
    }
  }

  if (snap.ev && snap.ev.length) {
    if (!G.lastEv) G.lastEv = snap.evs || 0;
    for (const ev of snap.ev) {
      if (ev.s > G.lastEv) { handleEvent(ev); G.lastEv = ev.s; }
    }
  } else if (snap.evs && !G.lastEv) G.lastEv = snap.evs;

  if (G.phase === 'play' && G.pendingSave) G.pendingSave = null;   // 복원/시작이 실제로 반영됨
  if (G.phase === 'play' && (prevStage !== G.stage || prevPhase !== G.phase)) Save.write(G, true);
  if (G.me) Save.setBest(Math.max(G.me.bw || 0, 0));

  if (prevPhase !== G.phase) {
    if (G.phase === 'play') {
      HUD.hideLobby();
      HUD.el.resultOverlay.classList.add('hidden');
      if (prevPhase === 'lobby') HUD.banner('BATTLE START', 'STAGE 1 — 플랫폼에 성큰을 쌓아 미로를 만드세요', false, 2600);
      SFX.play('start');
    } else if (G.phase === 'over') {
      HUD.renderResult(G);
      SFX.play(G.me && G.me.vic ? 'win' : 'lose');
    }
  }
  HUD.update(G);
}

// ---------------------------------------------------------------------------
// 이벤트
// ---------------------------------------------------------------------------
function handleEvent(ev) {
  switch (ev.k) {
    case 'sh': {
      Renderer.addFx(ev);
      if (ev.t >= 0) {
        const tw = G.me && G.me.towers[ev.t];
        if (tw) { tw.fa = performance.now() / 1000; tw.aim = ev.a; }
      } else {
        const un = G.me && (G.me.units || []).find(u => u.id === -ev.t);
        if (un) un.aim = ev.a;
      }
      if (ev.w === 'sunken' || ev.w === 'greater' || ev.w === 'king') SFX.play('tentacle');
      else if (ev.w === 'cannon' || ev.w === 'unit') SFX.play('cannon');
      else if (ev.w === 'tank') SFX.play('tank');
      else if (ev.w === 'lurker') SFX.play('spine');
      break;
    }
    case 'hit':
      Renderer.addFx(ev);
      if (Math.random() < 0.4) SFX.play('hit');
      break;
    case 'boom': case 'die': case 'built': case 'sell': case 'upg':
      Renderer.addFx(ev);
      break;
    case 'summon':
      Renderer.addFx(ev);
      if (ev.uk != null && HUD.SHOP_INFO[ev.uk]) SFX.play('unit', { key: HUD.SHOP_INFO[ev.uk].key });
      break;
    case 'leak':
      Renderer.addFx(ev);
      HUD.toast(`라이프 -${ev.d} (남은 라이프 ${ev.l})`, 'warn');
      SFX.play('leak');
      break;
    case 'wave': {
      const nm = (ev.comp || []).join(' · ');
      if (ev.boss) {
        HUD.banner(`STAGE ${ev.n}`, `${(ev.bosses || []).join(' + ')} 출현!`, true, 2800);
        SFX.play('wave'); SFX.play('boss');
      } else if (ev.mini) {
        HUD.banner(`STAGE ${ev.n}`, `${ev.name} — 특수 웨이브`, true, 2400);
        SFX.play('wave'); SFX.play('boss');
      } else {
        HUD.banner(`STAGE ${ev.n}`, ev.name || null, false, 1700);
        SFX.play('wave');
      }
      if (ev.cloak && ev.cloak.length) {
        HUD.toast(`은신 유닛: ${ev.cloak.join(', ')} — 포토 캐논·탐지탑 범위 또는 스캔(F)으로 탐지!`, 'gold');
      }
      if (nm) HUD.toast(nm, '');
      Save.write(G, true);
      break;
    }
    case 'clear':
      HUD.toast(`STAGE ${ev.n} 돌파! +${ev.m} 미네랄 +${ev.g} 가스 · 시민 +${ev.civ || 2}`, 'good');
      HUD.banner(`STAGE ${ev.n} 돌파!`, '정비 후 [▶ 스테이지 시작]을 누르세요', false, 2400);
      SFX.play('clear'); SFX.play('coin');
      Save.write(G, true);
      break;
    case 'gacha':
      HUD.toast(`뽑기: ${ev.res.text}`, ev.res.kind === 'jackpot' || ev.res.kind === 'hero' ? 'gold' : 'good');
      SFX.play(ev.res.kind === 'jackpot' || ev.res.kind === 'hero' ? 'jackpot' : 'sell');
      break;
    case 'scan':
      Renderer.addFx(ev);
      HUD.toast(`전술 스캔 — ${8}초간 은신 유닛 탐지`, 'good');
      break;
    case 'civ':
      HUD.toast(`시민 +1 (보유 ${ev.civ})`, 'gold');
      SFX.play('coin');
      break;
    case 'lotto':
      HUD.toast(`복권: ${ev.res.text}`, ev.res.kind === 'jackpot' ? 'gold' : (ev.res.kind === 'miss' ? 'warn' : 'good'));
      SFX.play(ev.res.kind === 'jackpot' ? 'jackpot' : 'sell');
      break;
    case 'dead':
      HUD.banner('YOU DIED', `STAGE ${ev.stage} — 기지 함락`, true, 3000);
      SFX.play('lose');
      Save.write(G, true);
      break;
    case 'over':
      HUD.banner(ev.victory ? 'VICTORY' : 'GAME OVER', ev.victory ? '30 스테이지 완주!' : null, !ev.victory, 3200);
      Save.write(G, true);
      break;
    case 'restore':
      HUD.toast(`STAGE ${ev.stage} 이어하기 — 타워 ${ev.towers} · 유닛 ${ev.units || 0}`, 'good');
      HUD.banner(`STAGE ${ev.stage}`, '이어서 플레이합니다', false, 2000);
      break;
    case 'start':
      G.lastEv = ev.s;
      break;
    case 'gamble':
      HUD.toast(`뽑기: ${ev.res.text}`, ev.res.kind === 'jackpot' ? 'gold' : '');
      SFX.play(ev.res.kind === 'jackpot' ? 'jackpot' : 'sell');
      break;
  }
}

// ---------------------------------------------------------------------------
// 미로 검사 (클라이언트 미리보기)
// ---------------------------------------------------------------------------
function pathExists(extraBlock, removeTile) {
  const blocked = new Set();
  if (G.me) {
    for (const tw of Object.values(G.me.towers)) blocked.add(Math.floor(tw.x) + ',' + Math.floor(tw.y));
  }
  if (removeTile) blocked.delete(removeTile[0] + ',' + removeTile[1]);
  if (extraBlock) blocked.add(extraBlock[0] + ',' + extraBlock[1]);
  const S = SPAWN_TILE, E = EXIT_TILE;
  const seen = new Set([S[0] + ',' + S[1]]);
  const q = [S];
  while (q.length) {
    const [x, y] = q.shift();
    if (x === E[0] && y === E[1]) return true;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= MAP_GX || ny >= MAP_GY) continue;
      if (G.walkable && !(G.walkable[ny] && G.walkable[ny][nx])) continue;   // 절벽 벽은 지나갈 수 없다
      const k = nx + ',' + ny;
      if (blocked.has(k) || seen.has(k)) continue;
      seen.add(k); q.push([nx, ny]);
    }
  }
  return false;
}

// ---------------------------------------------------------------------------
// 입력
// ---------------------------------------------------------------------------
const Input = (() => {
  let pointers = new Map();
  let dragging = false, moved = 0;
  let lastX = 0, lastY = 0, pinchDist = 0;
  let downTime = 0;

  function init() {
    const cv = document.getElementById('game');
    cv.addEventListener('contextmenu', e => e.preventDefault());

    cv.addEventListener('pointerdown', (e) => {
      cv.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
      }
      dragging = true; moved = 0; lastX = e.clientX; lastY = e.clientY; downTime = performance.now();
      updateHover(e);
    });

    cv.addEventListener('pointermove', (e) => {
      if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const r = cv.getBoundingClientRect();
        if (pinchDist) Renderer.zoomAt((a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top, d > pinchDist ? 1 : -1);
        pinchDist = d;
        return;
      }
      if (dragging) {
        const dx = e.clientX - lastX, dy = e.clientY - lastY;
        moved += Math.abs(dx) + Math.abs(dy);
        if (moved > 7) {
          Renderer.pan(dx, dy);
          lastX = e.clientX; lastY = e.clientY;
          Renderer.clearHover();
        }
      }
      updateHover(e);
    });

    const up = (e) => {
      if (!pointers.has(e.pointerId)) return;
      pointers.delete(e.pointerId);
      if (pointers.size === 0) {
        dragging = false;
        if (moved <= 7 && performance.now() - downTime < 600) tap(e);
      }
      pinchDist = 0;
    };
    cv.addEventListener('pointerup', up);
    cv.addEventListener('pointercancel', (e) => { pointers.delete(e.pointerId); dragging = false; });

    cv.addEventListener('wheel', (e) => {
      e.preventDefault();
      const r = cv.getBoundingClientRect();
      Renderer.zoomAt(e.clientX - r.left, e.clientY - r.top, e.deltaY);
      updateHover(e);
    }, { passive: false });

    cv.addEventListener('contextmenu', () => {
      if (G.buildMode) { G.buildMode = null; HUD.hint(''); }
      else G.sel = null;
    });

    const mm = document.getElementById('minimap');
    const mmClick = (e) => {
      const r = mm.getBoundingClientRect();
      const w = Renderer.miniToWorld(e.clientX - r.left, e.clientY - r.top);
      Renderer.camX = w.x; Renderer.camY = w.y;
    };
    mm.addEventListener('pointerdown', mmClick);
    mm.addEventListener('pointermove', (e) => { if (e.buttons) mmClick(e); });

    window.addEventListener('keydown', (e) => {
      if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
      if (!G.joinedOnce) return;
      const k = e.key.toLowerCase();
      const hot = { q: 0, w: 1, e: 2, r: 3, d: 4 };
      if (k in hot && (HUD.tab === 'build' || HUD.tab === 'shop' || HUD.tab === 'upg')) {
        const c = HUD.TABS.build[hot[k]];
        if (c) G.doCommand(c);
        e.preventDefault(); return;
      }
      if (k >= '1' && k <= '9') {
        const c = HUD.TABS.shop[+k - 1];
        if (c) G.doCommand(c);
        e.preventDefault(); return;
      }
      const single = { a: 'upgrade', s: 'sell', z: 'weapon', x: 'adrenal', f: 'scan', c: 'gacha_unit', v: 'gacha_hero', g: 'gacha_civ' };
      if (k in single) {
        const v = single[k];
        if (v === 'upgrade') G.doCommand({ k: 'upgrade' });
        else if (v === 'sell') G.doCommand({ k: 'sell' });
        else if (v === 'weapon' || v === 'adrenal') G.doCommand({ k: 'up', kind: v });
        else if (v === 'scan') G.doCommand({ k: 'scan' });
        else if (v === 'gacha_unit') G.doCommand({ k: 'gacha', kind: 'unit' });
        else if (v === 'gacha_hero') G.doCommand({ k: 'gacha', kind: 'hero' });
        else if (v === 'gacha_civ') G.doCommand({ k: 'gacha', kind: 'civ' });
        e.preventDefault();
        return;
      }
      if ((k === ' ' || k === 'enter') && G.phase === 'play' && !G.waveActive && G.me && G.me.al) {
        G.doCommand({ k: 'start' });
        e.preventDefault();
        return;
      }
      if (k === 'escape') {
        if (G.buildMode) { G.buildMode = null; HUD.hint(''); }
        else if (G.sel) G.sel = null;
      } else if (k === ' ') { Renderer.focusCenter(); e.preventDefault(); }
      else if (k === 't') HUD.toggleRank();
      else if (k === 'tab') { HUD.setTab(HUD.tab === 'build' ? 'shop' : HUD.tab === 'shop' ? 'upg' : 'build'); e.preventDefault(); }
      else if (k === 'arrowleft') Renderer.pan(60, 0);
      else if (k === 'arrowright') Renderer.pan(-60, 0);
      else if (k === 'arrowup') Renderer.pan(0, 60);
      else if (k === 'arrowdown') Renderer.pan(0, -60);
    });
  }

  function canvasPos(e) {
    const r = document.getElementById('game').getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  function updateHover(e) {
    if (G.buildMode == null) { Renderer.clearHover(); return; }
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const { gx, gy } = Renderer.putHover(w.x, w.y);
    const h = Renderer.hover;
    let ok = true, why = '';
    const inb = gx >= 0 && gy >= 0 && gx < MAP_GX && gy < MAP_GY;
    if (!inb) { ok = false; why = '맵 밖입니다'; }
    else if (G.buildMode.kind === 'unit') {
      if (!G.buildable || !G.buildable[gy] || !G.buildable[gy][gx]) { ok = false; why = '배치할 수 없는 지형입니다'; }
      else if (G.myTowersAt.has(gx + ',' + gy)) { ok = false; why = '타워가 있는 타일입니다'; }
      else if (G.myUnitsAt.has(gx + ',' + gy)) { ok = false; why = '이미 유닛이 있습니다'; }
      else if (G.me && (G.me.m < G.buildMode.cost[0] || G.me.g < G.buildMode.cost[1])) { ok = false; why = '자원이 부족합니다'; }
    } else {
      if (!G.buildable || !G.buildable[gy][gx]) { ok = false; why = '건설할 수 없는 지형입니다'; }
      else if (G.myTowersAt.has(gx + ',' + gy)) { ok = false; why = '이미 타워가 있습니다'; }
      else if (G.me && (G.me.m < G.buildMode.cost[0] || G.me.g < G.buildMode.cost[1])) { ok = false; why = '자원이 부족합니다'; }
      else if (!pathExists([gx, gy])) { ok = false; why = '입구→출구 길이 막힙니다!'; }
    }
    h.ok = ok;
    HUD.hint(ok ? `${G.buildMode.name} — 클릭/터치로 배치` : why, !ok);
  }

  function tap(e) {
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const gx = Math.floor(w.x / 32), gy = Math.floor(w.y / 32);
    if (gx < 0 || gy < 0 || gx >= MAP_GX || gy >= MAP_GY) return;

    if (G.buildMode) {
      if (!G.buildable || !G.buildable[gy] || !G.buildable[gy][gx]) {
        HUD.toast('여기에는 놓을 수 없습니다', 'warn'); SFX.play('err'); return;
      }
      if (G.buildMode.kind === 'unit') {
        if (G.myTowersAt.has(gx + ',' + gy)) { HUD.toast('타워가 있는 타일입니다', 'warn'); SFX.play('err'); return; }
        if (G.myUnitsAt.has(gx + ',' + gy)) { HUD.toast('이미 유닛이 있습니다', 'warn'); SFX.play('err'); return; }
        Net.send({ t: 'summon', k: G.buildMode.key, x: gx, y: gy });
        G.buildMode = null; HUD.hint('');
        return;
      }
      if (G.myTowersAt.has(gx + ',' + gy)) { HUD.toast('이미 타워가 있습니다', 'warn'); SFX.play('err'); return; }
      if (!pathExists([gx, gy])) { HUD.toast('길이 막힙니다 — 다른 곳에 지으세요', 'warn'); SFX.play('err'); return; }
      Net.send({ t: 'build', k: G.buildMode.key, x: gx, y: gy });
      return;
    }
    if (G.me) {
      for (const tw of Object.values(G.me.towers)) {
        if (Math.floor(tw.x) === gx && Math.floor(tw.y) === gy) {
          G.sel = { kind: 'tower', id: tw.id };
          SFX.play('chat');
          if (HUD.TOWER_INFO[tw.type]) SFX.say(HUD.TOWER_INFO[tw.type].name);
          return;
        }
      }
      for (const u of G.me.units || []) {
        if (Math.floor(u.x) === gx && Math.floor(u.y) === gy) {
          G.sel = { kind: 'unit', id: u.id };
          SFX.play('unit', { key: u.key });
          return;
        }
      }
    }
    G.sel = null;
  }

  return { init };
})();

// ---------------------------------------------------------------------------
// 루프
// ---------------------------------------------------------------------------
let lastT = 0;
function loop(ts) {
  const t = ts / 1000;
  const dt = Math.min(0.06, lastT ? t - lastT : 0.016);
  lastT = t;
  if (G.me) {
    for (const m of G.me.monsters) {
      const sp = (MSPEED[ART.MTYPES[m.ti]] || 1.2) * MSPEED_SCALE;
      m.dispD += sp * dt;
      const err = m.d - m.dispD;
      if (Math.abs(err) > 2.5) m.dispD = m.d;
      else m.dispD += err * Math.min(1, dt * 9);
    }
  }
  Renderer.draw(G, t, dt);
  G._frames = (G._frames || 0) + 1;
  if (!G._fpsT || t - G._fpsT > 0.5) {
    G._fps = Math.round((G._frames || 0) / (t - (G._fpsT || t - 0.5)));
    G._fpsT = t; G._frames = 0; debugPanel();
  }
  requestAnimationFrame(loop);
}

const DEBUG = /[?&]debug=1/.test(location.search);
function debugPanel() {
  const el = document.getElementById('debugPanel');
  if (!el) return;
  if (!DEBUG) { el.classList.add('hidden'); return; }
  el.classList.remove('hidden');
  const me = G.me;
  const mo = me ? me.monsters.length : 0;
  const tw = me ? Object.keys(me.towers).length : 0;
  const un = me ? (me.units || []).length : 0;
  const errs = (window.__errors || []).slice(-3);
  el.innerHTML = `fps ${G._fps || 0} · ${G.phase} · stage ${G.stage} · 몬스터 ${mo} · 타워 ${tw} · 유닛 ${un}`
    + `\nnet ${Net.usingPoll ? 'poll' : 'ws'} · pid ${Net.pid || '-'} · path ${(G.path || []).length}`
    + (errs.length ? `\n<span class="bad">${errs.join('\n')}</span>` : '');
}

// ---------------------------------------------------------------------------
// 부팅
// ---------------------------------------------------------------------------
window.__errors = [];
window.addEventListener('error', (e) => {
  window.__errors.push((e.message || 'error') + ' @' + (e.filename || '').split('/').pop() + ':' + e.lineno);
  try { HUD.toast('오류: ' + e.message, 'warn'); } catch (x) { }
});
window.addEventListener('unhandledrejection', (e) => {
  window.__errors.push('promise: ' + (e.reason && e.reason.message || e.reason));
});

window.addEventListener('DOMContentLoaded', () => {
  Renderer.init();
  HUD.init({
    onJoin: (profile, save) => {
      G.pendingSave = save;
      Net.best = Save.best();
      Net.connect(profile, { best: Save.best() });
    },
    onCmd: (c) => G.doCommand(c),
    onRetry: () => {
      HUD.el.resultOverlay.classList.add('hidden');
      Net.send({ t: 'new', stage: Math.max(1, G.stage) });
    },
    onRestart: () => {
      HUD.el.resultOverlay.classList.add('hidden');
      Net.send({ t: 'new', stage: 1 });
    },
    onLobby: () => { Save.write(G, true); location.reload(); },
  });
  Save.init(G);

  Net.onJoined = (msg) => {
    G.joinedOnce = true;
    HUD.hideLobby();
    HUD.el.joinBtn.disabled = false;
    HUD.el.continueBtn.disabled = false;
    HUD.el.joinBtn.textContent = '게임 입장';
    // 서버에 이미 진행 중인 세션이 있으면 시작 명령을 다시 보내지 않는다 (재연결 시 진행 초기화 방지)
    if (msg && (msg.started || (G.me && G.me.st && G.phase === 'play')) && !G.pendingSave) return;
    const save = G.pendingSave;
    if (save) Net.send({ t: 'restore', save });
    else Net.send({ t: 'new', stage: 1 });
    if (msg && msg.how === 'resume') HUD.toast('이전 접속을 이어갑니다', 'good');
  };
  Net.onStatus = (txt, cls) => { if (cls === 'warn' || cls === 'bad') HUD.toast(txt, 'warn'); };
  Net.onErr = (m) => {
    HUD.toast(m, 'warn');
    SFX.play('err');
    HUD.el.cmdCard.querySelectorAll('.cmdBtn').forEach(b => {
      b.classList.add('flash');
      setTimeout(() => b.classList.remove('flash'), 360);
    });
  };
  Net.onSnapshot = applySnapshot;

  Input.init();
  requestAnimationFrame(loop);

  const ni = document.getElementById('nickInput');
  const qnick = new URLSearchParams(location.search).get('nick');
  if (qnick) ni.value = qnick.slice(0, 12);
  else if (!ni.value) ni.value = localStorage.getItem('sd_nick') || ('플레이어' + Math.floor(Math.random() * 900 + 100));
  ni.addEventListener('change', () => localStorage.setItem('sd_nick', ni.value.trim().slice(0, 12)));
  ni.addEventListener('keydown', (e) => { if (e.key === 'Enter') HUD.el.joinBtn.click(); });

  if (/[?&]continue=1/.test(location.search) && Save.stage() >= 2) {
    setTimeout(() => HUD.el.continueBtn.click(), 300);
  }

  window.G = G; window.HUD = HUD; window.Renderer = Renderer; window.Net = Net;
  window.SFX = SFX; window.MAP = MAP; window.ART = ART; window.Save = Save;
  window.SHOP_KEYS = SHOP_KEYS;

  document.addEventListener('visibilitychange', () => { if (!document.hidden) SFX.ensure(); });
});
