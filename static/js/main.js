/* =========================================================================
   main.js — 상태 관리 / 네트워크 / RTS 입력(선택·박스선택·이동·일점사) / 관전 / 메인 루프
   ========================================================================= */
'use strict';

const SPAWN_TILE = MAP.SPAWN.slice(), EXIT_TILE = MAP.EXIT.slice();
const MAP_GX = MAP.GX, MAP_GY = MAP.GY;

const G = {
  me: null,
  phase: 'lobby',
  stage: 1,
  label: 'Round 1',
  roundMax: 15,
  prep: 0,
  waveActive: 0,
  stageName: '',
  path: null,
  pathv: -1,
  buildMode: null,       // {kind:'unit'|'move', key, ids, ...}
  sel: null,             // { kind:'unit', ids:[unitId,...] }
  lastEv: 0,
  buildable: null,       // 배치 가능 전장 타일 마스크 (서버 map)
  walkable: null,
  lay: null,
  smap: null,            // 타일별 소속 섹터 1~4 (서버 smap, 벽 0)
  sector: 1,             // (구 섹터 선택 — 5.0 에서는 편성 비콘이 대신한다)
  // ---- 5.0 3구역 (방어 전장 / 유닛 선택 비콘 / 업그레이드 건물) ----
  zone: 'battle',        // 현재 보고 있는 구역: 'battle' | 'select' | 'upgrade'
  bld: -1,               // 업그레이드 구역에서 고른 건물 인덱스 (0~3, -1 = 건물 목록)
  sets: null,            // 서버 SELECT_SETS_NET (구역별 유닛 세트 4종)
  blds: null,            // 서버 BUILDINGS_NET (업그레이드 건물 4동)
  hoverSel: null,        // 유닛 선택 구역 호버 비콘 { sec, set }
  hoverBld: -1,          // 업그레이드 구역 호버 건물
  gachaSec: 1,           // 정비 시간 추가 뽑기 대상 섹터 (1~4)
  online: [],
  rdy: 0,
  auto: 0,
  myUnitsAt: new Set(),
  lb: [],
  ann: [],
  pendingSave: null,
  joinedOnce: false,
  next: null,            // 다음 라운드 예고(대표 적·수량) — 서버 스냅샷 snap.nx
  dragSel: null,         // 드래그 박스 선택 사각형 (캔버스 CSS px)
  dragUnit: null,        // 모바일 드래그 앤 드롭으로 끌고 있는 선택 유닛 { ids, key, sx, sy, wx, wy, gx, gy, ok, kind, dragging }
  // ---- 실시간 관전 ----
  watch: null,           // { id, n } — 관전 중인 다른 플레이어
  specMe: null,          // 관전 중인 상대 구역 (me 와 같은 모양)
  specNext: null, specWa: 0, specRdy: 0, specOver: 0, specPhase: 'play',
  specStage: 1, specLabel: '', specSn: '',
  specLastEv: 0,
  _lastLeakToast: 0,
  // ---- 실시간 채팅 ----
  chat: [],             // 최근 50줄 { i, sid, n, c, m, t }
  chatSeq: 0,           // 서버 채팅 번호 (snap.chs)
  chatInit: false,      // 첫 스냅샷의 과거 기록에는 알림음을 울리지 않는다
  chatUnread: 0,

  doCommand(c) {
    const me = G.me;
    if (G.watch) { HUD.toast('관전 중에는 조작할 수 없습니다 — [내 구역으로 돌아가기]', 'warn'); return; }
    const alive = me && me.al && G.phase === 'play';
    if (c.k === 'summon') {
      HUD.toast('5.0 개편 — 유닛은 💠 유닛 선택 구역의 비콘 편성과 정비 시간 추가 뽑기로만 얻습니다', 'warn');
      return;
    }
    if (c.k === 'gsec') {
      setGachaSec(((c.sec || G.gachaSec || 1) % 4) + 1);
      return;
    }
    if (c.k === 'gacha') {
      if (!alive) { HUD.toast('게임 중에만 뽑을 수 있습니다', 'warn'); return; }
      if (G.waveActive) { HUD.toast('전투 중에는 추가 뽑기를 할 수 없습니다 — 스테이지 돌파 후 정비 시간에 뽑으세요', 'warn'); SFX.play('err'); return; }
      if ((me.pkx || 0) > 0) { HUD.toast('1~4구역 비콘 편성을 마친 뒤 정비 시간에 추가 뽑기를 할 수 있습니다', 'warn'); SFX.play('err'); return; }
      if ((me.sup || 0) >= (me.supm || 0)) { HUD.toast(`인구 부족 (인구 ${me.sup}/${me.supm}) — 라운드를 돌파하면 최대 인구수가 +2 늘어납니다`, 'warn'); SFX.play('err'); return; }
      if (!(me.tk > 0) && (me.m || 0) < HUD.GACHA_COST) { HUD.toast(`선택권이 없고 미네랄이 부족합니다 (추가 뽑기 ${HUD.GACHA_COST})`, 'warn'); SFX.play('err'); return; }
      const secs = me.sec || [0, 0, 0, 0], scap = me.seccap || 5;
      const target = c.sec || G.gachaSec || 1;
      if (secFull(target)) {
        const alt = freeSectorAfter(target);
        if (!alt) { HUD.toast(`모든 섹터가 가득 찼습니다 (${scap}/${scap}×4) — 판매로 자리를 확보하세요`, 'warn'); SFX.play('err'); return; }
        G.gachaSec = alt;
        HUD.toast(`섹터 ${target}: 가득 찼습니다 (${secCounts()[target - 1]}/${scap}) → 섹터 ${alt} 자동 선택`, 'warn');
      }
      Net.send({ t: 'gacha', kind: c.kind || 'unit', sector: G.gachaSec });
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
      const ids = selectedIds();
      if (!ids.length) { HUD.toast('판매할 유닛을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      ids.forEach(id => Net.send({ t: 'sell', id: -id }));
      G.sel = null;
      return;
    }
    if (c.k === 'move') {
      const ids = selectedIds();
      if (!ids.length) { HUD.toast('재배치할 유닛을 먼저 선택하세요', 'warn'); SFX.play('err'); return; }
      const u = (G.me.units || []).find(q => q.id === ids[0]);
      if (!u) return;
      const s = HUD.SHOP_INFO.find(q => q.key === u.key) || {};
      G.buildMode = { kind: 'move', ids, key: u.key, name: (s.name || u.key) + (ids.length > 1 ? ' 외 ' + (ids.length - 1) + '기' : ''), range: s.range || 3 };
      refreshSectorHint();
      SFX.play('chat');
      return;
    }
    if (c.k === 'up') { Net.send({ t: 'up', kind: c.kind }); SFX.play('upgrade'); return; }
    if (c.k === 'speed') {
      Net.send({ t: 'speed', v: c.v || 1 });
      Net.send({ t: 'ping' });
      HUD.toast('배속 ' + (c.v || 1) + 'x', '');
      return;
    }
    if (c.k === 'push') {
      if (!alive) { HUD.toast('게임 중에만 사용할 수 있습니다', 'warn'); return; }
      Net.send({ t: 'push' });
      return;
    }
    if (c.k === 'dedupe') {
      if (!alive) { HUD.toast('게임 중에만 사용할 수 있습니다', 'warn'); return; }
      const ids = selectedIds();
      const first = ids.length === 1 ? (G.me.units || []).find(q => q.id === ids[0]) : null;
      Net.send({ t: 'dedupe', key: first ? first.key : null, keep: 2 });
      return;
    }
  },
};

function selectedIds() {
  return (G.sel && G.sel.kind === 'unit') ? (G.sel.ids || []) : [];
}

// ---------------------------------------------------------------------------
// 2×2 유닛 슬롯 모델 — 유닛 1기 = 2×2 타일(4칸) · 슬롯 앵커 = 짝수 정렬 좌표 · 유닛 중심 = (ax+1, ay+1)
// ---------------------------------------------------------------------------
function unitSlot(u) { return [Math.round(u.x) - 1, Math.round(u.y) - 1]; }
function slotAnchor(gx, gy) { return [gx - (((gx % 2) + 2) % 2), gy - (((gy % 2) + 2) % 2)]; }
function unitAtSlot(gx, gy) {
  return ((G.me && G.me.units) || []).find(u => { const s = unitSlot(u); return s[0] === gx && s[1] === gy; }) || null;
}

// ---------------------------------------------------------------------------
// 섹터 1/2/3/4 — 타일 소속 섹터 · 섹터별 배치 한도
// ---------------------------------------------------------------------------
function tileSector(gx, gy) {
  if (!G.smap || gx < 0 || gy < 0 || gx >= MAP_GX || gy >= MAP_GY) return 0;
  const row = G.smap[gy];
  return row ? (row[gx] || 0) : 0;
}
function secCounts() { return (G.me && G.me.sec) || [0, 0, 0, 0]; }
function secCap() { return (G.me && G.me.seccap) || 5; }
function secFull(sec) { return sec >= 1 && sec <= 4 && (secCounts()[sec - 1] || 0) >= secCap(); }
function freeSectorAfter(start) {
  for (let k = 1; k <= 4; k++) {
    const s = ((start - 1 + k) % 4) + 1;
    if (!secFull(s)) return s;
  }
  return 0;
}
function unitSector(u) { if (!u) return 0; const s = unitSlot(u); return tileSector(s[0], s[1]); }
function movingFromOtherSecs(ids, ts) {
  const units = (G.me && G.me.units) || [];
  let n = 0;
  for (const id of ids) {
    const u = units.find(q => q.id === id);
    if (u && unitSector(u) !== ts) n++;
  }
  return n;
}
function setSector(n) {
  n = parseInt(n, 10) || 1;
  if (n < 1 || n > 4) return;
  if (secFull(n)) {
    const alt = freeSectorAfter(n);
    if (!alt) {
      HUD.toast(`모든 섹터가 가득 찼습니다 (${secCap()}/${secCap()}×4) — 판매로 자리를 확보하세요`, 'warn');
      SFX.play('err'); return;
    }
    G.sector = alt;
    HUD.toast(`섹터 ${n}: 가득 찼습니다 (${secCounts()[n - 1]}/${secCap()}) → 섹터 ${alt} 자동 선택`, 'warn');
  } else {
    G.sector = n;
  }
  SFX.play('chat');
  refreshSectorHint();
}
function refreshSectorHint() {
  if (!G.buildMode) return;
  const sc = secCounts(), cap = secCap(), sec = G.sector;
  const cnt = sc[sec - 1] || 0;
  if (G.buildMode.kind === 'unit') {
    HUD.hint(`${G.buildMode.name} (${G.buildMode.cost} 미네랄) — 섹터 ${sec} (${cnt}/${cap}) 타일을 클릭/터치해 배치 · 다른 섹터 타일을 누르면 그 섹터로 배치`, false);
  } else if (G.buildMode.kind === 'move') {
    HUD.hint(`${G.buildMode.name} 재배치 — 옮길 섹터 ${sec} (${cnt}/${cap}) 타일을 클릭/터치 (섹터가 가득 차면 이동 불가)`, false);
  }
}

// ---------------------------------------------------------------------------
// 5.0 3구역 — 구역 전환 · 비콘(유닛 세트) 선택 · 업그레이드 건물 선택
// ---------------------------------------------------------------------------
function setZone(z) {
  if (!['battle', 'select', 'upgrade'].includes(z)) z = 'battle';
  if (G.watch) { HUD.toast('관전 중에는 방어 전장만 볼 수 있습니다', 'warn'); z = 'battle'; }
  G.zone = z;
  if (z !== 'upgrade') G.bld = -1;
  G.buildMode = null; G.sel = null; G.dragSel = null;
  G.hoverSel = null; G.hoverBld = -1;
  Renderer.focusZone(z);
  try { HUD.onZoneChanged(z); } catch (e) { }
  SFX.play('chat');
}
function setBld(i) {
  i = parseInt(i, 10);
  if (isNaN(i) || i < 0 || i > 3) i = -1;
  G.bld = i;
  try { HUD.onZoneChanged('upgrade'); } catch (e) { }
}
function setGachaSec(n) {
  n = parseInt(n, 10);
  if (isNaN(n) || n < 1 || n > 4) n = 1;
  G.gachaSec = n;
  HUD.toast(`🎲 추가 뽑기 대상: ${n}구역 (${secCounts()[n - 1] || 0}/${secCap()})`, 'good');
  try { HUD.rebuildCard(); } catch (e) { }
  SFX.play('chat');
}
function doPick(sec, set) {
  if (G.watch) { HUD.toast('관전 중에는 조작할 수 없습니다', 'warn'); return; }
  if (!G.me || !G.me.al || G.phase !== 'play') { HUD.toast('게임 중에만 편성할 수 있습니다', 'warn'); SFX.play('err'); return; }
  if (G.waveActive) { HUD.toast('전투 중에는 편성(비콘 선택)을 바꿀 수 없습니다', 'warn'); SFX.play('err'); return; }
  const nx = G.me.pkx || 0;
  if (nx === 0) { HUD.toast('1~4구역 편성이 이미 완료되었습니다 (4/4)', ''); return; }
  sec = parseInt(sec, 10); set = parseInt(set, 10);
  if (sec !== nx) {
    const pk = G.me.pk || [-1, -1, -1, -1];
    if (pk[sec - 1] >= 0) HUD.toast(`${sec}구역은 이미 선택했습니다 — 지금은 ${nx}구역 차례입니다`, 'warn');
    else HUD.toast(`편성은 1구역 → 2구역 → 3구역 → 4구역 순서! 지금은 ${nx}구역 차례입니다`, 'warn');
    SFX.play('err'); return;
  }
  const opts = G.sets && G.sets[sec - 1];
  if (!opts || !opts[set]) { HUD.toast('그 구역에는 그런 유닛 세트가 없습니다', 'warn'); SFX.play('err'); return; }
  Net.send({ t: 'pick', sec, set });
  SFX.play('gamble');
}

// ---------------------------------------------------------------------------
// 구역(내 구역 / 관전 구역) 파싱 — 서버 net() → 클라이언트 상태
// ---------------------------------------------------------------------------
function buildZone(np, old) {
  const oldUnits = new Map(((old && old.units) || []).map(u => [u.id, u]));
  const units = (np.un || []).map(u => {
    const [id, si, x, y, kills, hp, focus] = u;
    const ou = oldUnits.get(id) || {};
    return {
      id, key: SHOP_KEYS[si] || 'zergling', x, y, kills, hp: hp == null ? 1 : hp,
      focus: focus || 0,
      aim: ou.aim != null ? ou.aim : -1.2,
      range: (HUD.SHOP_INFO[si] || {}).range || 2,
      shotT: ou.shotT,
    };
  });
  // (2×2 슬롯) 유닛 중심 좌표는 정수(ax+1, ay+1) — myUnitsAt 에는 슬롯 앵커 키를 넣는다
  const cur = new Map(((old && old.monsters) || []).map(m => [m.id, m]));
  const list = [];
  const nowMs = performance.now();
  for (const mo of (np.mo || [])) {
    const [id, ti, x, y, hp, att, sc] = mo;
    let m = cur.get(id);
    if (!m) {
      m = { id, ti, x, y, dispX: x, dispY: y, vx: 0, vy: 0, hp, att: att || 0, sc: sc || 1, ph: Math.random() * 6, faceX: 1, st: nowMs };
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
  return {
    i: np.i, n: np.n, r: np.r, c: np.c, l: np.l, lm: np.lm || 1000, k: np.k, m: np.m, civ: np.civ, tk: np.tk || 0,
    wv: np.wv, bw: np.bw, al: np.al, st: np.st,
    up: Object.fromEntries(Object.keys(HUD.UPG_INFO).map(k => [k, np[k] || 0])),
    sup: np.sup == null ? units.length : np.sup, supm: np.supm || 20,
    sec: np.sec || [0, 0, 0, 0], seccap: np.seccap || 5,
    pk: np.pk || [-1, -1, -1, -1], pkx: np.pkx || 0, fl: np.fl || 0,
    sp: np.sp || 1, blk: np.blk || 0, pc: np.pc || 0,
    tv: np.tv, rem: np.rem, ov: np.ov, vic: np.vic,
    au: np.au || 0, rdy: np.rdy || 0,
    units, monsters: list,
  };
}

// ---------------------------------------------------------------------------
// 실시간 채팅 — 스냅샷 ch/chs 병합 · 새 메시지 알림음/배지
// ---------------------------------------------------------------------------
function applyChat(ch, chs) {
  const list = Array.isArray(ch) ? ch : [];
  const seq = typeof chs === 'number' ? chs : 0;
  const first = !G.chatInit;
  const map = new Map(G.chat.map(c => [c.i, c]));
  let newOther = 0;
  for (const row of list) {
    if (!Array.isArray(row) || row.length < 5) continue;
    const i = row[0], sid = row[1], n = row[2], c = row[3], m = row[4], t = row[5] || 0;
    if (i == null) continue;
    const had = map.has(i);
    map.set(i, { i, sid, n, c, m, t });
    if (!had && !first && sid !== (G.me && G.me.i)) newOther++;
  }
  G.chat = [...map.values()].sort((a, b) => a.i - b.i);
  if (G.chat.length > 50) G.chat = G.chat.slice(-50);
  G.chatInit = true;
  if (seq > G.chatSeq) G.chatSeq = seq;
  if (newOther > 0) {
    SFX.play('chat');
    if (!HUD.chatVisible()) G.chatUnread = Math.min(99, G.chatUnread + newOther);
  }
  HUD.setChatUnread(G.chatUnread);
}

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
  if (snap.smap && !G.smap) {
    G.smap = snap.smap.split('/').map(row => row.split('').map(Number));
  }
  if (snap.sets) G.sets = snap.sets;
  if (snap.blds) G.blds = snap.blds;
  const prevPhase = G.phase;
  const prevStage = G.stage;
  G.phase = snap.ph === 'play' ? 'play' : snap.ph === 'over' ? 'over' : 'lobby';
  G.stage = Math.max(1, snap.stage || (snap.p && snap.p.wv) || 1);
  G.label = snap.label || ('Round ' + G.stage);
  G.roundMax = snap.sm || 15;
  G.next = snap.nx || null;
  G.stageName = snap.sn || '';
  G.prep = snap.prep || 0;
  G.waveActive = snap.wa || 0;
  G.rdy = snap.rdy || 0;
  G.auto = snap.auto || 0;
  G.online = snap.online || [];
  G.lb = snap.lb || [];
  G.ann = snap.ann || [];
  if (snap.ch !== undefined || snap.chs !== undefined) applyChat(snap.ch, snap.chs);
  if (snap.path && snap.pathv !== G.pathv) { G.path = snap.path; G.pathv = snap.pathv; }

  const np = snap.p;
  if (np) {
    G.me = buildZone(np, G.me);
    G.myUnitsAt = new Set();
    for (const u of G.me.units) { const s = unitSlot(u); G.myUnitsAt.add(s[0] + ',' + s[1]); }
    if (G.sel && G.sel.kind === 'unit') {
      const ids = (G.sel.ids || []).filter(id => G.me.units.find(u => u.id === id));
      G.sel = ids.length ? { kind: 'unit', ids } : null;
    }
  }

  // ---- 실시간 관전 (상대 구역 스냅샷) ----
  if (snap.spec) {
    const sp = snap.spec;
    const w = sp.watch || {};
    const wasWatching = !!G.watch;
    G.watch = { id: w.id || (sp.p && sp.p.i), n: w.n || (sp.p && sp.p.n) || '플레이어' };
    if (!wasWatching) { G.specLastEv = 0; G.specMe = null; G.buildMode = null; G.sel = null; }
    G.specMe = buildZone(sp.p, G.specMe);
    G.specNext = sp.nx || null;
    G.specWa = sp.wa || 0;
    G.specRdy = sp.rdy || 0;
    G.specOver = sp.ph === 'over' ? 1 : 0;
    G.specPhase = sp.ph || 'play';
    G.specStage = sp.stage || 1;
    G.specLabel = sp.label || '';
    G.specSn = sp.sn || '';
    if (sp.ev && sp.ev.length) {
      if (!G.specLastEv) G.specLastEv = sp.evs || 0;
      for (const ev of sp.ev) {
        if (ev.s > G.specLastEv) { handleSpecEvent(ev); G.specLastEv = ev.s; }
      }
    } else if (sp.evs && !G.specLastEv) G.specLastEv = sp.evs;
  } else if (G.watch) {
    if (snap.specGone) HUD.toast('관전 대상이 접속을 종료했습니다 — 내 구역으로 돌아왔습니다', 'warn');
    G.watch = null; G.specMe = null; G.specNext = null; G.specLastEv = 0;
    G.specWa = 0; G.specOver = 0; G.specPhase = 'play';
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
      if (prevPhase === 'lobby') HUD.banner('MASS DEFENSE', '회색 전장에 유닛을 배치해 길을 막아라!', false, 2600);
      SFX.play('start');
    } else if (G.phase === 'over') {
      HUD.renderResult(G);
      SFX.play(G.me && G.me.vic ? 'win' : 'lose');
    }
  }
  HUD.update(G);
}

// ---------------------------------------------------------------------------
// 이벤트 (내 구역)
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
    case 'focus':
      break;
    case 'afall':
      Renderer.addFx(ev);
      G._fallN = (G._fallN || 0) + 1;
      if (performance.now() - (G._fallT || 0) > 2600) {
        G._fallT = performance.now();
        HUD.toast(`앞줄 유닛이 부서졌습니다 (${G._fallN}기) — 재배치·일점사하세요`, 'warn');
        G._fallN = 0;
      }
      break;
    case 'push':
      HUD.toast(`강제 정리 — 적 ${ev.n}기를 전장 위로 펼쳤습니다`, 'good');
      break;
    case 'dedupe':
      HUD.toast(`중복 정리 — ${ev.n}기 판매 (+${ev.m} 미네랄)`, 'good');
      SFX.play('sell');
      break;
    case 'speed':
      HUD.toast(`배속 ${ev.v}x`, '');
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
      const tag = ev.final ? `FINAL ${ev.n}` : `ROUND ${ev.n}`;
      if (ev.boss) {
        HUD.banner(tag, `${(ev.bosses || []).join(' + ')} 출현!`, true, 2800);
        SFX.play('wave'); SFX.play('boss');
      } else if (ev.mini) {
        HUD.banner(tag, `${ev.name} — 특수 웨이브`, true, 2400);
        SFX.play('wave'); SFX.play('boss');
      } else {
        HUD.banner(tag, ev.name || null, false, 1700);
        SFX.play('wave');
      }
      if (nm) HUD.toast(nm, '');
      Save.write(G, true);
      break;
    }
    case 'clear':
      HUD.toast(`${ev.final ? 'FINAL ' + ev.n : 'ROUND ' + ev.n} 돌파! +${ev.m} 미네랄${ev.tk ? ' · 선택권 🎫' + ev.tk : ''}${ev.cap ? ' · 최대 인구 ' + ev.cap : ''}`, 'good');
      HUD.banner(`${ev.final ? 'FINAL ' + ev.n : 'ROUND ' + ev.n} 돌파!`, '정비 후 [▶ 라운드 시작]을 누르세요', false, 2400);
      SFX.play('clear'); SFX.play('coin');
      Save.write(G, true);
      break;
    case 'pick': {
      const names = (ev.units || []).join(' · ');
      HUD.toast(`${ev.sec}구역 편성 — ${ev.name} (${ev.n}기): ${names}`, 'gold');
      SFX.play('jackpot');
      if (ev.done) {
        HUD.banner('편성 완료!', '1~4구역 4세트 편성 완성 — [▶ ROUND 1 시작]을 누르세요', false, 2600);
        SFX.play('clear');
      } else {
        HUD.toast(`다음은 ${ev.next}구역 차례 — 1 → 2 → 3 → 4 순서`, '');
      }
      Save.write(G, true);
      break;
    }
    case 'gacha': {
      const r = ev.res || {};
      HUD.toast(`🎲 추가 뽑기: ${r.text || ''}`, r.kind === 'hero' || r.kind === 'rare' ? 'gold' : 'good');
      SFX.play(r.kind === 'hero' || r.kind === 'rare' ? 'jackpot' : 'sell');
      if (r.auto) HUD.toast(`섹터가 가득 차 ${r.sec}구역으로 자동 배치했습니다`, '');
      Save.write(G, true);
      break;
    }
    case 'revive':
      HUD.toast(`라운드 돌파 — 전사한 병력 ${ev.n}기 복귀`, 'good');
      break;
    case 'civ':
      HUD.toast(`일꾼 +1 (보유 ${ev.civ})`, 'gold');
      SFX.play('coin');
      break;
    case 'sys':
      if (ev.m) HUD.toast(ev.m, '');
      break;
    case 'dead':
      HUD.banner('생명 건물 파괴', `${G.label} — 기지 함락`, true, 3000);
      SFX.play('lose');
      Save.write(G, true);
      break;
    case 'over':
      HUD.banner(ev.victory ? 'VICTORY' : 'GAME OVER', ev.victory ? 'Final 23 최종 클리어!' : null, !ev.victory, 3200);
      Save.write(G, true);
      break;
    case 'restore':
      HUD.toast(`${ev.stage >= 23 ? 'Final 23' : 'Round ' + ev.stage} 이어하기 — 유닛 ${ev.units || 0}`, 'good');
      HUD.banner(`${ev.stage >= 15 ? 'FINAL 15' : 'ROUND ' + ev.stage}`, '이어서 플레이합니다', false, 2000);
      break;
    case 'start':
      G.lastEv = ev.s;
      break;
  }
}

