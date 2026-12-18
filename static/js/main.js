/* =========================================================================
   main.js — 상태 관리 / 네트워크 / 입력 / 메인 루프 (개인 물량막기)
   ========================================================================= */
'use strict';

const SPAWN_TILE = MAP.SPAWN.slice(), EXIT_TILE = MAP.EXIT.slice();
const MAP_GX = MAP.GX, MAP_GY = MAP.GY;

const G = {
  me: null,
  phase: 'lobby',
  stage: 1,
  prep: 0,
  waveActive: 0,
  stageName: '',
  path: null,
  pathv: -1,
  buildMode: null,       // {kind:'unit'|'move', key, ...}
  sel: null,
  lastEv: 0,
  buildable: null,       // 배치 전용 플랫폼 마스크 (서버 map)
  walkable: null,
  lay: null,
  online: [],
  rdy: 0,
  auto: 0,
  myUnitsAt: new Set(),
  lb: [],
  ann: [],
  pendingSave: null,
  joinedOnce: false,
  next: null,            // 다음 스테이지 예고(대표 적·수량) — 서버 스냅샷 snap.nx
  _lastLeakToast: 0,

  doCommand(c) {
    const me = G.me;
    const alive = me && me.al && G.phase === 'play';
    if (c.k === 'summon') {
      if (!alive) { HUD.toast('게임 중에만 구매할 수 있습니다', 'warn'); return; }
      const s = HUD.SHOP_INFO.find(q => q.key === c.key);
      if (!s) return;
      if (me.m < s.cost) { HUD.toast('미네랄이 부족합니다', 'warn'); SFX.play('err'); return; }
      G.buildMode = { kind: 'unit', key: c.key, name: s.name, range: s.range, cost: s.cost, desc: s.desc };
      G.sel = null;
      HUD.hint(`${s.name} (${s.cost} 미네랄) — 밝은 플랫폼 타일을 선택하세요`, false);
      SFX.play('unit', { key: c.key });
      return;
    }
    if (c.k === 'gacha') {
      if (!alive) { HUD.toast('게임 중에만 뽑을 수 있습니다', 'warn'); return; }
      Net.send({ t: 'gacha', kind: c.kind || 'unit' });
      SFX.play('gamble');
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
    if (c.k === 'sell') {
      if (!G.sel || G.sel.kind !== 'unit') { HUD.toast('판매할 유닛을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      Net.send({ t: 'sell', id: -G.sel.id });
      G.sel = null;
      return;
    }
    if (c.k === 'move') {
      if (!G.sel || G.sel.kind !== 'unit') { HUD.toast('재배치할 유닛을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      const u = (G.me.units || []).find(q => q.id === G.sel.id);
      if (!u) return;
      const s = HUD.SHOP_INFO.find(q => q.key === u.key) || {};
      G.buildMode = { kind: 'move', id: u.id, key: u.key, name: s.name || u.key, range: s.range || 3 };
      HUD.hint(`${s.name || u.key} 재배치 — 옮길 빈 플랫폼 타일을 선택하세요`, false);
      SFX.play('chat');
      return;
    }
    if (c.k === 'up') { Net.send({ t: 'up', kind: c.kind }); SFX.play('upgrade'); return; }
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
  G.next = snap.nx || null;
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
    const old = G.me || { units: [], monsters: [] };
    const oldUnits = new Map((old.units || []).map(u => [u.id, u]));
    const units = (np.un || []).map(u => {
      const [id, si, x, y, kills] = u;
      const ou = oldUnits.get(id) || {};
      return { id, key: SHOP_KEYS[si] || 'zergling', x, y, kills, aim: ou.aim != null ? ou.aim : -1.2,
        range: (HUD.SHOP_INFO[si] || {}).range || 2 };
    });
    const cur = new Map((old.monsters || []).map(m => [m.id, m]));
    const list = [];
    const nowMs = performance.now();
    for (const mo of (np.mo || [])) {
      const [id, ti, x, y, hp, att] = mo;
      let m = cur.get(id);
      if (!m) {
        m = { id, ti, x, y, dispX: x, dispY: y, vx: 0, vy: 0, hp, att: att || 0, ph: Math.random() * 6, faceX: 1, st: nowMs };
      } else {
        // 서버 위치 갱신 → 이동 속도 추정(클라이언트 보간·좌우 반전용)
        const dtS = Math.max(0.05, (nowMs - (m.st || nowMs)) / 1000);
        m.vx = (x - m.x) / dtS;
        m.vy = (y - m.y) / dtS;
        if (Math.abs(x - m.dispX) > 3.2 || Math.abs(y - m.dispY) > 3.2) { m.dispX = x; m.dispY = y; }
        m.x = x; m.y = y; m.hp = hp; m.att = att || 0; m.st = nowMs;
        if (Math.abs(m.vx) > 0.15) m.faceX = m.vx < 0 ? -1 : 1;
      }
      list.push(m);
    }
    G.me = {
      i: np.i, n: np.n, r: np.r, c: np.c, l: np.l, lm: np.lm || 1000, k: np.k, m: np.m, civ: np.civ,
      wv: np.wv, bw: np.bw, al: np.al, st: np.st, wp: np.wp, ar: np.ar || 0, ad: np.ad,
      tv: np.tv, rem: np.rem, ov: np.ov, vic: np.vic,
      au: np.au || 0, rdy: np.rdy || 0,
      units, monsters: list,
    };
    G.myUnitsAt = new Set();
    for (const u of units) G.myUnitsAt.add(Math.floor(u.x) + ',' + Math.floor(u.y));
    if (G.sel) {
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
      if (prevPhase === 'lobby') HUD.banner('MASS DEFENSE', '유닛을 뽑아 플랫폼에 배치하고 물량을 막아라!', false, 2600);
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
      if (ev.t < 0) {
        const un = G.me && (G.me.units || []).find(u => u.id === -ev.t);
        if (un) { un.aim = ev.a; un.shotT = performance.now(); }
      }
      if (ev.w === 'unit') {
        if (ev.st === 'storm' || ev.st === 'scarab') SFX.play('tank');
        else if (ev.st === 'splash' || ev.st === 'line') SFX.play('cannon');
        else SFX.play('cannon');
      }
      break;
    }
    case 'hit':
      Renderer.addFx(ev);
      if (Math.random() < 0.35) SFX.play('hit');
      break;
    case 'boom': case 'die': case 'sell': case 'upg':
      Renderer.addFx(ev);
      break;
    case 'summon':
      Renderer.addFx(ev);
      if (ev.uk != null && HUD.SHOP_INFO[ev.uk]) SFX.play('unit', { key: HUD.SHOP_INFO[ev.uk].key });
      break;
    case 'move':
      Renderer.addFx({ k: 'upg', x: ev.x, y: ev.y });
      break;
    case 'leak': {
      Renderer.addFx(ev);
      Renderer.flashLeak(0.5);
      Renderer.addShake(0.22);
      SFX.play('leak');
      const now = performance.now();
      if (now - (G._lastLeakToast || 0) > 2600) {
        G._lastLeakToast = now;
        HUD.toast(`생명 건물 피격! 남은 HP ${ev.l}`, 'warn');
      }
      break;
    }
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
      if (nm) HUD.toast(nm, '');
      Save.write(G, true);
      break;
    }
    case 'clear':
      HUD.toast(`STAGE ${ev.n} 돌파! +${ev.m} 미네랄 · 일꾼 +${ev.civ || 2}`, 'good');
      HUD.banner(`STAGE ${ev.n} 돌파!`, '정비 후 [▶ 스테이지 시작]을 누르세요', false, 2400);
      SFX.play('clear'); SFX.play('coin');
      Save.write(G, true);
      break;
    case 'gacha':
      HUD.toast(`뽑기: ${ev.res.text}`, ev.res.kind === 'hero' || ev.res.kind === 'rare' ? 'gold' : 'good');
      SFX.play(ev.res.kind === 'hero' || ev.res.kind === 'rare' ? 'jackpot' : 'sell');
      break;
    case 'civ':
      HUD.toast(`일꾼 +1 (보유 ${ev.civ})`, 'gold');
      SFX.play('coin');
      break;
    case 'sys':
      if (ev.m) HUD.toast(ev.m, '');
      break;
    case 'dead':
      HUD.banner('생명 건물 파괴', `STAGE ${ev.stage} — 기지 함락`, true, 3000);
      SFX.play('lose');
      Save.write(G, true);
      break;
    case 'over':
      HUD.banner(ev.victory ? 'VICTORY' : 'GAME OVER', ev.victory ? '30라운드 최종 클리어!' : null, !ev.victory, 3200);
      Save.write(G, true);
      break;
    case 'restore':
      HUD.toast(`STAGE ${ev.stage} 이어하기 — 유닛 ${ev.units || 0}`, 'good');
      HUD.banner(`STAGE ${ev.stage}`, '이어서 플레이합니다', false, 2000);
      break;
    case 'start':
      G.lastEv = ev.s;
      break;
  }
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
      // 뽑기 단축키 Q/W/E (뽑기 탭과 무관하게 동작)
      const gk = { q: 0, w: 1, e: 2 };
      if (k in gk) {
        const c = HUD.TABS.gacha[gk[k]];
        if (c) G.doCommand(c);
        e.preventDefault(); return;
      }
      if (k >= '1' && k <= '9') {
        const c = HUD.TABS.shop[+k - 1];
        if (c) G.doCommand(c);
        e.preventDefault(); return;
      }
      const single = { z: 'weapon', x: 'armor', c: 'adrenal', s: 'sell', m: 'move' };
      if (k in single) {
        const v = single[k];
        if (v === 'sell') G.doCommand({ k: 'sell' });
        else if (v === 'move') G.doCommand({ k: 'move' });
        else G.doCommand({ k: 'up', kind: v });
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
      } else if (k === 't') HUD.toggleRank();
      else if (k === 'tab') {
        const order = ['gacha', 'shop', 'upg', 'manage'];
        HUD.setTab(order[(order.indexOf(HUD.tab) + 1) % order.length]);
        e.preventDefault();
      }
      else if (k === 'arrowleft') Renderer.pan(60, 0);
      else if (k === 'arrowright') Renderer.pan(-60, 0);
      else if (k === 'arrowup') Renderer.pan(0, 60);
      else if (k === 'arrowdown') Renderer.pan(0, -60);
    });
  }

  function canvasPos(e) {
    // 가로 강제 회전(90도) 상태에서도 올바른 캔버스 레이아웃 좌표를 얻는다
    return View.canvasPoint(document.getElementById('game'), e.clientX, e.clientY);
  }

  /** 탭 지점 → 타일. 살짝 빗나가면 가까운 타일로 스냅(손가락 터치 보정) */
  function pickTile(wx, wy, snapRadius) {
    const gx = Math.floor(wx / 32), gy = Math.floor(wy / 32);
    const inb = (x, y) => x >= 0 && y >= 0 && x < MAP_GX && y < MAP_GY;
    const r = snapRadius || 0;
    let best = null, bd = r * r;
    for (let dy = -1; dy <= 1; dy++) {
      for (let dx = -1; dx <= 1; dx++) {
        const x = gx + dx, y = gy + dy;
        if (!inb(x, y)) continue;
        const d2 = (wx - (x + 0.5)) ** 2 + (wy - (y + 0.5)) ** 2;
        if (d2 <= bd) { bd = d2; best = { gx: x, gy: y }; }
      }
    }
    return best || { gx, gy };
  }

  function nearestUnitTile(wx, wy, rad) {
    // wx/wy 는 월드 픽셀, 유닛 좌표는 타일 단위 → 타일로 환산해 비교
    const tx = wx / 32, ty = wy / 32;
    let best = null, bd = rad * rad;
    for (const u of (G.me && G.me.units) || []) {
      const d2 = (tx - u.x) ** 2 + (ty - u.y) ** 2;
      if (d2 <= bd) { bd = d2; best = { gx: Math.floor(u.x), gy: Math.floor(u.y), unit: u }; }
    }
    return best;
  }

  function updateHover(e) {
    if (G.buildMode == null) { Renderer.clearHover(); return; }
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const { gx, gy } = Renderer.putHover(w.x, w.y);
    const h = Renderer.hover;
    let ok = true, why = '';
    const inb = gx >= 0 && gy >= 0 && gx < MAP_GX && gy < MAP_GY;
    const onPath = inb && G.walkable && G.walkable[gy] && G.walkable[gy][gx] && !(G.buildable && G.buildable[gy] && G.buildable[gy][gx]);
    if (!inb) { ok = false; why = '맵 밖입니다'; }
    else if (G.buildMode.kind === 'unit' || G.buildMode.kind === 'move') {
      const own = G.buildMode.kind === 'move' ? (G.me && (G.me.units || []).find(u => u.id === G.buildMode.id)) : null;
      const ownKey = own ? Math.floor(own.x) + ',' + Math.floor(own.y) : '';
      if (onPath) { ok = false; why = '적 이동 통로에는 배치할 수 없습니다 — 밝은 플랫폼 타일을 고르세요'; }
      else if (!G.buildable || !G.buildable[gy] || !G.buildable[gy][gx]) { ok = false; why = '배치할 수 없는 지형입니다'; }
      else if (G.myUnitsAt.has(gx + ',' + gy) && (gx + ',' + gy) !== ownKey) { ok = false; why = '이미 유닛이 있습니다'; }
      else if (G.buildMode.kind === 'unit' && G.me && G.me.m < G.buildMode.cost) { ok = false; why = '미네랄이 부족합니다'; }
    } else {
      ok = false; why = '배치할 수 없습니다';
    }
    h.ok = ok;
    HUD.hint(ok ? `${G.buildMode.name} — 클릭/터치로 배치` : why, !ok);
  }

  function tap(e) {
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const pick = pickTile(w.x, w.y, 1.0);
    const gx = pick.gx, gy = pick.gy;
    if (gx < 0 || gy < 0 || gx >= MAP_GX || gy >= MAP_GY) {
      const near0 = nearestUnitTile(w.x, w.y, 1.3);
      if (near0) G.sel = { kind: 'unit', id: near0.unit.id };
      return;
    }

    if (G.buildMode && (G.buildMode.kind === 'unit' || G.buildMode.kind === 'move')) {
      const ok = (x2, y2) => G.buildable && G.buildable[y2] && G.buildable[y2][x2];
      let tx = gx, ty = gy;
      // 빗나간 탭은 근처의 빈 플랫폼 타일로 보정
      if (!ok(tx, ty)) {
        let found = null, bd = 1.7 * 1.7;
        for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
          const x2 = gx + dx, y2 = gy + dy;
          if (x2 < 0 || y2 < 0 || x2 >= MAP_GX || y2 >= MAP_GY) continue;
          if (!ok(x2, y2)) continue;
          const d2 = (w.x - (x2 + 0.5)) ** 2 + (w.y - (y2 + 0.5)) ** 2;
          if (d2 <= bd) { bd = d2; found = { x: x2, y: y2 }; }
        }
        if (found) { tx = found.x; ty = found.y; }
      }
      const onPath = G.walkable && G.walkable[ty] && G.walkable[ty][tx] && !(G.buildable && G.buildable[ty] && G.buildable[ty][tx]);
      if (onPath) { HUD.toast('적 이동 통로에는 배치할 수 없습니다 — 밝은 플랫폼 타일!', 'warn'); SFX.play('err'); return; }
      if (!ok(tx, ty)) { HUD.toast('여기에는 놓을 수 없습니다', 'warn'); SFX.play('err'); return; }
      if (G.buildMode.kind === 'unit') {
        if (G.myUnitsAt.has(tx + ',' + ty)) { HUD.toast('이미 유닛이 있습니다', 'warn'); SFX.play('err'); return; }
        Net.send({ t: 'summon', k: G.buildMode.key, x: tx, y: ty });
        G.buildMode = null; HUD.hint('');
        return;
      }
      // move
      const own = (G.me && (G.me.units || []).find(u => u.id === G.buildMode.id));
      const ownKey = own ? Math.floor(own.x) + ',' + Math.floor(own.y) : '';
      if (G.myUnitsAt.has(tx + ',' + ty) && (tx + ',' + ty) !== ownKey) { HUD.toast('이미 유닛이 있습니다', 'warn'); SFX.play('err'); return; }
      Net.send({ t: 'move', id: G.buildMode.id, x: tx, y: ty });
      G.buildMode = null; HUD.hint('');
      return;
    }
    // 유닛 선택 — 타일을 살짝 벗어난 탭도 가까운 유닛으로 보정
    const near = nearestUnitTile(w.x, w.y, 0.95);
    if (near) {
      G.sel = { kind: 'unit', id: near.unit.id };
      SFX.play('unit', { key: near.unit.key });
      return;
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
    // 서버(12Hz) 위치를 부드럽게 보간 — 통로 폭 전체에 퍼진 위치 그대로
    for (const m of G.me.monsters) {
      const tx = (m.x || 0) + (m.vx || 0) * 0.06;
      const ty = (m.y || 0) + (m.vy || 0) * 0.06;
      const k = Math.min(1, dt * 13);
      m.dispX += (tx - m.dispX) * k;
      m.dispY += (ty - m.dispY) * k;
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
  const un = me ? (me.units || []).length : 0;
  const errs = (window.__errors || []).slice(-3);
  el.innerHTML = `fps ${G._fps || 0} · ${G.phase} · stage ${G.stage} · 몬스터 ${mo} · 유닛 ${un} · HP ${me ? Math.ceil(me.l) : 0}`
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
  // 가로 모드(폰) — 먼저 레이아웃 클래스를 정하고 캔버스를 맞춘다
  View.init(() => { try { HUD.onView(); } catch (e) { } });
  Renderer.init();
  HUD.init({
    onJoin: (profile, save) => {
      View.enterLandscape();          // 사용자 제스처 안에서 전체화면 + 가로 방향 잠금 시도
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
  HUD.onView();          // 가로/세로 상태에 맞춰 가로 토글 버튼·레이아웃 반영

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
  // 가로 고정 토글 (폰에서만 보인다)
  if (document.getElementById('btnLand')) {
    document.getElementById('btnLand').onclick = () => {
      const on = View.toggleLand();
      HUD.toast(on ? '가로 화면 고정' : '세로 화면 그대로 사용', '');
      setTimeout(() => Renderer.resize(), 60);
      setTimeout(() => Renderer.resize(), 300);
    };
  }

  const ni = document.getElementById('nickInput');
  const qnick = new URLSearchParams(location.search).get('nick');
  if (qnick) ni.value = qnick.slice(0, 12);
  else if (!ni.value) ni.value = localStorage.getItem('sd_nick') || ('플레이어' + Math.floor(Math.random() * 900 + 100));
  ni.addEventListener('change', () => localStorage.setItem('sd_nick', ni.value.trim().slice(0, 12)));
  ni.addEventListener('keydown', (e) => { if (e.key === 'Enter') HUD.el.joinBtn.click(); });
  // 닉네임 입력 중에는 90도 회전을 잠시 풀어 정상 방향으로 타이핑
  ni.addEventListener('focus', () => View.setHold(true));
  ni.addEventListener('blur', () => View.setHold(false));

  if (/[?&]continue=1/.test(location.search) && Save.stage() >= 1) {
    setTimeout(() => HUD.el.continueBtn.click(), 300);
  }

  window.G = G; window.HUD = HUD; window.Renderer = Renderer; window.Net = Net;
  window.SFX = SFX; window.MAP = MAP; window.ART = ART; window.Save = Save;
  window.SHOP_KEYS = SHOP_KEYS; window.View = View;

  document.addEventListener('visibilitychange', () => { if (!document.hidden) SFX.ensure(); });
});