// 관전 중 상대 구역 이벤트 — 화면 효과만 조용히 재생 (내 HUD·세이브는 건드리지 않는다)
function handleSpecEvent(ev) {
  if (ev.k === 'sh' || ev.k === 'hit' || ev.k === 'boom' || ev.k === 'die' || ev.k === 'leak' ||
      ev.k === 'afall' || ev.k === 'summon' || ev.k === 'move' || ev.k === 'upg' || ev.k === 'sell' || ev.k === 'push') {
    Renderer.addFx(ev);
  }
  if (ev.k === 'sh' && ev.t < 0 && G.specMe) {
    const un = (G.specMe.units || []).find(u => u.id === -ev.t);
    if (un) { un.aim = ev.a; un.shotT = performance.now(); }
  }
}

// 관전 시작/종료
function watchPlayer(id, nick) {
  if (!id) return;
  if (G.me && G.watch && G.watch.id === id) return;
  if (G.me && G.me.i === id) { HUD.toast('내 구역입니다', ''); return; }
  G.buildMode = null; G.sel = null; G.dragSel = null;
  G.zone = 'battle'; G.bld = -1; Renderer.focusZone('battle'); try { HUD.onZoneChanged('battle'); } catch (e) { }
  Net.send({ t: 'spectate', id });
  HUD.toast(`👁 ${nick || ''} 관전 시작 — 내 구역은 일시 대기`, 'good');
}
function watchBack() {
  Net.send({ t: 'spectate', id: null });
  G.watch = null; G.specMe = null; G.specNext = null; G.specLastEv = 0;
  HUD.toast('내 구역으로 돌아왔습니다', 'good');
}
function selectAllToggle() {
  if (G.watch || !G.me) return;
  const units = G.me.units || [];
  if (!units.length) { HUD.toast('선택할 유닛이 없습니다', 'warn'); return; }
  const ids = units.map(u => u.id);
  const sel = selectedIds();
  if (sel.length === ids.length && ids.every(i => sel.includes(i))) G.sel = null;
  else G.sel = { kind: 'unit', ids };
  G.dragUnit = null;
}

// ---------------------------------------------------------------------------
// 입력 — PC: 좌클릭 선택 · 좌드래그 박스 선택 · 우클릭 이동/일점사 · 우드래그 팬
//        모바일: 탭 선택 → 빈 칸 탭 이동 · 적 탭 일점사 · 한 손가락 드래그 팬
// ---------------------------------------------------------------------------
const Input = (() => {
  let pointers = new Map();        // pointerId → { x, y, type }
  let mode = null;                 // 'selbox' | 'pan' | 'rpan' | 'mpan' | 'spacepan' | 'pantouch' | 'unitdrag' | 'pinch' | null
  let moved = 0, lastX = 0, lastY = 0, pinchDist = 0, pinchMid = null, downTime = 0;
  let startPt = null;              // 캔버스 CSS 좌표
  let spaceDown = false;
  const keyPan = { up: 0, down: 0, left: 0, right: 0 };
  const KEY_DIR = { w: 'up', arrowup: 'up', s: 'down', arrowdown: 'down', a: 'left', arrowleft: 'left', d: 'right', arrowright: 'right' };
  const PAN_TILES_PER_SEC = 26;    // 키보드 팬 속도 (타일/초)

  function isTyping(e) {
    const t = e.target;
    if (!t) return false;
    return t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable;
  }

  function init() {
    const cv = document.getElementById('game');
    cv.addEventListener('contextmenu', e => e.preventDefault());

    cv.addEventListener('pointerdown', (e) => {
      cv.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
        const mp = canvasPos(e);
        pinchMid = { x: mp.x, y: mp.y };
        mode = 'pinch'; G.dragSel = null; G.dragUnit = null;
        return;
      }
      moved = 0; lastX = e.clientX; lastY = e.clientY; downTime = performance.now();
      startPt = canvasPos(e);
      const pt = e.pointerType;
      if (pt === 'mouse' && e.button === 2) {
        mode = 'rpan';
      } else if (pt === 'mouse' && e.button === 1) {
        mode = 'mpan';
        e.preventDefault();
      } else if (pt === 'mouse' && e.button === 0 && spaceDown) {
        mode = 'spacepan';
      } else if (pt !== 'mouse') {
        // ---- 모바일 터치 ----
        if (G.zone === 'battle' && G.phase === 'play' && !G.watch && !G.buildMode) {
          const w = Renderer.screenToWorld(startPt.x, startPt.y);
          const hit = nearestSelectedUnit(w.x, w.y, 2.4);   // 2×2 유닛(64px) 판정 반경
          if (hit) { mode = 'unitdrag'; startUnitDrag(hit, w); }
          else mode = 'pantouch';     // 빈 바닥 드래그(10px 이상) = 카메라 팬 · 짧은 탭 = 선택/이동
        } else {
          mode = 'pan';
        }
      } else if (e.button === 0 && !G.buildMode && G.phase === 'play' && !G.watch && G.zone === 'battle') {
        mode = 'selbox';
        G.dragSel = null;
      } else {
        mode = 'pan';
      }
      if (G.buildMode) updateHover(e);
    });

    cv.addEventListener('pointermove', (e) => {
      if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const mp = canvasPos(e);
        // 두 손가락 — 벌리면 확대 / 오므리면 축소(자연 방향 유지) + 두 손가락 중심 이동 = 카메라 팬
        // 핀치 변화량은 0.25배 완만 — Renderer.zoomAt 이 휠(1.025/0.975)의 1/4 감도로 적용한다.
        if (pinchMid && (Math.abs(mp.x - pinchMid.x) > 0.5 || Math.abs(mp.y - pinchMid.y) > 0.5)) Renderer.pan(mp.x - pinchMid.x, mp.y - pinchMid.y);
        if (pinchDist && Math.abs(d - pinchDist) > 1) Renderer.zoomAt(mp.x, mp.y, d > pinchDist ? 1 : -1, 0.25);
        pinchDist = d; pinchMid = mp;
        return;
      }
      if (mode === 'unitdrag') {
        const dx = e.clientX - lastX, dy = e.clientY - lastY;
        moved += Math.abs(dx) + Math.abs(dy);
        lastX = e.clientX; lastY = e.clientY;
        const cur = canvasPos(e);
        const w = Renderer.screenToWorld(cur.x, cur.y);
        const d = G.dragUnit;
        if (d) {
          if (!d.dragging && moved > 6) { d.dragging = true; SFX.play('chat'); }
          if (d.dragging) {
            d.wx = w.x; d.wy = w.y;
            const an = slotAnchor(Math.floor(w.x / 32), Math.floor(w.y / 32));   // 2×2 슬롯 앵커로 스냅
            d.gx = an[0]; d.gy = an[1];
            evalDragUnit(d);
            Renderer.clearHover();
          }
        }
        return;
      }
      if (mode === 'selbox') {
        const dx = e.clientX - lastX, dy = e.clientY - lastY;
        moved += Math.abs(dx) + Math.abs(dy);
        const cur = canvasPos(e);
        if (moved > 7 && startPt) {
          G.dragSel = { x0: startPt.x, y0: startPt.y, x1: cur.x, y1: cur.y };
          Renderer.clearHover();
        }
        lastX = e.clientX; lastY = e.clientY;
        return;
      }
      if (mode === 'pantouch') {
        const dx = e.clientX - lastX, dy = e.clientY - lastY;
        moved += Math.abs(dx) + Math.abs(dy);
        if (moved > 10) {           // 10px 이상 = 카메라 스크롤, 10px 미만 탭은 유닛 선택/이동
          Renderer.pan(dx, dy);
          lastX = e.clientX; lastY = e.clientY;
          Renderer.clearHover();
        }
        return;
      }
      if (mode === 'pan' || mode === 'rpan' || mode === 'mpan' || mode === 'spacepan') {
        const dx = e.clientX - lastX, dy = e.clientY - lastY;
        moved += Math.abs(dx) + Math.abs(dy);
        if (moved > (mode === 'pan' && e.pointerType !== 'mouse' ? 10 : 7)) {
          Renderer.pan(dx, dy);
          lastX = e.clientX; lastY = e.clientY;
          Renderer.clearHover();
        } else if (mode === 'mpan' || mode === 'spacepan') {
          Renderer.pan(dx, dy); lastX = e.clientX; lastY = e.clientY;
        }
      }
      updateZoneHover(e);
      if (G.buildMode) updateHover(e);
    });

    const up = (e) => {
      if (!pointers.has(e.pointerId)) return;
      pointers.delete(e.pointerId);
      if (pointers.size > 0) { pinchDist = 0; pinchMid = null; return; }
      const m = mode; mode = null;
      pinchDist = 0; pinchMid = null;
      if (m === 'unitdrag') {
        const d = G.dragUnit;
        if (d && d.dragging) { finishUnitDrag(e); return; }
        G.dragUnit = null;
        if (moved <= 10 && performance.now() - downTime < 600) tap(e);
        return;
      }
      if (m === 'selbox') {
        if (G.dragSel) {
          const d = G.dragSel; G.dragSel = null;
          boxSelect(d, e.shiftKey);
        } else if (moved <= 7 && performance.now() - downTime < 600) {
          tap(e);
        } else { G.dragSel = null; }
      } else if (m === 'rpan') {
        if (moved <= 7 && performance.now() - downTime < 600) rightClick(e);
      } else if (m === 'mpan' || m === 'spacepan') {
        if (moved <= 5 && performance.now() - downTime < 500) tap(e);
      } else if (m === 'pantouch') {
        if (moved <= 10 && performance.now() - downTime < 600) tap(e);
      } else if (moved <= 7 && performance.now() - downTime < 600) {
        tap(e);
      }
    };
    cv.addEventListener('pointerup', up);
    cv.addEventListener('pointercancel', (e) => { pointers.delete(e.pointerId); mode = null; G.dragSel = null; G.dragUnit = null; pinchDist = 0; pinchMid = null; });

    cv.addEventListener('wheel', (e) => {
      e.preventDefault();
      const r = cv.getBoundingClientRect();
      // 회전(land-rot) 모드에서도 캔버스 좌표로 변환해 줌 기준점 유지
      const cp = canvasPos(e);
      // 휠 확대/축소 방향 반전(사용자 요청): 위로 스크롤(deltaY<0) = 축소 · 아래로 스크롤(deltaY>0) = 확대
      // Renderer.zoomAt 은 delta>0 = 확대(×1.025) · delta<0 = 축소(×0.975) — 미세하고 부드러운 감도.
      Renderer.zoomAt(cp.x, cp.y, e.deltaY);
      if (G.buildMode) updateHover(e);
    }, { passive: false });

    window.addEventListener('keydown', (e) => {
      if (isTyping(e)) return;
      if (!G.joinedOnce) return;
      const k = e.key.toLowerCase();
      // ---- WASD / 방향키 카메라 팬 (채팅 입력창 포커스 중에는 위 isTyping 으로 비활성화) ----
      if (k === ' ') { spaceDown = true; e.preventDefault(); return; }
      const dir = KEY_DIR[k];
      if (dir) {
        const wasd = (k === 'w' || k === 'a' || k === 's' || k === 'd');
        if (!wasd || G.zone === 'battle') {
          keyPan[dir] = 1;
          e.preventDefault();
          if (G.zone === 'battle' || k.startsWith('arrow')) return;
        }
      }
      // 5.0 구역 전환 단축키: 1 = ⚔️ 방어 전장 · 2 = 💠 유닛 선택 · 3 = 🏛️ 업그레이드
      const zk = { '1': 'battle', '2': 'select', '3': 'upgrade' };
      if (k in zk) { setZone(zk[k]); e.preventDefault(); return; }
      // 건물을 고른 업그레이드 구역에서 Z = 첫 번째 업그레이드(공격력) · X = 두 번째(방어력)
      if (G.zone === 'upgrade' && G.bld >= 0 && (k === 'z' || k === 'x')) {
        const blds = G.blds || HUD.BLD_FALLBACK;
        const b = blds[G.bld] || HUD.BLD_FALLBACK[G.bld];
        const kind = b && b.ups ? b.ups[k === 'z' ? 0 : 1] : null;
        if (kind) G.doCommand({ k: 'up', kind });
        e.preventDefault();
        return;
      }
      if (k === 'm') { G.doCommand({ k: 'move' }); e.preventDefault(); return; }
      if (k === 'f' && G.phase === 'play') { selectAllToggle(); e.preventDefault(); return; }
      if (k === 'a' && G.phase === 'play' && G.zone !== 'battle') { selectAllToggle(); e.preventDefault(); return; }
      if (k === 'p' && G.phase === 'play') { G.doCommand({ k: 'push' }); e.preventDefault(); return; }
      if (k === 'q' && G.phase === 'play') { G.doCommand({ k: 'gacha', kind: 'unit', sec: G.gachaSec }); e.preventDefault(); return; }
      if ((k === 's' && G.zone !== 'battle' || k === 'delete' || k === 'backspace') && G.phase === 'play') { G.doCommand({ k: 'sell' }); e.preventDefault(); return; }
      if (k === 'enter' && G.phase === 'play' && !G.waveActive && G.me && G.me.al) {
        G.doCommand({ k: 'start' });
        e.preventDefault();
        return;
      }
      if (k === 'escape') {
        if (G.buildMode) { G.buildMode = null; HUD.hint(''); }
        else if (G.sel) G.sel = null;
      } else if (k === 't') HUD.toggleRank();
      else if (k === 'tab') {
        const order = ['battle', 'select', 'upgrade'];
        setZone(order[(order.indexOf(G.zone) + 1) % order.length]);
        e.preventDefault();
      }
    });
    window.addEventListener('keyup', (e) => {
      const k = e.key.toLowerCase();
      if (k === ' ') { spaceDown = false; return; }
      const dir = KEY_DIR[k];
      if (dir) keyPan[dir] = 0;
    });
    window.addEventListener('blur', () => { spaceDown = false; keyPan.up = keyPan.down = keyPan.left = keyPan.right = 0; });
  }

  /** 매 프레임 호출 — 방향키 / WASD 를 누르고 있는 동안 전투 전장 카메라를 부드럽게 팬한다 */
  function tick(dt) {
    if (G.zone !== 'battle') return;
    const hx = (keyPan.right ? 1 : 0) - (keyPan.left ? 1 : 0);
    const hy = (keyPan.down ? 1 : 0) - (keyPan.up ? 1 : 0);
    if (!hx && !hy) return;
    const sp = PAN_TILES_PER_SEC * 32 * dt;
    Renderer.panTiles(hx * sp, hy * sp);
  }

  function canvasPos(e) {
    return View.canvasPoint(document.getElementById('game'), e.clientX, e.clientY);
  }

  /** 유닛 선택(비콘) / 업그레이드(건물) 구역 호버 판정 */
  function updateZoneHover(e) {
    if (G.watch) { G.hoverSel = null; G.hoverBld = -1; return; }
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const zn = Renderer.zoneAtWorld(w.x, w.y);
    if (zn === 'select') {
      G.hoverSel = Renderer.beaconAt(w.x, w.y, G.sets);
      G.hoverBld = -1;
    } else if (zn === 'upgrade') {
      G.hoverSel = null;
      G.hoverBld = Renderer.buildingAt(w.x, w.y);
      if (G.hoverBld == null) G.hoverBld = -1;
    } else { G.hoverSel = null; G.hoverBld = -1; }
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
    const tx = wx / 32, ty = wy / 32;
    let best = null, bd = rad * rad;
    for (const u of (G.me && G.me.units) || []) {
      const d2 = (tx - u.x) ** 2 + (ty - u.y) ** 2;   // 2×2 슬롯 중심(ax+1, ay+1) 기준
      if (d2 <= bd) { const s = unitSlot(u); bd = d2; best = { gx: s[0], gy: s[1], unit: u }; }
    }
    return best;
  }

  /** 선택된 유닛 중 터치 지점 근처의 유닛 (넉넉한 판정 반경 — 드래그 앤 드롭 시작용) */
  function nearestSelectedUnit(wx, wy, rad) {
    const ids = new Set(selectedIds());
    if (!ids.size) return null;
    const tx = wx / 32, ty = wy / 32;
    let best = null, bd = rad * rad;
    for (const u of (G.me && G.me.units) || []) {
      if (!ids.has(u.id)) continue;
      const d2 = (tx - u.x) ** 2 + (ty - u.y) ** 2;
      if (d2 <= bd) { bd = d2; best = u; }
    }
    return best;
  }

  function pickMonster(wx, wy, rad) {
    const tx = wx / 32, ty = wy / 32;
    let best = null, bd = rad * rad;
    for (const m of (G.me && G.me.monsters) || []) {
      const mx = m.dispX != null ? m.dispX : m.x, my = m.dispY != null ? m.dispY : m.y;
      const r = rad * ((m.sc || 1) > 1.05 ? 1.7 : 1);
      const d2 = (tx - mx) ** 2 + (ty - my) ** 2;
      if (d2 <= r * r && d2 <= bd) { bd = d2; best = m; }
    }
    return best;
  }

  function selectUnits(ids, add) {
    const set = new Set(add ? selectedIds() : []);
    ids.forEach(i => set.add(i));
    const arr = [...set];
    G.sel = arr.length ? { kind: 'unit', ids: arr } : null;
    G.dragUnit = null;
  }

  function moveUnitsTo(ids, gx, gy) {
    const [ax, ay] = slotAnchor(gx, gy);   // 2×2 슬롯 앵커
    const ts = tileSector(ax, ay);
    if (ts >= 1) {
      const incoming = movingFromOtherSecs(ids, ts);
      const cnt = secCounts()[ts - 1] || 0;
      if (incoming > 0 && cnt + incoming > secCap()) {
        HUD.toast(`섹터 ${ts}: 자리가 부족합니다 (${cnt}/${secCap()}, 이동 ${incoming}기) — 다른 섹터로 이동하거나 판매로 자리를 확보하세요`, 'warn');
        SFX.play('err'); return;
      }
      if (ts !== G.sector) G.sector = ts;
    }
    Net.send({ t: 'move', ids, x: ax, y: ay });
    SFX.play('chat');
  }

  // ---- 모바일 드래그 앤 드롭 (선택된 유닛을 손가락으로 직접 끌어다 놓기) ----
  function startUnitDrag(u, w) {
    const ids = selectedIds().slice();
    const s0 = unitSlot(u);
    const gx = Math.floor(w.x / 32), gy = Math.floor(w.y / 32);
    const an = slotAnchor(gx, gy);
    G.dragUnit = { ids, key: u.key, sx: s0[0], sy: s0[1],
      wx: w.x, wy: w.y, gx: an[0], gy: an[1], ok: false, kind: '', dragging: false };
    evalDragUnit(G.dragUnit);
  }

  function evalDragUnit(d) {
    const gx = d.gx, gy = d.gy;
    const inb = gx >= 0 && gy >= 0 && gx < MAP_GX && gy < MAP_GY;
    if (!inb || !G.buildable || !G.buildable[gy] || !G.buildable[gy][gx]
        || !G.buildable[gy][gx + 1] || !G.buildable[gy + 1] || !G.buildable[gy + 1][gx + 1]) { d.ok = false; d.kind = ''; return; }
    if (gx === d.sx && gy === d.sy) { d.ok = false; d.kind = 'same'; return; }
    const selSet = new Set(d.ids);
    const occ = unitAtSlot(gx, gy);
    if (occ && selSet.has(occ.id)) { d.ok = false; d.kind = 'same'; return; }
    const ts = tileSector(gx, gy);
    if (!ts) { d.ok = false; d.kind = ''; return; }
    if (occ) {
      const os = unitSlot(occ);
      if (d.ids.length > 1 || tileSector(os[0], os[1]) !== ts) { d.ok = false; d.kind = 'occupied'; return; }
      d.ok = true; d.kind = 'swap'; d.swapId = occ.id; return;      // 같은 섹터 안 자리 바꾸기
    }
    const incoming = movingFromOtherSecs(d.ids, ts);
    if (incoming > 0 && (secCounts()[ts - 1] || 0) + incoming > secCap()) { d.ok = false; d.kind = 'full'; return; }
    d.ok = true; d.kind = 'move'; d.swapId = 0;
  }

  function finishUnitDrag(e) {
    const d = G.dragUnit; G.dragUnit = null;
    if (!d) return;
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const an = slotAnchor(Math.floor(w.x / 32), Math.floor(w.y / 32));
    d.gx = an[0]; d.gy = an[1];
    evalDragUnit(d);
    if (d.gx === d.sx && d.gy === d.sy) return;          // 제자리 = 취소
    if (!d.ok) {
      if (d.kind === 'occupied') { HUD.toast('이미 유닛이 있습니다 — 빈 슬롯으로 끌어다 놓으세요', 'warn'); SFX.play('err'); }
      else if (d.kind === 'full') { HUD.toast(`섹터 ${tileSector(d.gx, d.gy)}: 자리가 부족합니다 — 다른 섹터로 이동하거나 판매로 자리를 확보하세요`, 'warn'); SFX.play('err'); }
      else if (d.kind === '' && (d.gx !== d.sx || d.gy !== d.sy)) { HUD.toast('유닛은 1~4번 코너 섹터(초록 슬롯)로만 이동할 수 있습니다', 'warn'); SFX.play('err'); }
      return;
    }
    // 자리 바꾸기(스왑)도 단일 move 명령으로 — 서버가 같은 섹터의 다른 유닛과 자리를 맞바꿔 준다
    moveUnitsTo(d.ids, d.gx, d.gy);
    if (d.kind === 'swap') SFX.play('unit', { key: d.key });
  }

  function focusUnits(ids, mon) {
    Net.send({ t: 'focus', ids, mid: mon.id });
    HUD.toast(`일점사 — 선택한 ${ids.length}기가 적을 집중 공격!`, 'good');
    SFX.play('cannon');
  }

  function boxSelect(d, add) {
    if (G.watch || G.zone !== 'battle') return;
    const a = Renderer.screenToWorld(Math.min(d.x0, d.x1), Math.min(d.y0, d.y1));
    const b = Renderer.screenToWorld(Math.max(d.x0, d.x1), Math.max(d.y0, d.y1));
    const x0 = a.x / 32, y0 = a.y / 32, x1 = b.x / 32, y1 = b.y / 32;
    const ids = [];
    for (const u of (G.me && G.me.units) || []) {
      if (u.x >= x0 && u.x <= x1 && u.y >= y0 && u.y <= y1) ids.push(u.id);
    }
    if (ids.length) selectUnits(ids, add);
    else if (!add) G.sel = null;
  }

  function rightClick(e) {
    if (G.watch || G.phase !== 'play' || !G.me || !G.me.al) return;
    if (G.buildMode) { G.buildMode = null; HUD.hint(''); return; }
    const ids = selectedIds();
    if (!ids.length) return;
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    if (Renderer.zoneAtWorld(w.x, w.y) !== 'battle') return;
    const mon = pickMonster(w.x, w.y, 0.75);
    if (mon) { focusUnits(ids, mon); return; }
    const pick = pickTile(w.x, w.y, 0.6);
    const an = slotAnchor(pick.gx, pick.gy);
    if (G.buildable && G.buildable[an[1]] && G.buildable[an[1]][an[0]] && G.buildable[an[1] + 1] && G.buildable[an[1] + 1][an[0] + 1]) moveUnitsTo(ids, an[0], an[1]);
    else HUD.toast('이동할 수 없는 지형입니다 (코너 섹터 1~4 녹색 정사각형으로만 이동)', 'warn');
  }

  function updateHover(e) {
    if (G.buildMode == null || G.watch) { Renderer.clearHover(); return; }
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    const { gx, gy } = Renderer.putHover(w.x, w.y);
    const h = Renderer.hover;
    let ok = true, why = '';
    const inb = gx >= 0 && gy >= 0 && gx < MAP_GX && gy < MAP_GY;
    const atEntrance = inb && ((gx === MAP.SPAWN[0] && gy === MAP.SPAWN[1]) || (gx === MAP.EXIT[0] && gy === MAP.EXIT[1]));
    const slotOk = (x2, y2) => G.buildable && G.buildable[y2] && G.buildable[y2][x2]
      && G.buildable[y2][x2 + 1] && G.buildable[y2 + 1] && G.buildable[y2 + 1][x2 + 1];
    if (!inb) { ok = false; why = '맵 밖입니다'; }
    else if (G.buildMode.kind === 'unit' || G.buildMode.kind === 'move') {
      if (atEntrance) { ok = false; why = '입구·코어 바로 위에는 세울 수 없습니다'; }
      else if (!slotOk(gx, gy)) { ok = false; why = '코너 섹터(1~4번 녹색 정사각형) 2×2 자리에만 배치·이동할 수 있습니다'; }
      else if (G.myUnitsAt.has(gx + ',' + gy)) { ok = false; why = '이미 유닛이 있습니다'; }
      else if (G.buildMode.kind === 'unit' && G.me && G.me.m < G.buildMode.cost) { ok = false; why = '미네랄이 부족합니다'; }
      else if (G.buildMode.kind === 'unit' && G.me && G.me.sup >= G.me.supm) { ok = false; why = '인구수가 가득 찼습니다'; }
      else {
        const sec = tileSector(gx, gy);
        if (sec && secFull(sec)) {
          const cnt = secCounts()[sec - 1] || 0, cap = secCap();
          if (G.buildMode.kind === 'move' && movingFromOtherSecs(G.buildMode.ids || [], sec) === 0) { /* 같은 섹터 내 이동은 허용 */ }
          else { ok = false; why = G.buildMode.kind === 'move'
            ? `섹터 ${sec}: 자리가 부족합니다 (${cnt}/${cap}) — 다른 섹터로 이동하세요`
            : `섹터 ${sec}: 가득 찼습니다 (${cnt}/${cap}) — 다른 섹터를 선택하세요`; }
        }
      }
    } else {
      ok = false; why = '배치할 수 없습니다';
    }
    h.ok = ok;
    const secH = tileSector(gx, gy);
    const secMsg = secH ? `섹터 ${secH} (${(secCounts()[secH - 1] || 0)}/${secCap()})` : '';
    HUD.hint(ok ? (G.buildMode.kind === 'move'
      ? `${G.buildMode.name} 재배치 — ${secMsg} 2×2 슬롯으로 이동`
      : `${G.buildMode.name} — ${secMsg} 2×2 슬롯에 배치 (클릭/터치) · 앞줄일수록 확실한 길막`) : why, !ok);
  }

  function tap(e) {
    if (G.watch) { HUD.toast('관전 중에는 조작할 수 없습니다 — [내 구역으로 돌아가기]', 'warn'); return; }
    const touch = e.pointerType && e.pointerType !== 'mouse';
    const { x, y } = canvasPos(e);
    const w = Renderer.screenToWorld(x, y);
    // ---- 5.0 3구역: 💠 유닛 선택(비콘) · 🏛️ 업그레이드(건물) 구역 클릭 ----
    const zn = Renderer.zoneAtWorld(w.x, w.y);
    if (zn === 'select') {
      const bp = Renderer.beaconAt(w.x, w.y, G.sets);
      if (G.me && (G.me.pkx || 0) === 0) {
        if (bp) setGachaSec(bp.sec);
        else HUD.toast('비콘을 클릭해 추가 뽑기를 받을 섹터(1~4구역)를 고르세요 — 커맨드 카드 🎯 대상 변경도 가능', '');
        return;
      }
      if (bp) doPick(bp.sec, bp.set);
      else HUD.toast('파란 비콘(또는 아래 세트 카드)을 클릭해 유닛 세트를 고르세요', '');
      return;
    }
    if (zn === 'upgrade') {
      const bi = Renderer.buildingAt(w.x, w.y);
      if (bi != null) { setBld(bi); SFX.play('unit', { key: 'marine' }); }
      return;
    }
    if (zn === null) { G.sel = null; return; }
    const pick = pickTile(w.x, w.y, touch ? 1.35 : 1.0);
    const gx0 = pick.gx, gy0 = pick.gy;
    const gx = gx0 - (((gx0 % 2) + 2) % 2), gy = gy0 - (((gy0 % 2) + 2) % 2);   // 2×2 슬롯 앵커 스냅
    const inb = gx >= 0 && gy >= 0 && gx < MAP_GX && gy < MAP_GY;
    const slotOk = (x2, y2) => G.buildable && G.buildable[y2] && G.buildable[y2][x2]
      && G.buildable[y2][x2 + 1] && G.buildable[y2 + 1] && G.buildable[y2 + 1][x2 + 1];
    if (!inb) {
      const near0 = nearestUnitTile(w.x, w.y, touch ? 2.4 : 1.5);
      if (near0) { selectUnits([near0.unit.id], e.shiftKey); SFX.play('unit', { key: near0.unit.key }); }
      else G.sel = null;
      return;
    }

    // ---- 배치/재배치 모드 (상점에서 유닛 고른 뒤 / 재배치 버튼) ----
    if (G.buildMode && (G.buildMode.kind === 'unit' || G.buildMode.kind === 'move')) {
      let tx = gx, ty = gy;
      if (!slotOk(tx, ty)) {
        let found = null, bd = 2.6 * 2.6;
        for (let dy = -2; dy <= 2; dy += 2) for (let dx = -2; dx <= 2; dx += 2) {
          const x2 = gx + dx, y2 = gy + dy;
          if (x2 < 0 || y2 < 0 || x2 + 1 >= MAP_GX || y2 + 1 >= MAP_GY) continue;
          if (!slotOk(x2, y2)) continue;
          const d2 = (w.x / 32 - (x2 + 1)) ** 2 + (w.y / 32 - (y2 + 1)) ** 2;
          if (d2 <= bd) { bd = d2; found = { x: x2, y: y2 }; }
        }
        if (found) { tx = found.x; ty = found.y; }
      }
      const atEnt = (tx === MAP.SPAWN[0] && ty === MAP.SPAWN[1]) || (tx === MAP.EXIT[0] && ty === MAP.EXIT[1]);
      if (atEnt) { HUD.toast('입구·코어 바로 위에는 세울 수 없습니다', 'warn'); SFX.play('err'); return; }
      if (!slotOk(tx, ty)) {
        const s0 = slotAnchor(gx0, gy0);
        const isFloor = G.walkable && G.walkable[s0[1]] && G.walkable[s0[1]][s0[0]];
        HUD.toast(isFloor ? '유닛은 1~4번 코너 섹터(녹색 정사각형) 2×2 자리에만 배치할 수 있습니다' : '회색 절벽 벽에는 놓을 수 없습니다', 'warn');
        SFX.play('err'); return;
      }
      const tSec = tileSector(tx, ty);
      if (G.buildMode.kind === 'unit') {
        if (G.myUnitsAt.has(tx + ',' + ty)) { HUD.toast('이미 유닛이 있습니다', 'warn'); SFX.play('err'); return; }
        if (tSec && secFull(tSec)) {
          HUD.toast(`섹터 ${tSec}: 가득 찼습니다 (${secCounts()[tSec - 1]}/${secCap()}) — 다른 섹터를 선택하세요`, 'warn');
          SFX.play('err'); return;
        }
        if (tSec) G.sector = tSec;
        Net.send({ t: 'summon', k: G.buildMode.key, x: tx, y: ty });
        G.buildMode = null; HUD.hint('');
        return;
      }
      // move
      const selSet = new Set(G.buildMode.ids || []);
      const occT = unitAtSlot(tx, ty);
      const occupiedByOther = !!(occT && !selSet.has(occT.id));
      if (occupiedByOther) { HUD.toast('이미 유닛이 있습니다', 'warn'); SFX.play('err'); return; }
      const mvIds = G.buildMode.ids || [];
      const incoming = movingFromOtherSecs(mvIds, tSec);
      if (incoming > 0 && (secCounts()[tSec - 1] || 0) + incoming > secCap()) {
        HUD.toast(`섹터 ${tSec}: 자리가 부족합니다 (${secCounts()[tSec - 1] || 0}/${secCap()}, 이동 ${incoming}기) — 다른 섹터로 이동하세요`, 'warn');
        SFX.play('err'); return;
      }
      if (tSec) G.sector = tSec;
      Net.send({ t: 'move', ids: mvIds, x: tx, y: ty });
      G.buildMode = null; HUD.hint('');
      return;
    }

    // ---- 1) 아군 유닛 탭 → 선택 (모바일은 넉넉한 터치 판정 반경 — 2×2 유닛은 1타일 판정 반경 2.4/1.5)
    //  선택이 있을 때는 '인접한 목적지 슬롯' 탭이 유닛 자체 탭보다 가까우면 이동/스왑을 우선한다 (인접 칸 터치 보정)
    let own = nearestUnitTile(w.x, w.y, touch ? 2.4 : 1.5);
    if (own && selectedIds().length) {
      const destOk = slotOk(gx, gy)
        && !(own.gx === gx && own.gy === gy);
      const dTile = Math.hypot(w.x / 32 - (gx + 1), w.y / 32 - (gy + 1));
      const dUnit = Math.hypot(w.x / 32 - own.unit.x, w.y / 32 - own.unit.y);
      if (destOk && dTile < dUnit) own = null;
    }
    if (own) {
      if (e.shiftKey) {
        const cur = new Set(selectedIds());
        if (cur.has(own.unit.id)) cur.delete(own.unit.id); else cur.add(own.unit.id);
        G.sel = cur.size ? { kind: 'unit', ids: [...cur] } : null;
      } else {
        selectUnits([own.unit.id], false);
      }
      SFX.play('unit', { key: own.unit.key });
      return;
    }

    // ---- 2) 선택된 유닛이 있으면: 적 탭 = 일점사 / 빈 섹터 슬롯 탭 = 이동 ----
    const ids = selectedIds();
    if (ids.length) {
      const mon = pickMonster(w.x, w.y, touch ? 1.25 : 0.75);
      if (mon) { focusUnits(ids, mon); return; }
      if (slotOk(gx, gy)) {
        const occ = unitAtSlot(gx, gy);
        if (occ && !ids.includes(occ.id) && ids.length === 1) {
          // 같은 섹터 안 다른 유닛 슬롯 탭 → 자리 바꾸기(스왑) — 단일 move 명령으로 서버가 맞바꾼다
          const su = (G.me.units || []).find(u => u.id === ids[0]);
          if (su && unitSector(su) === tileSector(gx, gy)) {
            moveUnitsTo([ids[0]], gx, gy);
            SFX.play('unit', { key: su.key });
            return;
          }
        }
        if (occ && !ids.includes(occ.id)) { HUD.toast('이미 유닛이 있습니다 — 빈 슬롯을 탭하세요', 'warn'); SFX.play('err'); return; }
        moveUnitsTo(ids, gx, gy); return;
      }
      G.sel = null;      // 벽·입구 주변 등으로 탭 → 선택 해제
      return;
    }
    G.sel = null;
  }

  return { init, tick };
})();

// ---------------------------------------------------------------------------
// 루프
// ---------------------------------------------------------------------------
let lastT = 0;
function interpMonsters(list) {
  for (const m of list) {
    const tx = (m.x || 0) + (m.vx || 0) * 0.06;
    const ty = (m.y || 0) + (m.vy || 0) * 0.06;
    const k = Math.min(1, (lastT ? 0.016 : 0.016) * 13);
    m.dispX += (tx - m.dispX) * k;
    m.dispY += (ty - m.dispY) * k;
  }
}
function loop(ts) {
  const t = ts / 1000;
  const dt = Math.min(0.06, lastT ? t - lastT : 0.016);
  lastT = t;
  if (G.me) {
    for (const m of (G.me.monsters || [])) {
      const tx = (m.x || 0) + (m.vx || 0) * 0.06;
      const ty = (m.y || 0) + (m.vy || 0) * 0.06;
      const k = Math.min(1, dt * 13);
      m.dispX += (tx - m.dispX) * k;
      m.dispY += (ty - m.dispY) * k;
    }
  }
  if (G.specMe) {
    for (const m of (G.specMe.monsters || [])) {
      const tx = (m.x || 0) + (m.vx || 0) * 0.06;
      const ty = (m.y || 0) + (m.vy || 0) * 0.06;
      const k = Math.min(1, dt * 13);
      m.dispX += (tx - m.dispX) * k;
      m.dispY += (ty - m.dispY) * k;
    }
  }
  Input.tick(dt);
  Renderer.draw(G, t, dt);
  G._frames = (G._frames || 0) + 1;
  if (!G._fpsT || t - G._fpsT > 0.5) {
    G._fps = Math.round((G._frames || 0) / (t - (G._fpsT || t - 0.5)));
    G._fpsT = t; G._frames = 0; debugPanel();
    Renderer.adaptQuality(G._fps, G.me && G.me.monsters ? G.me.monsters.length : 0);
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
  el.innerHTML = `fps ${G._fps || 0} · ${G.phase} · ${G.label} · 몬스터 ${mo} · 유닛 ${un} · HP ${me ? Math.ceil(me.l) : 0}`
    + `${G.watch ? ' · 👁 ' + G.watch.n : ''}`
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
  View.init(() => { try { HUD.onView(); } catch (e) { } });
  Renderer.init();
  HUD.init({
    onJoin: (profile, save) => {
      View.enterLandscape();
      G.pendingSave = save;
      Net.best = Save.best();
      Net.connect(profile, { best: Save.best() });
    },
    onCmd: (c) => G.doCommand(c),
    onWatch: (id, nick) => watchPlayer(id, nick),
    onWatchBack: () => watchBack(),
    onSelectAll: () => selectAllToggle(),
    onSector: (n) => setSector(n),
    onZone: (z) => setZone(z),
    onSectorChip: (sec) => {
      // ⚔️ 방어 전장에서는 1~4구역 칩 = 해당 섹터 중심으로 카메라 부드럽게 점프
      if (G.zone === 'battle') { Renderer.focusSector(sec, true); return; }
      if (G.me && (G.me.pkx || 0) === 0) { setGachaSec(sec); setZone('select'); }
      else setZone('select');
    },
    onPick: (sec, set) => doPick(sec, set),
    onBld: (i) => setBld(i),
    onChat: (text) => { if (!Net.sendChat(text)) HUD.toast('메시지를 보낼 수 없습니다', 'warn'); },
    onChatRead: () => { G.chatUnread = 0; HUD.setChatUnread(0); },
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
  HUD.onView();

  Net.onJoined = (msg) => {
    G.joinedOnce = true;
    HUD.hideLobby();
    HUD.el.joinBtn.disabled = false;
    HUD.el.continueBtn.disabled = false;
    HUD.el.joinBtn.textContent = '게임 입장';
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

  // 미니맵 3패널 — ⚔️ 전장 패널 클릭·드래그 = 카메라 즉시 이동 · 💠/🏛️ 패널 클릭 = 해당 구역 전환
  const miniEl = document.getElementById('minimap');
  if (miniEl) {
    let miniBattleDrag = false, miniDownPanel = null;
    const miniPx = (e) => {
      const r = miniEl.getBoundingClientRect();
      return { x: (e.clientX - r.left) * miniEl.width / Math.max(1, r.width), y: (e.clientY - r.top) * miniEl.height / Math.max(1, r.height) };
    };
    const gotoMiniBattle = (p) => {
      const t = Renderer.minimapBattleTile(p.x, p.y);
      Renderer.centerOnWorld(t.tx * 32, t.ty * 32, null, false);
    };
    miniEl.addEventListener('pointerdown', (e) => {
      try { miniEl.setPointerCapture(e.pointerId); } catch (x) { }
      const p = miniPx(e);
      const panel = Renderer.minimapPanelAt(p.x, p.y);
      miniDownPanel = panel; miniBattleDrag = (panel === 'battle');
      if (panel === 'battle') {
        if (G.zone !== 'battle') setZone('battle');
        gotoMiniBattle(p);
        e.preventDefault();
      }
    });
    miniEl.addEventListener('pointermove', (e) => {
      if (!miniBattleDrag) return;
      const p = miniPx(e);
      if (Renderer.minimapPanelAt(p.x, p.y) === 'battle') gotoMiniBattle(p);
    });
    const miniUp = (e) => {
      const p = miniPx(e);
      const panel = Renderer.minimapPanelAt(p.x, p.y) || miniDownPanel;
      if (!miniBattleDrag && panel) setZone(panel);
      miniBattleDrag = false; miniDownPanel = null;
    };
    miniEl.addEventListener('pointerup', miniUp);
    miniEl.addEventListener('pointercancel', () => { miniBattleDrag = false; miniDownPanel = null; });
  }
  Input.init();
  // 브라우저 자동재생 정책 — 첫 클릭/터치/키 입력에서 AudioContext 를 깨우고 BGM 시작
  const kickAudio = () => { try { SFX.ensure(); } catch (e) { } };
  window.addEventListener('pointerdown', kickAudio, { once: true, capture: true });
  window.addEventListener('keydown', kickAudio, { once: true, capture: true });
  requestAnimationFrame(loop);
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
  ni.addEventListener('focus', () => View.setHold(true));
  ni.addEventListener('blur', () => View.setHold(false));

  if (/[?&]continue=1/.test(location.search) && Save.stage() >= 1) {
    setTimeout(() => HUD.el.continueBtn.click(), 300);
  }

  window.G = G; window.HUD = HUD; window.Renderer = Renderer; window.Net = Net;
  window.SFX = SFX; window.MAP = MAP; window.ART = ART; window.Save = Save;
  window.SHOP_KEYS = SHOP_KEYS; window.View = View;
  window.__watchPlayer = watchPlayer; window.__watchBack = watchBack;
  window.__setZone = setZone; window.__doPick = doPick; window.__setBld = setBld; window.__setGachaSec = setGachaSec;
  G.setSector = (n) => setSector(n); G.secFull = secFull; G.tileSector = tileSector;
  G.setZone = setZone; G.doPick = doPick; G.setBld = setBld; G.setGachaSec = setGachaSec;

  document.addEventListener('visibilitychange', () => { if (!document.hidden) SFX.ensure(); });
});
