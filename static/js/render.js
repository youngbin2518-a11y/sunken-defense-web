/* =========================================================================
   render.js — XY 성큰디펜스 렌더러 (애쉬월드 오픈 전장 / 아군 / 몬스터 / 미니맵)
   ========================================================================= */
'use strict';

const SHOP_KEYS = ['zergling', 'marine', 'zealot', 'firebat', 'vulture', 'hydralisk', 'dragoon', 'goliath',
  'ghost', 'mutalisk', 'darktemplar', 'hightemplar', 'tank', 'lurker', 'reaver', 'archon', 'guardian',
  'torrasque', 'rayner', 'kerrigan', 'battlecruiser'];
const TAU = Math.PI * 2;
const SPAWN_PT = [MAP.SPAWN[0] + 0.5, MAP.SPAWN[1] + 0.5];
const EXIT_PT = [MAP.EXIT[0] + 0.5, MAP.EXIT[1] + 0.5];
/* 5.0 3구역 — 업그레이드 라벨/레벨 조회 · 미니맵 3패널 좌표 */
const UPG_LABEL_KO = { weapon: '공격력', crit: '화력', armor: '방어력', vital: '체력', adrenal: '공속', special: '특수', supply: '인구', buff: '보급' };
function upLvOf(me, k) {
  if (!me) return 0;
  return k === 'weapon' ? (me.wp || 0) : k === 'crit' ? (me.cr || 0) : k === 'armor' ? (me.ar || 0)
    : k === 'vital' ? (me.vit || 0) : k === 'adrenal' ? (me.ad || 0) : k === 'special' ? (me.spx || 0)
      : k === 'supply' ? (me.supl || 0) : k === 'buff' ? (me.bf || 0) : 0;
}
/* 미니맵 3패널 (380×250 캔버스) — ⚔️ 방어 전장(76×70 비율) · 💠 유닛 선택(1|2·3|4) · 🏛️ 업그레이드 건물 */
const MINI_PANELS = {
  battle:  { x: 6,   y: 24,  w: 168, h: 155 },
  select:  { x: 216, y: 24,  w: 158, h: 100 },
  upgrade: { x: 216, y: 134, w: 86,  h: 64 },
};
function roundRect(g, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  g.beginPath();
  g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r);
  g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  g.lineTo(x + r, y + h); g.quadraticCurveTo(x, y + h, x, y + h - r);
  g.lineTo(x, y + r); g.quadraticCurveTo(x, y, x + r, y);
  g.closePath();
}
/* 서버가 적의 실제 좌표(x,y)를 내려주므로 클라이언트는 속도 시뮬레이션 없이
   부드럽게 보간만 한다 (광폭 통로의 횡대 이동을 그대로 재현). */

const Renderer = (() => {
  let cv = null, ctx = null, cw = 0, ch = 0, dpr = 1;
  let dprCap = 2, qChanged = 0, qSlow = 0, qFast = 0;   // 적응형 해상도
  let camX = MAP.ZW / 2, camY = MAP.ZH / 2, zoomF = 1;
  let camTween = null;        // 카메라 부드러운 이동 { x0,y0,z0, x,y,z, t0, dur }
  let lastBattle = null;      // 마지막 전투 구역 카메라 { x, y, zoom } — 구역 왕복 시 복원
  let fx = [], texts = [], parts = [];
  let hover = { x: -1, y: -1, ok: false };
  let leakFlash = 0;          // 화면 흔들림(shake)은 사용자 요청으로 제거 — 피격 시 붉은 테두리(leakFlash)만 유지
  let backdrop = null;
  let userZoomed = false;
  let camPlaced = false;      // 카메라가 한 번이라도 구역 기준으로 자리 잡았는지 — 해상도 적응 resize 때 보던 화면을 유지한다

  function init() {
    cv = document.getElementById('game');
    ctx = cv.getContext('2d');
    buildBackdrop();
    ART.init();
    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('orientationchange', () => setTimeout(resize, 220));
  }

  let bgPattern = null, bgCache = null, bgKey = '';
  function drawSpaceBg(camXv, camYv) {
    const key = Math.round(camXv * 0.2) + ':' + Math.round(camYv * 0.2) + ':' + cw + ':' + ch;
    if (!bgCache) { bgCache = document.createElement('canvas'); }
    if (bgCache.width !== Math.round(cw * dpr) || bgCache.height !== Math.round(ch * dpr)) {
      bgCache.width = Math.round(cw * dpr); bgCache.height = Math.round(ch * dpr);
      bgKey = '';
    }
    if (key === bgKey) {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(bgCache, 0, 0);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return;
    }
    const g = bgCache.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, cw, ch);
    if (!bgPattern && backdrop) bgPattern = g.createPattern(backdrop, 'repeat');
    if (bgPattern) {
      g.save();
      g.translate((-camXv * 0.2) % 256, (-camYv * 0.2) % 256);
      g.fillStyle = bgPattern; g.fillRect(-256, -256, cw + 512, ch + 512);
      g.restore();
    } else { g.fillStyle = '#04060c'; g.fillRect(0, 0, cw, ch); }
    bgKey = key;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(bgCache, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function buildBackdrop() {
    const s = 256;
    const c = document.createElement('canvas'); c.width = s; c.height = s;
    const g = c.getContext('2d');
    g.fillStyle = '#04060c'; g.fillRect(0, 0, s, s);
    for (let i = 0; i < 900; i++) {
      const x = Math.random() * s, y = Math.random() * s;
      const v = Math.random();
      g.fillStyle = v > 0.9 ? 'rgba(200,225,255,0.8)' : v > 0.5 ? 'rgba(120,150,200,0.35)' : 'rgba(70,90,130,0.25)';
      g.fillRect(x | 0, y | 0, 1, 1);
    }
    backdrop = c;
  }

  function fitZoom() { return Math.min(cw / MAP.ZW, ch / MAP.ZH); }
  function coverZoom() { return Math.max(cw / MAP.ZW, ch / MAP.ZH); }

  let curZone = 'battle';
  function zonePx(name) {
    const z = MAP.ZONES[name] || MAP.ZONES.battle;
    return { x: z.x * 32, y: z.y * 32, w: z.w * 32, h: z.h * 32 };
  }

  // ---- 상단 HUD(라운드 배지·자원 HUD·접속자 바·관전 배지)가 맵 위를 덮지 않도록 여백 확보 ----
  let padT = 0, padB = 6, padX = 6;
  function hudTopInset() {
    const cvEl = document.getElementById('game');
    if (!cvEl) return 0;
    let cvL, cvT, cwCss, chCss;
    if (window.View && View.rotated) {
      const o = View.layoutOffset(cvEl);
      cvL = o.x; cvT = o.y; cwCss = cvEl.offsetWidth; chCss = cvEl.offsetHeight;
    } else {
      const r = cvEl.getBoundingClientRect();
      cvL = r.left; cvT = r.top; cwCss = r.width; chCss = r.height;
    }
    if (!cwCss || !chCss) return 0;
    let bottom = 0;
    for (const id of ['stageBadge', 'resHud', 'onlineBar', 'specBar', 'zoneBadge']) {
      const el = document.getElementById(id);
      if (!el || el.classList.contains('hidden')) continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      let l, t, w, h;
      if (window.View && View.rotated) {
        const o = View.layoutOffset(el); l = o.x; t = o.y; w = el.offsetWidth; h = el.offsetHeight;
      } else {
        const r = el.getBoundingClientRect(); l = r.left; t = r.top; w = r.width; h = r.height;
      }
      if (w <= 0 || h <= 0) continue;
      if (l + w <= cvL + 1 || l >= cvL + cwCss - 1) continue;
      if (t + h <= cvT + 1) continue;
      bottom = Math.max(bottom, Math.min(chCss * 0.5, t + h - cvT));
    }
    return Math.max(0, bottom + 2);
  }

  /* ---- 전투 구역(⚔️) 카메라 — 맵 전체를 한 화면에 축소하지 않고 큰 기본 줌으로 시작해 스크롤한다 ----
     · 데스크톱: 약 34~40타일 폭 / 모바일 가로: 약 26~32타일 폭이 화면에 들어오는 기본 줌
     · select / upgrade 구역은 기존처럼 한눈에 들어오는 fitView */
  function isMobileLand() { return !!(window.View && View.land); }
  function battleDefaultZoom() {
    const span = isMobileLand() ? 29 : 37;
    return Math.max(0.2, cw / (span * 32));
  }
  const SECTOR_CENTER = { 1: [71.0, 5.0], 2: [5.0, 65.0], 3: [5.0, 35.0], 4: [35.0, 35.0] };
  function sectorCenter(sec) {
    const c = SECTOR_CENTER[sec] || SECTOR_CENTER[4];
    return { x: c[0] * 32, y: c[1] * 32 };
  }
  function battleHomeCam() { const p = sectorCenter(4); return { x: p.x, y: p.y }; }

  function autoZoom() {
    // select / upgrade 구역이 상단 HUD 아래 가용 영역에 한눈에 들어오도록 맞춘다 (fitView)
    padT = hudTopInset();
    const zp = zonePx(curZone);
    const availW = Math.max(120, cw - padX * 2);
    const availH = Math.max(100, ch - padT - padB);
    return Math.min(availW / zp.w, availH / zp.h) * 0.985;
  }

  /** 현재 구역을 상단 HUD 아래 가용 영역의 세로 중앙에 놓는 카메라 y (주어진 줌 기준) */
  function autoCenterYAt(z) {
    const zp = zonePx(curZone);
    const targetY = (padT + (ch - padB)) / 2;
    return zp.y + zp.h / 2 - (targetY - ch / 2) / (z || zoomF);
  }
  function autoCenterY() { return autoCenterYAt(zoomF); }

  /** (x,y,z) 카메라를 현재 구역 경계 안으로 클램프해 반환 (전투 구역은 HUD 여백만큼 위/아래 여유 허용) */
  function clampTo(x, y, z) {
    const vw = cw / z, vh = ch / z;
    const zp = zonePx(curZone);
    let cx = x, cy = y;
    if (curZone === 'battle') {
      const exX = padX / z, exT = padT / z, exB = padB / z;
      if (vw >= zp.w + exX * 2) cx = zp.x + zp.w / 2;
      else cx = Math.max(zp.x + vw / 2 - exX, Math.min(zp.x + zp.w - vw / 2 + exX, cx));
      if (vh >= zp.h + exT + exB) cy = zp.y + zp.h / 2 - (exT - exB) / 2;
      else cy = Math.max(zp.y + vh / 2 - exT, Math.min(zp.y + zp.h - vh / 2 + exB, cy));
    } else {
      if (vw >= zp.w) cx = zp.x + zp.w / 2;
      else cx = Math.max(zp.x + vw / 2, Math.min(zp.x + zp.w - vw / 2, cx));
      if (vh >= zp.h) cy = autoCenterYAt(z);
      else cy = Math.max(zp.y + vh / 2, Math.min(zp.y + zp.h - vh / 2, cy));
    }
    return { x: cx, y: cy };
  }

  /** 구역 전환 — 방어 전장은 기본 줌(스크롤), 유닛 선택·업그레이드는 fitView */
  function focusZone(name, keepZoom) {
    if (!MAP.ZONES[name]) name = 'battle';
    if (curZone === 'battle' && name !== 'battle') lastBattle = { x: camX, y: camY, zoom: zoomF };
    curZone = name;
    camTween = null;
    camPlaced = true;
    padT = hudTopInset();
    if (name === 'battle') {
      if (lastBattle && keepZoom !== 'reset') { zoomF = lastBattle.zoom; camX = lastBattle.x; camY = lastBattle.y; }
      else { zoomF = battleDefaultZoom(); const h = battleHomeCam(); camX = h.x; camY = h.y; }
      userZoomed = true;          // 전투 구역 줌은 사용자(휠·핀치) 기준으로 관리
      clampCam();
    } else {
      userZoomed = false;
      zoomF = autoZoom();
      const zp = zonePx(name);
      camX = zp.x + zp.w / 2;
      camY = zp.y + zp.h / 2;
      clampCam();
    }
  }

  function resize() {
    dpr = Math.min(dprCap, window.devicePixelRatio || 1);
    cw = Math.max(280, cv.offsetWidth || window.innerWidth);
    ch = Math.max(200, cv.offsetHeight || window.innerHeight);
    cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    padT = hudTopInset();
    camTween = null;
    if (curZone === 'battle') {
      // 사용자가 확대·축소한 배율과 보던 위치는 유지한다 (적응형 해상도 전환·창 크기 변경 때도 튀지 않게)
      if (!userZoomed || !camPlaced) zoomF = battleDefaultZoom();
      const h = battleHomeCam();
      if (lastBattle) { camX = lastBattle.x; camY = lastBattle.y; }
      else if (!camPlaced) { camX = h.x; camY = h.y; camPlaced = true; }
      clampCam();
    } else if (!userZoomed) { zoomF = autoZoom(); focusZone(curZone, true); }
    else clampCam();
  }

  /** 적응형 해상도 — 수백 기 물량에서 프레임이 떨어지면 백킹 스토어를 낮춰 60fps 를 지킨다 */
  function adaptQuality(fps, mobs) {
    const now = performance.now();
    if (now - qChanged < 2200) return;
    if ((mobs > 90 || fps < 44) && fps > 0 && fps < 50 && dprCap > 1) {
      qSlow++;
      if (qSlow >= 2) { dprCap = 1; qSlow = 0; qFast = 0; qChanged = now; resize(); }
    } else if (fps > 56 && dprCap < 2) {
      qFast++;
      if (qFast >= 6) { dprCap = 1.6; qFast = 0; qSlow = 0; qChanged = now; resize(); }
    } else { qSlow = 0; qFast = 0; }
  }

  function clampCam() {
    const c = clampTo(camX, camY, zoomF);
    camX = c.x; camY = c.y;
  }

  function pan(dx, dy) {
    camTween = null;
    camX -= dx / zoomF; camY -= dy / zoomF; clampCam();
  }

  /** 화면 픽셀 이동(dx,dy) 대신 월드 타일 단위로 카메라를 옮긴다 (키보드 팬) */
  function panTiles(tx, ty) {
    camTween = null;
    camX += tx; camY += ty; clampCam();
  }

  function zoomAt(mx, my, delta) {
    userZoomed = true;
    camTween = null;
    const before = zoomF;
    let lo, hi;
    if (curZone === 'battle') {
      const zp = zonePx('battle');
      const fit = Math.min(cw / zp.w, ch / zp.h);
      lo = fit * 0.92;
      hi = Math.max(battleDefaultZoom() * 3.4, 3.6);
    } else {
      lo = fitZoom() * 0.9; hi = Math.max(lo * 3.2, 3.4);
    }
    // 확대/축소 속도 50% 감속 — 기존 대비 절반(×1.06 / ×0.94, delta>0 = 확대 · delta<0 = 축소)
    // 마우스 휠 방향 반전은 main.js wheel 핸들러에서 delta 부호를 뒤집어 전달한다.
    zoomF = Math.max(lo, Math.min(hi, zoomF * (delta > 0 ? 1.06 : 0.94)));
    if (zoomF !== before) {
      const k = 1 / before, k2 = 1 / zoomF;
      const wx = camX + (mx - cw / 2) * k, wy = camY + (my - ch / 2) * k;
      camX = wx - (mx - cw / 2) * k2; camY = wy - (my - ch / 2) * k2;
      clampCam();
    }
  }

  /** 월드 좌표(px)를 화면 중앙에 오도록 카메라를 옮긴다 (미니맵 클릭·드래그 / 구역 칩 점프) */
  function centerOnWorld(wx, wy, z, smooth) {
    const tz = z || zoomF;
    const c = clampTo(wx, wy, tz);
    if (smooth) {
      camTween = { x0: camX, y0: camY, z0: zoomF, x: c.x, y: c.y, z: tz, t0: performance.now(), dur: 340 };
    } else {
      camTween = null;
      zoomF = tz; camX = c.x; camY = c.y;
      clampCam();
    }
  }

  /** 1~4구역 칩 — 해당 섹터 중심으로 카메라를 부드럽게 점프 (전투 구역에서만) */
  function focusSector(sec, smooth) {
    if (curZone !== 'battle') return false;
    const p = sectorCenter(sec);
    const def = battleDefaultZoom();
    const tz = zoomF < def * 0.98 ? def : zoomF;
    centerOnWorld(p.x, p.y, tz, smooth !== false);
    return true;
  }

  function focusCenter() { userZoomed = false; focusZone(curZone, curZone === 'battle' ? undefined : false); }

  /** 현재 화면이 보고 있는 월드 영역 (px) */
  function viewRect() {
    const vw = cw / zoomF, vh = ch / zoomF;
    return { x0: camX - vw / 2, y0: camY - vh / 2, x1: camX + vw / 2, y1: camY + vh / 2, w: vw, h: vh };
  }

  function screenToWorld(sx, sy) { const k = 1 / zoomF; return { x: camX + (sx - cw / 2) * k, y: camY + (sy - ch / 2) * k }; }
  function worldToScreen(wx, wy) { return { x: (wx - camX) * zoomF + cw / 2, y: (wy - camY) * zoomF + ch / 2, z: zoomF }; }

  // ---------------------------------------------------------------- fx
  const FX_MAX = 220, PART_MAX = 420, TEXT_MAX = 90;
  function capPush(arr, max) { if (arr.length > max) arr.splice(0, arr.length - max); }

  function addFx(e) {
    if (e.k === 'afall') {
      // 길막 유닛이 부서졌다 — 사망 모션 + 파편
      fx.push({ k: 'adeath', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.6, uk: e.uk });
      burst(e.x * 32, e.y * 32 - 8, '#7fd8ff', 14);
      burst(e.x * 32, e.y * 32 - 8, '#ffffff', 6);
      SFX.play('die', { v: 0.8 });
      capPush(fx, FX_MAX);
      return;
    }
    if (e.k === 'push') {
      fx.push({ k: 'scan', t: 0, dur: 0.9 });
      SFX.play('scan');
      return;
    }
    if (e.k === 'dedupe') return;
    if (e.k === 'speed') return;
    if (e.k === 'sh') {
      const x0 = e.x * 32, y0 = e.y * 32, x1 = e.tx * 32, y1 = e.ty2 * 32;
      const w = e.w;
      // 적 원거리 사격 — 붉은 주황 탄/포탄이 아군 쪽으로 날아간다
      if (w === 'monster') {
        const dist = Math.hypot(x1 - x0, y1 - y0);
        fx.push({ k: 'proj', x0, y0: y0 - 16, x1, y1: y1 - 12, t: 0, dur: Math.max(0.14, Math.min(0.5, dist / 620)),
          col: '#ff7a45', core: '#ffe2b0', size: 2.6, trail: 0.2, arc: 0, enemy: 1 });
        capPush(fx, FX_MAX);
        return;
      }
      const key = SHOP_KEYS[e.uk] || '';
      const dist = Math.hypot(x1 - x0, y1 - y0);
      // 근접(칼·발톱·이빨) — 투사체 없이 붙어서 베는 섬광만
      if (e.ml) {
        fx.push({ k: 'slash', x: x1, y: y1 - 10, t: 0, dur: 0.16, a: Math.atan2(y1 - y0, x1 - x0), col: '#e8fbff' });
        return;
      }
      const dur = Math.max(0.08, Math.min(0.42, dist / 1150));
      if (e.st === 'line' || key === 'lurker') {
        fx.push({ k: 'line', x0, y0: y0 - 12, x1, y1: y1 - 10, t: 0, dur: 0.22, col: '#f0c8ff' });
      } else if (e.st === 'storm' || key === 'hightemplar') {
        // 사이오닉 스톰 — 먼 거리에서도 보이도록 밝은 번개 줄기 + 폭발
        fx.push({ k: 'beam', x0, y0: y0 - 16, x1, y1: y1 - 12, t: 0, dur: Math.max(0.16, dur + 0.05), col: '#9fe4ff', w: 2.6 });
      } else if (e.st === 'scarab' || key === 'reaver') {
        fx.push({ k: 'proj', x0, y0: y0 - 12, x1, y1, t: 0, dur: Math.max(0.24, dur), col: '#ffd27a', core: '#fff6d8', size: 4.4, trail: 0.35, arc: 30, big: 1 });
      } else if (key === 'tank' || key === 'rayner' || key === 'kerrigan' || key === 'battlecruiser') {
        // 장거리 포격/중화기 — 포탄이 포물선을 그리며 멀리 날아간다
        fx.push({ k: 'proj', x0, y0: y0 - 14, x1, y1, t: 0, dur: Math.max(0.16, dur), col: key === 'tank' ? '#ffb45c' : '#ffd79a', core: '#fff6d8',
          size: key === 'tank' ? 4.0 : 3.4, trail: 0.3, arc: key === 'tank' ? 26 : 0, big: key === 'tank' ? 1 : 0 });
      } else if (key === 'ghost') {
        fx.push({ k: 'beam', x0, y0: y0 - 16, x1, y1: y1 - 10, t: 0, dur: Math.max(0.1, dur), col: '#b8ffd8', w: 1.8 });
      } else if (key === 'firebat') {
        fx.push({ k: 'flame', x0, y0: y0 - 12, x1, y1: y1 - 8, t: 0, dur: 0.28 });
      } else if (key === 'dragoon' || key === 'archon' || key === 'hydralisk' || key === 'guardian' || key === 'mutalisk' || key === 'goliath' || key === 'vulture') {
        // 원거리 에너지탄/발사체 — 거리에 비례해 날아가는 시간이 길어진다
        const col = key === 'archon' ? '#8fe6ff' : key === 'hydralisk' ? '#9be05a' : key === 'guardian' ? '#c08cff' : key === 'mutalisk' ? '#c58cff' : key === 'goliath' ? '#ffe08a' : '#ffd27a';
        fx.push({ k: 'proj', x0, y0: y0 - 14, x1, y1: y1 - 10, t: 0, dur: Math.max(0.1, dur), col, core: '#f4fff8', size: 2.8, trail: 0.28, arc: 0 });
      } else if (w === 'unit' || w === 'cannon' || key === 'marine') {
        fx.push({ k: 'proj', x0, y0: y0 - 14, x1, y1: y1 - 10, t: 0, dur: Math.max(0.07, Math.min(0.3, dur * 0.75)), col: '#cfefff', core: '#ffffff', size: 2.0, trail: 0.16, arc: 0 });
      } else {
        fx.push({ k: 'spark', x: x1, y: y1, t: 0, dur: 0.24, col: '#ffb347' });
      }
      capPush(fx, FX_MAX);
    } else if (e.k === 'hit') {
      // 피해 숫자는 화면이 복잡해지므로 일부만 (수백 기 전투에서도 60fps)
      if (texts.length < TEXT_MAX && (e.c || e.ia || Math.random() < 0.45)) {
        texts.push({ k: 'dmg', x: e.x * 32, y: e.y * 32 - 16, txt: String(e.d), t: 0, dur: 0.5,
          col: e.c ? '#ffd24a' : e.ia ? '#9fe4ff' : e.sh ? '#9fe4ff' : '#ffe9a8', big: e.c ? 1 : 0 });
      }
      fx.push({ k: 'spark', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.16, col: e.sh ? '#b8ecff' : '#ffd27a' });
      if (Math.random() < 0.3) burst(e.x * 32, e.y * 32 - 6, '#ff8a2c', 2);
    } else if (e.k === 'boom') {
      capPush(fx, FX_MAX);
      const storm = e.st === 'storm';
      const scarab = e.st === 'scarab';
      fx.push({ k: 'boom', x: e.x * 32, y: e.y * 32, r: e.r * 32 * (scarab ? 1.15 : 1), t: 0, dur: storm ? 0.55 : 0.4,
        col: storm ? '#7fd6ff' : '#ff9a3c', core: storm ? '#e8fbff' : '#fff2c0' });
      burst(e.x * 32, e.y * 32, storm ? '#7fd6ff' : '#ff8a2c', storm ? 14 : (scarab ? 30 : 18));
      if (scarab) { SFX.play('tank'); }
    } else if (e.k === 'die') {
      fx.push({ k: 'death', x: e.x * 32, y: e.y * 32, ti: e.ti, t: 0, dur: 0.68, dir: 1 });
      // 선명한 주황색 폭발/체액 파편
      const dz = ART.MSPR[ART.MTYPES[e.ti]] || {};
      burst(e.x * 32, e.y * 32 - 8, '#ff8a2c', dz.boss || dz.sc ? 34 : 16);
      burst(e.x * 32, e.y * 32 - 8, '#ffd66a', dz.boss || dz.sc ? 16 : 8);
      fx.push({ k: 'flare', x: e.x * 32, y: e.y * 32 - 8, t: 0, dur: 0.26, r: dz.boss || dz.sc ? 46 : 24 });
      if (e.m) texts.push({ k: 'dmg', x: e.x * 32, y: e.y * 32 - 24, txt: '+' + e.m, t: 0, dur: 0.7, col: '#8fd6ff' });
      SFX.play('die', { v: dz.boss ? 1.4 : 1 });
      if (dz.sc) { SFX.play('boss'); }
    } else if (e.k === 'scan') {
      fx.push({ k: 'scan', t: 0, dur: 1.1 });
      SFX.play('scan');
    } else if (e.k === 'leak') {
      leakFlash = 0.7;
      fx.push({ k: 'leak', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5, d: e.d });
      // 화면 흔들림 없음 — 코어 피격은 붉은 테두리(leakFlash)와 자원 숫자로만 알린다
    } else if (e.k === 'built') {
      fx.push({ k: 'dust', x: e.x * 32, y: e.y * 32 + 6, t: 0, dur: 0.55 });
      SFX.play('build');
    } else if (e.k === 'sell') {
      fx.push({ k: 'sell', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5, m: e.m });
      SFX.play('sell');
    } else if (e.k === 'upg') {
      if (e.b != null) { const bp = bldPos(e.b); fx.push({ k: 'upg', x: bp.x, y: bp.y - 12, t: 0, dur: 0.6 }); }
      else fx.push({ k: 'upg', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5 });
      SFX.play('upgrade');
    } else if (e.k === 'summon') {
      fx.push({ k: 'upg', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5 });
      fx.push({ k: 'dust', x: e.x * 32, y: e.y * 32 + 6, t: 0, dur: 0.5 });
      SFX.play('build');
    }
  }

  function burst(x, y, col, n) {
    for (let i = 0; i < n && parts.length < PART_MAX; i++) {
      const a = Math.random() * Math.PI * 2, sp = 40 + Math.random() * 130;
      parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 30, t: 0, life: 0.35 + Math.random() * 0.35,
        col: i % 4 === 0 ? '#ffdf8a' : col, r: 1 + Math.random() * 2.2 });
    }
    if (parts.length > PART_MAX) parts.splice(0, parts.length - PART_MAX);
  }

  // ---------------------------------------------------------------- draw
  function draw(state, now, dt) {
    const t = now;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const many = (state.me && state.me.monsters ? state.me.monsters.length : 0) > 90;
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = many ? 'low' : 'high';
    if (camTween) {
      const k = Math.min(1, (performance.now() - camTween.t0) / camTween.dur);
      const e = 1 - Math.pow(1 - k, 3);
      zoomF = camTween.z0 + (camTween.z - camTween.z0) * e;
      camX = camTween.x0 + (camTween.x - camTween.x0) * e;
      camY = camTween.y0 + (camTween.y - camTween.y0) * e;
      if (k >= 1) camTween = null;
    }
    clampCam();
    if (curZone === 'battle' && !camTween) lastBattle = { x: camX, y: camY, zoom: zoomF };
    drawSpaceBg(camX, camY);

    const z = zoomF;
    // 전투·폭발·피격시에도 화면 흔들림 없음 — 카메라 좌표는 항상 고정이다 (sx=sy=0)

    ctx.save();
    ctx.translate(cw / 2, ch / 2);
    ctx.scale(z, z);
    ctx.translate(-camX, -camY);

    const PF = window.__prof ? performance.now() : 0;
    const mark = (k) => { if (window.__prof) { const n = performance.now(); window.__prof[k] = (window.__prof[k] || 0) + (n - (window.__prof.last || n)); window.__prof.last = n; } };
    if (window.__prof) window.__prof.last = PF;
    const terrain = ART.terrain();
    if (terrain) {
      // 큰 전장(104×70 세계)은 화면에 보이는 타일 구간만 잘라 그린다 — 성능 유지
      const halfWpx = cw / 2 / z, halfHpx = ch / 2 / z;
      const tx0 = Math.max(0, Math.floor((camX - halfWpx - 64) / 32) * 32);
      const ty0 = Math.max(0, Math.floor((camY - halfHpx - 96) / 32) * 32);
      const tx1 = Math.min(MAP.WZW, Math.ceil((camX + halfWpx + 64) / 32) * 32);
      const ty1 = Math.min(MAP.WZH, Math.ceil((camY + halfHpx + 64) / 32) * 32);
      if (tx1 > tx0 && ty1 > ty0) ctx.drawImage(terrain, tx0, ty0, tx1 - tx0, ty1 - ty0, tx0, ty0, tx1 - tx0, ty1 - ty0);
    }
    mark('terrain');
    if (state.path) ART.drawPath(ctx, state.path, t);
    mark('path');

    const me = state.specMe || state.me;   // 관전 중이면 보고 있는 상대 구역을 그린다
    ART.drawEntrance(ctx, SPAWN_PT[0] * 32, SPAWN_PT[1] * 32, t);
    const lifeMax = (me && me.lm) ? me.lm : 1000;
    const lifeRatio = me ? Math.max(0.02, Math.min(1, (me.l || 0) / lifeMax)) : 1;
    ART.drawBase(ctx, EXIT_PT[0] * 32, EXIT_PT[1] * 32, t, lifeRatio);
    // 중앙 생명 건물 HP 게이지 (맵 위)
    if (me) {
      const bx = EXIT_PT[0] * 32, by = EXIT_PT[1] * 32 - 48;
      const bw = 66, bh = 7;
      ctx.save();
      ctx.fillStyle = 'rgba(4,8,12,0.82)';
      ctx.fillRect(bx - bw / 2 - 1.5, by - 1.5, bw + 3, bh + 3);
      ctx.strokeStyle = 'rgba(232,200,119,0.75)'; ctx.lineWidth = 1; ctx.lineCap = 'butt';
      ctx.strokeRect(bx - bw / 2 - 0.5, by - 0.5, bw + 1, bh + 1);
      const g = ctx.createLinearGradient(0, by, 0, by + bh);
      const r = lifeRatio;
      const c0 = r > 0.55 ? '#9dffb4' : r > 0.28 ? '#ffe27a' : '#ff8a7a';
      const c1 = r > 0.55 ? '#2fbf5a' : r > 0.28 ? '#d69a1e' : '#d63a2e';
      g.addColorStop(0, c0); g.addColorStop(1, c1);
      ctx.fillStyle = g; ctx.fillRect(bx - bw / 2 + 1, by + 1, Math.max(0, (bw - 2) * r), bh - 2);
      ctx.font = 'bold 9px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillStyle = '#000'; ctx.fillText('생명 ' + Math.ceil(me.l || 0), bx + 1, by - 2.4);
      ctx.fillStyle = '#ffeec0'; ctx.fillText('생명 ' + Math.ceil(me.l || 0), bx, by - 3);
      ctx.restore();
    }

    mark('base');
    // 화면 밖은 그리지 않는다 — 수백 기 물량에서도 60fps 유지
    const halfW = cw / 2 / z, halfH = ch / 2 / z;
    const vL = camX - halfW - 72, vR = camX + halfW + 72;
    const vT = camY - halfH - 90, vB = camY + halfH + 60;
    const nowMs = performance.now();
    // 타일이 작은 화면(모바일 가로)에서 대형 유닛이 이웃 타일·아군을 가리지 않도록 상한을 둔다
    const tilePx = 32 * z;
    const tileCap = Math.max(18, tilePx);
    // 10×10 섹터·2×2 유닛(4칸) 개편: 아군이 2×2 타일을 꽉 채우고, 적도 10칸 통로에서 작아 보이지 않게
    // 타일 기준 상한을 키운다 (아군 일반 3.2타일 · 대형 4.2타일 / 적 일반 3.0타일 · 대형 4.4타일)
    const capMon = (big) => (big ? 4.40 : 3.00) * tileCap;
    const capAlly = (big) => (big ? 4.20 : 3.20) * tileCap;
    // 아군 유닛 (단일 전장 어디에든 배치·길막)
    const allies = me ? (me.units || []) : [];
    allies.sort((a, b) => a.y - b.y);
    // 선택한 아군 유닛의 이동 가능 칸 하이라이트 (모바일 탭 선택 → 목적지 칸을 바로 보여 준다)
    if (curZone === 'battle' && !state.watch && !state.buildMode && (state.sel || state.dragUnit)) drawMoveHints(state, t);
    const selIds = (state.sel && state.sel.kind === 'unit') ? new Set(state.sel.ids || []) : null;
    for (const u of allies) {
      const ux = u.x * 32, uy = u.y * 32;
      if (ux < vL || ux > vR || uy < vT || uy > vB) continue;
      const rc = u.shotT ? Math.max(0, 1 - (nowMs - u.shotT) / 170) : 0;
      // 발밑의 옅은 모래빛 링 — 2×2 슬롯(64px) 발자국에 맞춘 아군 위치 표시
      ctx.save();
      ctx.strokeStyle = 'rgba(255,226,160,0.45)'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.ellipse(ux, uy + 6, 18, 7.5, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
      const abox = ART.allySize(u.key);
      const acap = capAlly(abox > 70);
      const aboxDrawn = abox > acap ? acap : abox;
      ART.drawAlly(ctx, u.key, ux, uy, t, u.aim, rc, abox > acap ? acap / abox : 1);
      // 아군 체력바 — 2×2 유닛 위에 붙게 넓게
      if (u.hp != null && u.hp < 0.999) {
        const bw = 40, by = uy - Math.max(36, aboxDrawn * 0.62);
        ctx.fillStyle = 'rgba(0,0,0,0.72)'; ctx.fillRect(ux - bw / 2 - 0.5, by - 0.5, bw + 1, 5.5);
        ctx.fillStyle = u.hp > 0.5 ? '#6ff58f' : u.hp > 0.25 ? '#ffd76a' : '#ff7a6a';
        ctx.fillRect(ux - bw / 2, by, bw * Math.max(0, Math.min(1, u.hp)), 4.5);
      }
      if (selIds && selIds.has(u.id)) drawSelection(u, t, 'unit');
    }
    mark('allies');
    // 몬스터 — 행군로를 따라 퍼진 실제 위치로 그린다 (보스는 크게)
    const focusIds = new Set();
    for (const u of allies) if (u.focus) focusIds.add(u.focus);
    const ms = (me && me.monsters ? me.monsters.slice() : []);
    ms.sort((a, b) => (a.dispY || 0) - (b.dispY || 0));
    for (const m of ms) {
      const mwx = (m.dispX != null ? m.dispX : SPAWN_PT[0]) * 32;
      const mwy = (m.dispY != null ? m.dispY : SPAWN_PT[1]) * 32;
      if (mwx < 0 || mwx < vL || mwx > vR || mwy < vT || mwy > vB) continue;   // 입구 밖(맵 바깥) 대기 행렬은 그리지 않는다
      const dirX = (m.faceX || 0) < -0.01 ? -1 : 1;
      const phase = (m.ph || 0) + (m.id || 0) * 0.37;
      const barHp = (many && !(m.sc > 1.05)) ? 1 : m.hp;
      const msc = m.sc || 1;
      const mbox = (typeof ART.monsterBox === 'function' ? ART.monsterBox(m.ti) : 60) * msc;
      const mcap = capMon(mbox > 70);
      ART.drawMonster(ctx, m.ti, mwx, mwy, t, phase, barHp, msc * (mbox > mcap ? mcap / mbox : 1),
                      dirX, m.att === 1 || m.att === 2);
      // 일점사(집중 공격) 대상 표시 — 붉은 조준 링
      if (focusIds.has(m.id)) {
        ctx.save();
        ctx.strokeStyle = 'rgba(255,90,80,0.92)'; ctx.lineWidth = 2.2;
        ctx.setLineDash([5, 4]); ctx.lineDashOffset = -(t * 30) % 9;
        ctx.beginPath(); ctx.ellipse(mwx, mwy + 2, 17 * msc, 9 * msc, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath(); ctx.moveTo(mwx - 6, mwy - 22 * msc); ctx.lineTo(mwx, mwy - 16 * msc); ctx.lineTo(mwx + 6, mwy - 22 * msc);
        ctx.stroke();
        ctx.restore();
      }
    }

    // 정비 시간: 입구에 다음 라운드 대표 적 미리보기(반투명 예고)
    const nx = state.specMe ? state.specNext : state.next;
    const nWa = state.specMe ? state.specWa : state.waveActive;
    const nOver = state.specMe ? state.specOver : state.over;
    const nPh = state.specMe ? state.specPhase : state.phase;
    if (nx && nPh !== 'lobby' && !nWa && !nOver) drawNextPreview({ next: nx }, t);

    if (state.specMe == null && state.dragUnit) drawDragDrop(state, t);
    if (state.specMe == null && state.buildMode != null) drawBuildGrid(state);
    if (state.specMe == null && state.buildMode != null && hover.x >= 0) drawGhost(state, t);
    if (state.sets) drawSelectZone(ctx, state, t);
    if (state.blds) drawUpgradeZone(ctx, state, t);

    mark('monsters');
    drawFx(t, dt);
    ctx.restore();
    mark('fx');

    // 드래그 박스 선택 사각형 (화면 좌표)
    if (state.dragSel) {
      const d = state.dragSel;
      const x0 = Math.min(d.x0, d.x1), y0 = Math.min(d.y0, d.y1);
      const w = Math.abs(d.x1 - d.x0), h = Math.abs(d.y1 - d.y0);
      ctx.save();
      ctx.fillStyle = 'rgba(120,255,190,0.12)'; ctx.strokeStyle = 'rgba(140,255,205,0.9)'; ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      ctx.fillRect(x0, y0, w, h); ctx.strokeRect(x0 + 0.5, y0 + 0.5, w, h);
      ctx.restore();
    }
    drawMinimap(state);

    if (leakFlash > 0) {
      leakFlash = Math.max(0, leakFlash - dt * 1.6);
      const g = ctx.createRadialGradient(cw / 2, ch / 2, Math.min(cw, ch) * 0.25, cw / 2, ch / 2, Math.max(cw, ch) * 0.62);
      g.addColorStop(0, 'rgba(255,40,30,0)'); g.addColorStop(1, `rgba(220,20,20,${leakFlash * 0.5})`);
      ctx.fillStyle = g; ctx.fillRect(0, 0, cw, ch);
    }
  }

  /** 정비 시간 예고 — 입구에 다음 웨이브 대표 적 1마리(반투명·글로우) */
  function drawNextPreview(state, t) {
    const nx = state.next;
    if (!nx || nx.ti == null) return;
    const bx = (SPAWN_PT[0] + 1.3) * 32, by = (SPAWN_PT[1] + 1.05) * 32;
    const pulse = 0.5 + 0.5 * Math.sin(t * 2.6);
    ctx.save();
    // 예고 글로우
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const gr = ctx.createRadialGradient(bx, by - 10, 2, bx, by - 10, 40 + pulse * 8);
    gr.addColorStop(0, nx.boss ? `rgba(255,120,90,${0.34 + pulse * 0.2})` : `rgba(255,190,120,${0.24 + pulse * 0.14})`);
    gr.addColorStop(1, 'rgba(120,40,20,0)');
    ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(bx, by - 10, 40 + pulse * 8, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    // 바퀴 표시 링
    ctx.strokeStyle = nx.boss ? `rgba(255,90,70,${0.5 + pulse * 0.3})` : `rgba(255,205,140,${0.45 + pulse * 0.25})`;
    ctx.lineWidth = 2; ctx.setLineDash([6, 6]); ctx.lineDashOffset = -(t * 18) % 12;
    ctx.beginPath(); ctx.ellipse(bx, by + 2, 22, 10, 0, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([]);
    // 반투명 대표 적
    ctx.globalAlpha = 0.62 + pulse * 0.22;
    ART.drawMonster(ctx, nx.ti, bx, by + 2, t, (t * 6) % 8, 1, nx.boss ? 1.9 : 1.12, 1, false);
    ctx.restore();
  }

  /** 선택 유닛이 속한 섹터의 이동 가능 2×2 슬롯(빈 슬롯 = 초록 / 다른 유닛 슬롯 = 주황 ⇄ 스왑) 계산 — 렌더·입력·테스트 공용
   *  유닛 1기 = 2×2 타일(4칸) · 슬롯 앵커 = 짝수 정렬 좌표 · 유닛 중심 = (ax+1, ay+1) */
  function slotOfUnit(u) { return [Math.round(u.x) - 1, Math.round(u.y) - 1]; }
  function moveHintInfo(state) {
    const me = state.me;
    const ids = (state.sel && state.sel.kind === 'unit') ? (state.sel.ids || []) : [];
    if (!me || !ids.length || state.buildMode || state.watch) return null;
    const smap = state.smap, buildable = state.buildable;
    if (!smap || !buildable) return null;
    const units = me.units || [];
    const selSet = new Set(ids);
    const selUnits = units.filter(u => selSet.has(u.id));
    if (!selUnits.length) return null;
    const secs = new Set();
    for (const u of selUnits) {
      const s = slotOfUnit(u);
      const sc = (smap[s[1]] && smap[s[1]][s[0]]) || 0;
      if (sc >= 1 && sc <= 4) secs.add(sc);
    }
    if (!secs.size) return null;
    const occ = new Map();
    for (const u of units) { const s = slotOfUnit(u); occ.set(s[0] + ',' + s[1], u); }
    const tiles = [];
    for (let y = 0; y < MAP.GY; y += 2) {
      const brows = buildable[y], srow = smap[y];
      if (!brows || !srow) continue;
      const brows1 = buildable[y + 1];
      if (!brows1) continue;
      for (let x = 0; x < MAP.GX; x += 2) {
        // 2×2 슬롯 네 타일이 모두 배치 가능한 섹터 안일 때만
        if (!brows[x] || !brows[x + 1] || !brows1[x] || !brows1[x + 1]) continue;
        const sec = srow[x] || 0;
        if (!secs.has(sec)) continue;
        const owner = occ.get(x + ',' + y);
        if (owner) {
          if (selSet.has(owner.id)) continue;              // 자기 자리
          // 같은 섹터 안의 다른 유닛 자리 — 단일 선택이면 스왑 가능 (섹터 인원 유지)
          if (selUnits.length === 1) tiles.push({ x, y, sec, kind: 'swap', by: owner.id });
          continue;
        }
        tiles.push({ x, y, sec, kind: 'empty' });
      }
    }
    return { secs: [...secs], tiles, selIds: ids.slice(), slot: 2 };
  }

  /** 선택 유닛 이동 슬롯 하이라이트 — 2×2 타일(64px) 크기로 — 아군/적 그리기 전에 호출 */
  function drawMoveHints(state, t) {
    const info = moveHintInfo(state);
    if (!info) return;
    const pulse = 0.72 + 0.28 * Math.sin(t * 4.2);
    ctx.save();
    for (const tl of info.tiles) {
      const px = tl.x * 32, py = tl.y * 32, S = 64;
      if (tl.kind === 'empty') {
        ctx.fillStyle = `rgba(110,255,170,${0.14 + 0.10 * pulse})`;
        ctx.fillRect(px + 2, py + 2, S - 4, S - 4);
        ctx.strokeStyle = `rgba(150,255,200,${0.72 + 0.25 * pulse})`;
        ctx.lineWidth = 2.4;
        ctx.strokeRect(px + 3, py + 3, S - 6, S - 6);
        // 네 모서리 브래킷 — 2×2 슬롯 목적지가 한눈에 들어오게
        const c = 11;
        ctx.strokeStyle = 'rgba(220,255,235,0.95)'; ctx.lineWidth = 3.4; ctx.lineCap = 'square';
        for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
          const cx = px + (dx > 0 ? 5 : S - 5), cy = py + (dy > 0 ? 5 : S - 5);
          ctx.beginPath(); ctx.moveTo(cx + dx * c, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + dy * c); ctx.stroke();
        }
        // 가운데 목적지 점
        ctx.fillStyle = 'rgba(210,255,225,0.85)';
        ctx.beginPath(); ctx.arc(px + S / 2, py + S / 2, 4.2, 0, TAU); ctx.fill();
      } else if (tl.kind === 'swap') {
        ctx.fillStyle = `rgba(255,200,90,${0.13 + 0.10 * pulse})`;
        ctx.fillRect(px + 2, py + 2, S - 4, S - 4);
        ctx.strokeStyle = `rgba(255,214,120,${0.70 + 0.25 * pulse})`;
        ctx.lineWidth = 2.4; ctx.setLineDash([7, 4]);
        ctx.strokeRect(px + 3, py + 3, S - 6, S - 6);
        ctx.setLineDash([]);
        ctx.fillStyle = 'rgba(255,236,180,0.95)';
        ctx.font = "900 28px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText('⇄', px + S / 2, py + S / 2 + 1);
      }
    }
    ctx.restore();
  }

  /** 드래그 앤 드롭 중 — 손가락 위치의 목적지 2×2 슬롯·드래그 선·유령 표시 */
  function drawDragDrop(state, t) {
    const d = state.dragUnit;
    if (!d || d.gx == null || d.gy == null) return;
    const px = d.gx * 32, py = d.gy * 32, S = 64;
    ctx.save();
    // 시작 유닛 → 손가락 추적선
    ctx.strokeStyle = d.ok ? 'rgba(140,255,190,0.75)' : 'rgba(255,120,110,0.8)';
    ctx.lineWidth = 2.4; ctx.setLineDash([8, 7]); ctx.lineDashOffset = -(t * 40) % 15;
    ctx.beginPath();
    ctx.moveTo((d.sx + 1) * 32, (d.sy + 1) * 32);
    ctx.lineTo(d.wx != null ? d.wx : px + S / 2, d.wy != null ? d.wy : py + S / 2);
    ctx.stroke();
    ctx.setLineDash([]);
    // 목적지 슬롯(2×2) 강조
    ctx.fillStyle = d.ok ? 'rgba(80,255,170,0.30)' : 'rgba(255,70,90,0.28)';
    ctx.fillRect(px + 1, py + 1, S - 2, S - 2);
    ctx.strokeStyle = d.ok ? '#9dffd0' : '#ff8578';
    ctx.lineWidth = 3.4;
    ctx.strokeRect(px + 2, py + 2, S - 4, S - 4);
    // 유령 아이콘 (끌고 있는 유닛)
    if (d.key) {
      ctx.globalAlpha = 0.72;
      ART.drawAlly(ctx, d.key, d.wx != null ? d.wx : px + S / 2, d.wy != null ? d.wy : py + S / 2, t, -1.2);
    }
    ctx.restore();
  }

  function drawBuildGrid(state) {
    ctx.save();
    const mask = state.buildable;
    const smap = state.smap || null;
    const pulse = 0.78 + Math.sin(performance.now() / 260) * 0.22;
    const selSec = state.sector || 0;                    // [1섹터]~[4섹터] 선택 버튼으로 고른 섹터
    const secCnt = (state.me && state.me.sec) || [0, 0, 0, 0];
    const secCap = (state.me && state.me.seccap) || 5;
    const kind = state.buildMode ? state.buildMode.kind : 'unit';
    // move 모드: 옮기려는 유닛들이 원래 있던 섹터는 가득 차 있어도 같은 섹터 내 이동 가능
    const fromSecs = new Set();
    if (kind === 'move' && state.me) {
      const ids = new Set(state.buildMode.ids || []);
      for (const u of (state.me.units || [])) {
        if (ids.has(u.id) && smap) { const s = slotOfUnit(u); fromSecs.add(smap[s[1]][s[0]]); }
      }
    }
    if (mask) {
      for (let y = 0; y < MAP.GY; y += 2) {
        const row0 = mask[y], row1 = mask[y + 1];
        if (!row0 || !row1) continue;
        for (let x = 0; x < MAP.GX; x += 2) {
          if (!row0[x] || !row0[x + 1] || !row1[x] || !row1[x + 1]) continue;
          if (state.myUnitsAt && state.myUnitsAt.has(x + ',' + y)) continue;
          const px = x * 32, py = y * 32, S = 64;
          const sec = smap ? smap[y][x] : 0;
          const full = sec > 0 && secCnt[sec - 1] >= secCap && !(kind === 'move' && fromSecs.has(sec));
          const sel = sec === selSec;
          // 코너 섹터 2×2 슬롯 배치 그리드 (올리브그린) — 선택한 섹터는 밝게, 다른 섹터는 은은하게, 가득 찬 섹터는 붉게
          if (full) {
            ctx.fillStyle = `rgba(255,70,80,${0.10 + 0.05 * pulse})`;
            ctx.fillRect(px + 2, py + 2, S - 4, S - 4);
            ctx.strokeStyle = 'rgba(255,110,110,0.50)';
            ctx.lineWidth = 1.4;
            ctx.strokeRect(px + 3, py + 3, S - 6, S - 6);
            ctx.strokeStyle = 'rgba(255,120,120,0.55)'; ctx.lineWidth = 1.6;
            ctx.beginPath(); ctx.moveTo(px + 20, py + 20); ctx.lineTo(px + 44, py + 44);
            ctx.moveTo(px + 44, py + 20); ctx.lineTo(px + 20, py + 44); ctx.stroke();
            continue;
          }
          ctx.fillStyle = sel ? `rgba(198,232,120,${0.20 * pulse + 0.08})` : `rgba(176,214,120,${0.07 * pulse + 0.035})`;
          ctx.fillRect(px + 2, py + 2, S - 4, S - 4);
          ctx.strokeStyle = sel ? `rgba(206,240,140,${0.66 * pulse + 0.24})` : `rgba(190,226,140,${0.30 * pulse + 0.13})`;
          ctx.lineWidth = sel ? 1.8 : 1.2;
          ctx.strokeRect(px + 3, py + 3, S - 6, S - 6);
          ctx.strokeStyle = sel ? 'rgba(230,250,180,0.95)' : 'rgba(214,240,165,0.55)';
          ctx.lineWidth = sel ? 2.2 : 1.6; ctx.lineCap = 'butt';
          const c = 9;
          for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
            const cx = px + (dx > 0 ? 5 : S - 5), cy = py + (dy > 0 ? 5 : S - 5);
            ctx.beginPath(); ctx.moveTo(cx + dx * c, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + dy * c); ctx.stroke();
          }
          // 선택 섹터 슬롯에는 섹터 번호를 옅게 표시
          if (sel && sec > 0) {
            ctx.save();
            ctx.fillStyle = 'rgba(226,246,178,0.55)';
            ctx.font = "800 22px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
            ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
            ctx.fillText(String(sec), px + S / 2, py + S / 2);
            ctx.restore();
          }
        }
      }
    }
    if (hover.x >= 0) {
      const ok = hover.ok;
      const px = hover.x * 32, py = hover.y * 32, S = 64;
      ctx.fillStyle = ok ? 'rgba(80,255,190,0.34)' : 'rgba(255,70,90,0.34)';
      ctx.fillRect(px + 1, py + 1, S - 2, S - 2);
      ctx.strokeStyle = ok ? '#8dffcf' : '#ff8578';
      ctx.lineWidth = 3;
      ctx.strokeRect(px + 2, py + 2, S - 4, S - 4);
      if (ok) {
        ctx.fillStyle = 'rgba(220,255,245,0.9)';
        ctx.beginPath(); ctx.arc(px + S / 2, py + S / 2, 3.4, 0, 7); ctx.fill();
      }
    }
    ctx.restore();
  }

  function drawGhost(state, t) {
    const x = hover.x * 32 + 32, y = hover.y * 32 + 32;   // 2×2 슬롯 중심
    ctx.save();
    ctx.globalAlpha = 0.72;
    if (state.buildMode.kind === 'unit' || state.buildMode.kind === 'move') {
      ART.drawAlly(ctx, state.buildMode.key, x, y, t, -1.2);
    } else if (state.buildMode.type != null) {
      ART.drawTower(ctx, state.buildMode.type, x, y, t, { aim: -1.2, fa: -99 });
    }
    const gr = state.buildMode.range || 3.4;
    ctx.globalAlpha = 0.14;
    ctx.fillStyle = hover.ok ? '#7dffc0' : '#ff7d70';
    ctx.beginPath(); ctx.arc(x, y, gr * 32, 0, 7); ctx.fill();
    ctx.globalAlpha = 0.5;
    ctx.strokeStyle = hover.ok ? '#7dffc0' : '#ff7d70';
    ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.arc(x, y, gr * 32, 0, 7); ctx.stroke();
    ctx.restore();
  }

  function drawSelection(tw, t, kind) {
    const x = tw.x * 32, y = tw.y * 32;
    ctx.save();
    ctx.strokeStyle = 'rgba(120,255,190,0.18)';
    ctx.fillStyle = 'rgba(90,255,180,0.07)';
    ctx.lineWidth = 1.4;
    const ringR = tw.range || 3.4;
    ctx.beginPath(); ctx.arc(x, y, ringR * 32, 0, 7); ctx.fill(); ctx.stroke();
    const s = 34, o2 = 9;   // 2×2 슬롯(64px)을 감싸는 선택 브래킷
    ctx.strokeStyle = '#7dffc0'; ctx.lineWidth = 3.4;
    for (const [dx, dy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      ctx.beginPath();
      ctx.moveTo(x + dx * s, y + dy * s - dy * o2);
      ctx.lineTo(x + dx * s, y + dy * s);
      ctx.lineTo(x + dx * s - dx * o2, y + dy * s);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawFx(t, dt) {
    for (let i = fx.length - 1; i >= 0; i--) {
      const e = fx[i];
      e.t += dt;
      const k = Math.min(1, e.t / e.dur);
      if (e.k === 'bolt') {
        const px = e.x0 + (e.x1 - e.x0) * k, py = e.y0 + (e.y1 - e.y0) * k;
        ctx.strokeStyle = e.col || 'rgba(150,235,255,0.9)';
        ctx.lineWidth = 2.4; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(px - (e.x1 - e.x0) * 0.12, py - (e.y1 - e.y0) * 0.12); ctx.lineTo(px, py); ctx.stroke();
        ctx.fillStyle = '#eafcff'; ctx.beginPath(); ctx.arc(px, py, 2.4, 0, 7); ctx.fill();
      } else if (e.k === 'proj') {
        // 원거리 투사체 — 잔상 꼬리 + 밝은 탄두. arc>0 이면 포물선(탱크 포격)
        const px = e.x0 + (e.x1 - e.x0) * k;
        const py = e.y0 + (e.y1 - e.y0) * k - Math.sin(k * Math.PI) * (e.arc || 0);
        const dx = e.x1 - e.x0, dy = e.y1 - e.y0, d = Math.hypot(dx, dy) || 1;
        const tl = Math.min(18, d * (e.trail || 0.2));
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        ctx.lineCap = 'round';
        ctx.strokeStyle = e.col; ctx.globalAlpha = 0.75;
        ctx.lineWidth = e.size * 0.9;
        ctx.beginPath(); ctx.moveTo(px - dx / d * tl, py - dy / d * tl - (Math.cos(k * Math.PI) * (e.arc || 0))); ctx.lineTo(px, py); ctx.stroke();
        ctx.globalAlpha = 1;
        ctx.fillStyle = e.core || '#fff6d8'; ctx.beginPath(); ctx.arc(px, py, e.size, 0, 7); ctx.fill();
        ctx.fillStyle = e.col; ctx.globalAlpha = 0.5; ctx.beginPath(); ctx.arc(px, py, e.size + 1.8, 0, 7); ctx.fill();
        ctx.restore();
      } else if (e.k === 'beam') {
        // 즉시 명중 빔(고스트 저격 · 하이템플러 스톰 · 근거리 스플래시) — 점점 얇아지며 사라짐
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        ctx.globalAlpha = 1 - k * 0.85;
        ctx.strokeStyle = e.col || '#9fe4ff'; ctx.lineWidth = (e.w || 2.4) * (1 - k * 0.5); ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(e.x0, e.y0); ctx.lineTo(e.x1, e.y1); ctx.stroke();
        ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(e.x1, e.y1, 3 + k * 5, 0, 7); ctx.fill();
        ctx.restore();
      } else if (e.k === 'slash') {
        // 근접 타격 섬광 — 칼이 지나간 호(弧)
        ctx.save();
        ctx.globalAlpha = 1 - k;
        ctx.strokeStyle = e.col || '#e8fbff'; ctx.lineWidth = 2.2; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.arc(e.x, e.y, 10 + k * 8, (e.a || 0) - 0.7 + k * 0.4, (e.a || 0) + 0.7 + k * 0.4); ctx.stroke();
        ctx.restore();
      } else if (e.k === 'flame') {
        // 화염방사 — 부채꼴 주황 불길
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        ctx.globalAlpha = (1 - k) * 0.85;
        const ex = e.x0 + (e.x1 - e.x0) * Math.min(1, k * 2.2), ey = e.y0 + (e.y1 - e.y0) * Math.min(1, k * 2.2);
        const g = ctx.createRadialGradient(ex, ey, 1, ex, ey, 16 + k * 10);
        g.addColorStop(0, '#fff2c0'); g.addColorStop(0.45, '#ff9a3c'); g.addColorStop(1, 'rgba(200,60,10,0)');
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(ex, ey, 16 + k * 10, 0, 7); ctx.fill();
        ctx.restore();
      } else if (e.k === 'shell') {
        const px = e.x0 + (e.x1 - e.x0) * k, py = e.y0 + (e.y1 - e.y0) * k - Math.sin(k * Math.PI) * 30;
        const sz = e.big ? 4.2 : 2.8;
        ctx.fillStyle = '#ffdca8'; ctx.beginPath(); ctx.arc(px, py, sz, 0, 7); ctx.fill();
        ctx.fillStyle = 'rgba(255,150,60,0.55)'; ctx.beginPath(); ctx.arc(px, py, sz + 1.8, 0, 7); ctx.fill();
      } else if (e.k === 'spark') {
        ctx.globalAlpha = 1 - k;
        ctx.fillStyle = e.col;
        ctx.beginPath(); ctx.arc(e.x, e.y, 2 + k * 5, 0, 7); ctx.fill();
        ctx.globalAlpha = 1;
      } else if (e.k === 'boom') {
        ctx.globalAlpha = (1 - k) * 0.9;
        const r = e.r * (0.3 + k * 0.9);
        const g = ctx.createRadialGradient(e.x, e.y, 0, e.x, e.y, r);
        g.addColorStop(0, e.core || '#fff6d8'); g.addColorStop(0.45, e.col); g.addColorStop(1, 'rgba(120,40,10,0)');
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(e.x, e.y, r, 0, 7); ctx.fill();
        // 충격파 링
        ctx.strokeStyle = e.col; ctx.globalAlpha = (1 - k) * 0.75; ctx.lineWidth = 2.2;
        ctx.beginPath(); ctx.arc(e.x, e.y, r * 0.92, 0, 7); ctx.stroke();
        ctx.globalAlpha = 1;
      } else if (e.k === 'flare') {
        const r = e.r * (0.5 + k * 1.1);
        ctx.globalAlpha = (1 - k) * 0.95;
        const g = ctx.createRadialGradient(e.x, e.y, 0, e.x, e.y, r);
        g.addColorStop(0, '#fff8e0'); g.addColorStop(0.35, '#ffb347'); g.addColorStop(0.75, 'rgba(255,110,30,0.55)'); g.addColorStop(1, 'rgba(180,50,10,0)');
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(e.x, e.y, r, 0, 7); ctx.fill();
        ctx.globalAlpha = 1;
      } else if (e.k === 'scan') {
        const cx = cw / 2, cy = ch / 2;
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        const rr = Math.max(cw, ch) * 0.75 * k;
        ctx.strokeStyle = `rgba(120,220,255,${0.7 * (1 - k)})`; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(cx, cy, rr, 0, 7); ctx.stroke();
        ctx.strokeStyle = `rgba(160,240,255,${0.4 * (1 - k)})`; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(cx, cy, rr * 0.7, 0, 7); ctx.stroke();
        ctx.restore();
      } else if (e.k === 'line') {
        ctx.globalAlpha = 1 - k * 0.7;
        ctx.strokeStyle = e.col || '#f0d8ff'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(e.x0, e.y0); ctx.lineTo(e.x1, e.y1); ctx.stroke();
        ctx.globalAlpha = 1;
      } else if (e.k === 'death') {
        ART.deathDraw(ctx, e.ti, e.x, e.y, k, e.dir || 1);
      } else if (e.k === 'adeath') {
        const ti = typeof ART.mtypeIndex === 'function' ? ART.mtypeIndex(e.uk) : -1;
        if (ti >= 0) ART.deathDraw(ctx, ti, e.x, e.y, k, 1);
        else {
          ctx.globalAlpha = (1 - k) * 0.8;
          ctx.strokeStyle = '#7fd8ff'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(e.x, e.y - 8, 6 + k * 16, 0, 7); ctx.stroke();
          ctx.globalAlpha = 1;
        }
      } else if (e.k === 'dust') {
        ctx.globalAlpha = (1 - k) * 0.7;
        ctx.strokeStyle = '#9fb4c6'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.ellipse(e.x, e.y, 6 + k * 22, 3 + k * 10, 0, 0, 7); ctx.stroke();
        ctx.globalAlpha = 1;
      } else if (e.k === 'sell') {
        ctx.globalAlpha = (1 - k) * 0.9;
        for (let j = 0; j < 8; j++) {
          const a = j * 0.8, d = k * 26;
          ctx.fillStyle = j % 2 ? '#ffd76a' : '#b8a06a';
          ctx.fillRect(e.x + Math.cos(a) * d, e.y - 6 + Math.sin(a) * d * 0.8 - k * 8, 2.5, 2.5);
        }
        ctx.globalAlpha = 1;
      } else if (e.k === 'upg') {
        ctx.globalAlpha = (1 - k) * 0.9;
        ctx.strokeStyle = '#a8ff9a'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(e.x, e.y - 6, 8 + k * 26, 0, 7); ctx.stroke();
        ctx.globalAlpha = 1;
      } else if (e.k === 'leak') {
        ctx.globalAlpha = 1 - k;
        ctx.fillStyle = '#ff5b52';
        ctx.font = 'bold 18px monospace'; ctx.textAlign = 'center';
        ctx.fillStyle = '#ff6a62';
        ctx.fillText('-' + e.d, e.x, e.y - 52 - k * 24);
        ctx.globalAlpha = 1;
      }
      if (k >= 1) fx.splice(i, 1);
    }
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      p.t += dt;
      p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 260 * dt;
      if (p.t >= p.life) { parts.splice(i, 1); continue; }
      ctx.globalAlpha = 1 - p.t / p.life;
      ctx.fillStyle = p.col;
      ctx.fillRect(p.x - p.r / 2, p.y - p.r / 2, p.r, p.r);
      ctx.globalAlpha = 1;
    }
    for (let i = texts.length - 1; i >= 0; i--) {
      const d = texts[i];
      d.t += dt;
      if (d.t >= d.dur) { texts.splice(i, 1); continue; }
      const k = d.t / d.dur;
      ctx.globalAlpha = k < 0.15 ? k / 0.15 : 1 - Math.max(0, (k - 0.6) / 0.4);
      ctx.font = d.big ? 'bold 15px monospace' : 'bold 12px monospace';
      ctx.textAlign = 'center';
      if (d.big) { ctx.fillStyle = '#3a1a00'; ctx.fillText(d.txt + '!', d.x + 1, d.y - k * 22 + 1); ctx.fillStyle = d.col; ctx.fillText(d.txt + '!', d.x, d.y - k * 22); ctx.globalAlpha = 1; continue; }
      ctx.fillStyle = '#000'; ctx.fillText(d.txt, d.x + 1, d.y - k * 22 + 1);
      ctx.fillStyle = d.col; ctx.fillText(d.txt, d.x, d.y - k * 22);
      ctx.globalAlpha = 1;
    }
  }

  /** 💠 유닛 선택 구역 — 1|2 / 3|4 패드 위 비콘 4개(세트 4종) + 세트 유닛 미리보기 (동적) */
  function drawSelectZone(ctx, state, t) {
    const Z = MAP.ZONES.select;
    const zx = Z.x * 32, zy = Z.y * 32, zw = Z.w * 32, zh = Z.h * 32;
    const halfW = cw / 2 / zoomF, halfH = ch / 2 / zoomF;   // 화면 반폭/반높이 (월드 px)
    const vL = camX - halfW - 90, vR = camX + halfW + 90;
    const vT = camY - halfH - 90, vB = camY + halfH + 90;
    if (zx > vR || zx + zw < vL || zy > vB || zy + zh < vT) return;
    const sets = state.sets || [];
    const me = state.me;
    const picks = (me && me.pk) || [-1, -1, -1, -1];
    const nextPick = (me && me.pkx) || 0;
    const hov = state.hoverSel || null;
    const doneN = picks.filter(p => p >= 0).length;
    const gsec = state.gachaSec || 1;
    ctx.save();
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    ctx.font = "900 19px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
    const title = nextPick ? `💠 유닛 선택 구역 — 지금 ${nextPick}구역 차례 (${doneN}/4)`
      : `💠 유닛 선택 구역 — 편성 완료 (4/4) · ${gsec}구역 비콘을 클릭해 추가 뽑기 대상 선택`;
    ctx.strokeStyle = 'rgba(6,12,18,0.92)'; ctx.lineWidth = 6;
    ctx.strokeText(title, zx + zw / 2, zy - 18);
    ctx.fillStyle = nextPick ? '#9fd8ff' : '#a8ffc8';
    ctx.fillText(title, zx + zw / 2, zy - 18);
    ctx.restore();

    for (let sec = 1; sec <= 4; sec++) {
      const opts = sets[sec - 1] || [];
      const picked = picks[sec - 1];
      const isNext = nextPick === sec;
      const padO = SELECT_PADS[sec];
      const padX = (MAP.ZONES.select.x + padO.x) * 32, padY = (MAP.ZONES.select.y + padO.y) * 32;
      for (let j = 0; j < opts.length; j++) {
        const set = opts[j];
        const bp = beaconPos(sec, j);
        const mode = picked === j ? 'picked' : (picked >= 0 ? 'locked' : (isNext ? 'next' : 'idle'));
        const hover = !!(hov && hov.sec === sec && hov.set === j);
        const uArr = [];
        if (set && set.u) for (const uc of set.u) for (let c = 0; c < uc[1]; c++) uArr.push(SHOP_KEYS[uc[0]] || 'marine');
        const n = Math.max(1, uArr.length);
        for (let k = 0; k < uArr.length; k++) {
          const ang = -Math.PI / 2 + (k / n) * Math.PI * 2;
          const ux = bp.x + Math.cos(ang) * 62, uy = bp.y + Math.sin(ang) * 50 + 16;
          const key = uArr[k];
          const box = ART.allySize ? ART.allySize(key) : 44;
          const sc = Math.min(0.95, 48 / Math.max(18, box));
          ctx.save();
          ctx.globalAlpha = picked >= 0 && picked !== j ? 0.34 : 1;
          ART.drawAlly(ctx, key, ux, uy, t + k * 0.35, ang + Math.PI / 2, 0, sc);
          ctx.restore();
        }
        ART.drawBeacon(ctx, bp.x, bp.y + 6, t, mode, hover);
        if (set) {
          ctx.save();
          ctx.font = "800 12px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
          const label = set.n;
          const tw = ctx.measureText(label).width + 16;
          const ly = bp.y + 90;
          ctx.fillStyle = picked === j ? 'rgba(12,48,28,0.94)' : (isNext && picked < 0 ? 'rgba(14,34,58,0.94)' : 'rgba(8,14,22,0.88)');
          ctx.strokeStyle = picked === j ? 'rgba(130,255,180,0.92)' : (isNext && picked < 0 ? 'rgba(120,200,255,0.88)' : 'rgba(90,120,150,0.6)');
          ctx.lineWidth = 1.4;
          roundRect(ctx, bp.x - tw / 2, ly - 9, tw, 18, 4);
          ctx.fill(); ctx.stroke();
          ctx.fillStyle = picked === j ? '#b6ffd0' : (isNext && picked < 0 ? '#d6efff' : '#9fb4c8');
          ctx.fillText(label, bp.x, ly + 0.5);
          ctx.font = "700 10px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
          if (picked === j) { ctx.fillStyle = '#8cffc0'; ctx.fillText('✓ 선택 완료', bp.x, ly + 17); }
          else if (isNext && picked < 0) { ctx.fillStyle = '#ffe9a3'; ctx.fillText('클릭해서 선택', bp.x, ly + 17); }
          ctx.restore();
        }
      }
      // 패드 상단 상태 뱃지
      ctx.save();
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
      ctx.font = "800 13px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
      const gTarget = !nextPick && gsec === sec;
      const txt = picked >= 0
        ? (nextPick === 0 ? `${sec}구역 ${gTarget ? '🎲 추가 뽑기 대상' : '✓ ' + (opts[picked] ? opts[picked].n : '')}` : `${sec}구역 ✓ ${opts[picked] ? opts[picked].n : ''}`)
        : (isNext ? `${sec}구역 — 비콘 선택!` : `${sec}구역`);
      ctx.strokeStyle = 'rgba(6,12,8,0.92)'; ctx.lineWidth = 4;
      ctx.strokeText(txt, padX + 11 * 16, padY + 13);
      ctx.fillStyle = gTarget ? '#ffe9a3' : (picked >= 0 ? '#a8ffc8' : (isNext ? '#ffe9a3' : 'rgba(210,238,170,0.78)'));
      ctx.fillText(txt, padX + 11 * 16, padY + 13);
      if (gTarget) {
        ctx.strokeStyle = 'rgba(255,233,163,0.9)'; ctx.lineWidth = 3;
        ctx.setLineDash([10, 6]); ctx.lineDashOffset = -(t * 24) % 16;
        ctx.strokeRect(padX + 6, padY + 4, 5 * 32 - 12, 5 * 32 - 8);
        ctx.setLineDash([]);
      }
      ctx.restore();
    }
  }

  /** 🏛️ 업그레이드 건물 구역 — 건물 4동 + 이름/레벨 명판 (동적) */
  function drawUpgradeZone(ctx, state, t) {
    const Z = MAP.ZONES.upgrade;
    const zx = Z.x * 32, zy = Z.y * 32, zw = Z.w * 32, zh = Z.h * 32;
    const halfW = cw / 2 / zoomF, halfH = ch / 2 / zoomF;
    const vL = camX - halfW - 130, vR = camX + halfW + 130;
    const vT = camY - halfH - 100, vB = camY + halfH + 100;
    if (zx > vR || zx + zw < vL || zy > vB || zy + zh < vT) return;
    const blds = state.blds || [];
    const me = state.me;
    ctx.save();
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    ctx.font = "900 19px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
    ctx.strokeStyle = 'rgba(8,10,14,0.92)'; ctx.lineWidth = 6;
    const title = '🏛️ 업그레이드 건물 구역 — 건물 클릭 → 전투 보상으로 업그레이드';
    ctx.strokeText(title, zx + zw / 2, zy - 18);
    ctx.fillStyle = '#ffe08a';
    ctx.fillText(title, zx + zw / 2, zy - 18);
    ctx.restore();
    for (let i = 0; i < blds.length; i++) {
      const b = blds[i];
      const p = bldPos(i);
      const active = state.bld === i;
      const hover = state.hoverBld === i;
      ctx.save();
      if (hover && !active) {
        ctx.strokeStyle = 'rgba(255,233,163,0.78)'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.ellipse(p.x, p.y + 28, 76, 29, 0, 0, TAU); ctx.stroke();
      }
      ART.drawBuildingArt(ctx, i, p.x, p.y - 4, t, active, 1.0);
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
      const nameY = p.y + 62;
      const bname = b.s || b.n;
      ctx.font = "900 13px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
      ctx.strokeStyle = 'rgba(6,8,12,0.92)'; ctx.lineWidth = 4;
      ctx.strokeText(bname, p.x, nameY);
      ctx.fillStyle = active ? '#ffe9a3' : '#e8e2cf';
      ctx.fillText(bname, p.x, nameY);
      ctx.font = "700 11px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
      const lvs = (b.ups || []).map(k => `${UPG_LABEL_KO[k] || k} Lv.${upLvOf(me, k)}`).join(' · ');
      ctx.strokeStyle = 'rgba(6,8,12,0.92)'; ctx.lineWidth = 3.5;
      ctx.strokeText(lvs, p.x, nameY + 16);
      ctx.fillStyle = active ? '#b6ffd0' : '#9fb4c8';
      ctx.fillText(lvs, p.x, nameY + 16);
      if (active) {
        ctx.font = "700 10px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        ctx.fillStyle = '#ffe9a3';
        ctx.fillText('▼ 커맨드 카드에서 업그레이드 선택', p.x, nameY + 31);
      }
      ctx.restore();
    }
  }

  /** 미니맵 — 3개 구역 패널(⚔️ 방어 전장 76×70 / 💠 유닛 선택 1|2·3|4 / 🏛️ 업그레이드 건물) + 현재 카메라 뷰포트 프레임 */
  function drawMinimap(state) {
    const mc = document.getElementById('minimap');
    if (!mc) return;
    const mg = mc.getContext('2d');
    const W = mc.width, H = mc.height;
    mg.clearRect(0, 0, W, H);
    mg.fillStyle = '#080c12'; mg.fillRect(0, 0, W, H);
    const zoneNow = state.zone || 'battle';
    const minis = ART.terrainMini ? ART.terrainMini() : null;
    const me = state.specMe || state.me;
    const picks = (me && me.pk) || [-1, -1, -1, -1];
    const nextPick = (me && me.pkx) || 0;
    const sets = state.sets || [];
    const tNow = performance.now() / 1000;
    const pulse = 0.5 + 0.5 * Math.sin(tNow * 4);

    const panel = (key, P, label) => {
      const active = zoneNow === key;
      mg.fillStyle = '#0d1219'; mg.fillRect(P.x - 2, P.y - 2, P.w + 4, P.h + 4);
      if (minis && minis[key]) mg.drawImage(minis[key], P.x, P.y, P.w, P.h);
      else { mg.fillStyle = '#141b24'; mg.fillRect(P.x, P.y, P.w, P.h); }
      mg.strokeStyle = active ? '#ffe9a3' : 'rgba(110,140,170,0.55)';
      mg.lineWidth = active ? 2.2 : 1;
      mg.strokeRect(P.x - 0.5, P.y - 0.5, P.w + 1, P.h + 1);
      mg.font = "800 10px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
      mg.textAlign = 'left'; mg.textBaseline = 'middle';
      mg.fillStyle = active ? '#ffe9a3' : '#b8c8d8';
      mg.fillText(label, P.x, P.y - 10);
    };
    panel('battle', MINI_PANELS.battle, '⚔️ 방어 전장 (1~4구역)');
    panel('select', MINI_PANELS.select, '💠 유닛 선택 1|2 · 3|4');
    panel('upgrade', MINI_PANELS.upgrade, '🏛️ 업그레이드 건물');

    // ⚔️ 전투 전장 마커 — 적(빨강)·아군(청록)·코어(파랑)·입구(보라)
    {
      const P = MINI_PANELS.battle;
      const sx = P.w / (MAP.GX * 32), sy = P.h / (MAP.GY * 32);
      mg.save();
      mg.beginPath(); mg.rect(P.x, P.y, P.w, P.h); mg.clip();
      if (me) {
        for (const m of (me.monsters || [])) {
          const mx = P.x + (m.dispX != null ? m.dispX : m.x) * 32 * sx, my = P.y + (m.dispY != null ? m.dispY : m.y) * 32 * sy;
          const big = (m.sc || 1) > 1.05;
          mg.fillStyle = big ? '#ffb347' : '#ff5b52';
          mg.beginPath(); mg.arc(mx, my, big ? 2.4 : 1.3, 0, Math.PI * 2); mg.fill();
        }
        for (const u of (me.units || [])) {
          const ux = P.x + u.x * 32 * sx, uy = P.y + u.y * 32 * sy;
          mg.fillStyle = '#63f0d0';
          mg.fillRect(ux - 1.5, uy - 1.5, 3, 3);
        }
        const cx = P.x + (MAP.EXIT[0] + 0.5) * 32 * sx, cy = P.y + (MAP.EXIT[1] + 0.5) * 32 * sy;
        const lr = Math.max(0, Math.min(1, (me.l || 0) / (me.lm || 1000)));
        mg.strokeStyle = lr > 0.5 ? '#5ae0ff' : lr > 0.25 ? '#ffd76a' : '#ff6a5a';
        mg.lineWidth = 1.6;
        mg.beginPath(); mg.arc(cx, cy, 5, 0, Math.PI * 2); mg.stroke();
        mg.fillStyle = mg.strokeStyle;
        mg.beginPath(); mg.arc(cx, cy, 2.0, 0, Math.PI * 2); mg.fill();
      }
      // 현재 카메라가 보고 있는 영역 — 하늘색/흰색 사각형 프레임 (미니맵 클릭·드래그로 이동)
      if (zoneNow === 'battle') {
        const vr = viewRect();
        const bx = P.x + Math.max(0, Math.min(1, vr.x0 / (MAP.GX * 32))) * P.w;
        const by = P.y + Math.max(0, Math.min(1, vr.y0 / (MAP.GY * 32))) * P.h;
        const bx2 = P.x + Math.max(0, Math.min(1, vr.x1 / (MAP.GX * 32))) * P.w;
        const by2 = P.y + Math.max(0, Math.min(1, vr.y1 / (MAP.GY * 32))) * P.h;
        const rw = Math.max(3, bx2 - bx), rh = Math.max(3, by2 - by);
        mg.fillStyle = 'rgba(180,238,255,0.16)';
        mg.fillRect(bx, by, rw, rh);
        mg.strokeStyle = 'rgba(235,252,255,0.96)'; mg.lineWidth = 1.8;
        mg.strokeRect(bx + 0.8, by + 0.8, rw - 1.6, rh - 1.6);
      }
      mg.restore();
    }

    // 💠 유닛 선택 패널 — 1|2 / 3|4 패드 선택 상태
    {
      const P = MINI_PANELS.select;
      for (let sec = 1; sec <= 4; sec++) {
        const po = SELECT_PADS[sec];
        const x0 = P.x + (po.x / 24) * P.w, y0 = P.y + (po.y / 24) * P.h;
        const w = (11 / 24) * P.w, h = (11 / 24) * P.h;
        const picked = picks[sec - 1];
        const isNext = nextPick === sec;
        mg.save();
        if (picked >= 0) {
          mg.fillStyle = 'rgba(90,230,140,0.30)';
          mg.strokeStyle = '#8cffc0'; mg.lineWidth = 1.6;
          mg.fillRect(x0, y0, w, h); mg.strokeRect(x0 + 0.5, y0 + 0.5, w - 1, h - 1);
          mg.fillStyle = '#b6ffd0'; mg.font = "bold 10px monospace"; mg.textAlign = 'center'; mg.textBaseline = 'middle';
          mg.fillText('✓', x0 + w - 9, y0 + 9);
        } else if (isNext) {
          mg.fillStyle = `rgba(255,233,163,${0.10 + pulse * 0.14})`;
          mg.strokeStyle = `rgba(255,233,163,${0.55 + pulse * 0.4})`; mg.lineWidth = 2;
          mg.fillRect(x0, y0, w, h); mg.strokeRect(x0 + 0.5, y0 + 0.5, w - 1, h - 1);
        } else if (picks[sec - 1] < 0 && nextPick > 0 && sec > nextPick) {
          mg.strokeStyle = 'rgba(150,170,190,0.45)'; mg.lineWidth = 1;
          mg.setLineDash([3, 3]); mg.strokeRect(x0 + 0.5, y0 + 0.5, w - 1, h - 1); mg.setLineDash([]);
        }
        mg.restore();
      }
      if (zoneNow === 'select') {
        mg.strokeStyle = 'rgba(235,252,255,0.96)'; mg.lineWidth = 1.8;
        mg.strokeRect(P.x + 1, P.y + 1, P.w - 2, P.h - 2);
      }
    }

    // 🏛️ 업그레이드 패널 — 건물 4동 표시 + 선택 링
    {
      const P = MINI_PANELS.upgrade, Z = MAP.ZONES.upgrade;
      const cols = ['#ffb066', '#9be07a', '#7fd0ff', '#ffe08a'];
      for (let i = 0; i < 4; i++) {
        const bp = bldPos(i);
        const bx = P.x + ((bp.x / 32 - Z.x) / Z.w) * P.w, by = P.y + ((bp.y / 32 - Z.y) / Z.h) * P.h;
        mg.fillStyle = cols[i];
        mg.beginPath(); mg.arc(bx, by, 4.2, 0, Math.PI * 2); mg.fill();
        if (state.bld === i) {
          mg.strokeStyle = '#ffe9a3'; mg.lineWidth = 1.8;
          mg.beginPath(); mg.arc(bx, by, 7.5, 0, Math.PI * 2); mg.stroke();
        }
      }
    }

    // 범례 + 편성 현황 (아래쪽)
    {
      const X = 6, Y = 182;
      mg.font = "700 9.5px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
      mg.textAlign = 'left'; mg.textBaseline = 'middle';
      mg.fillStyle = '#8fa8c0';
      mg.fillText('● 아군  ● 적  ◎ 코어 · 패널 클릭/드래그 = 카메라·구역 전환', X, Y);
      mg.fillText('1~4구역 편성 (1→2→3→4 순서 · 전투 중 칩 = 섹터 점프):', X, Y + 14);
      for (let sec = 1; sec <= 4; sec++) {
        const picked = picks[sec - 1];
        const nm = picked >= 0 ? (sets[sec - 1] && sets[sec - 1][picked] ? sets[sec - 1][picked].n : '선택됨') : '미선택';
        const col = picked >= 0 ? '#a8ffc8' : (nextPick === sec ? '#ffe9a3' : '#6f8498');
        mg.fillStyle = col;
        mg.font = "800 9.5px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        const cx = X + ((sec - 1) % 2) * 120, cy = Y + 29 + Math.floor((sec - 1) / 2) * 14;
        mg.fillText(`${sec}구역 ${picked >= 0 ? '✓' : (nextPick === sec ? '▶' : '·')} ${nm}`, cx, cy);
      }
    }
  }

  /** 미니맵 배틀 패널 좌표(px) → 전장 타일 좌표 (클릭·드래그 카메라 이동용) */
  function minimapBattleTile(px, py) {
    const P = MINI_PANELS.battle;
    const tx = ((px - P.x) / P.w) * MAP.GX;
    const ty = ((py - P.y) / P.h) * MAP.GY;
    return { tx: Math.max(0, Math.min(MAP.GX, tx)), ty: Math.max(0, Math.min(MAP.GY, ty)) };
  }

  // ---- 3구역 클릭/호버 판정 도우미 (main.js 입력 처리 · 테스트용) ----
  function zoneAtWorld(wx, wy) {
    const tx = wx / 32, ty = wy / 32;
    for (const k in MAP.ZONES) {
      const z = MAP.ZONES[k];
      if (tx >= z.x && tx < z.x + z.w && ty >= z.y && ty < z.y + z.h) return k;
    }
    return null;
  }
  function beaconAt(wx, wy, sets) {
    if (zoneAtWorld(wx, wy) !== 'select') return null;
    const R2 = (SELECT_CELL_R * 32) ** 2;
    for (let sec = 1; sec <= 4; sec++) {
      const nopts = (sets && sets[sec - 1] && sets[sec - 1].length) || 4;
      for (let j = 0; j < nopts; j++) {
        const bp = beaconPos(sec, j);
        if ((wx - bp.x) ** 2 + (wy - (bp.y + 6)) ** 2 <= R2) return { sec, set: j };
      }
    }
    return null;
  }
  function buildingAt(wx, wy) {
    if (zoneAtWorld(wx, wy) !== 'upgrade') return null;
    let best = null, bd = 1e9;
    for (let i = 0; i < 4; i++) {
      const p = bldPos(i);
      const d2 = (wx - p.x) ** 2 + (wy - (p.y + 6)) ** 2;
      if (d2 < bd) { bd = d2; best = i; }
    }
    return bd <= (92 ** 2) ? best : null;
  }
  function minimapPanelAt(px, py) {
    for (const k in MINI_PANELS) {
      const P = MINI_PANELS[k];
      if (px >= P.x && px <= P.x + P.w && py >= P.y && py <= P.y + P.h) return k;
    }
    return null;
  }

  function putHover(wx, wy) {
    // 2×2 유닛 슬롯(짝수 정렬 앵커)로 스냅 — 슬롯의 어느 타일을 가리켜도 같은 슬롯
    let gx = Math.floor(wx / 32), gy = Math.floor(wy / 32);
    gx -= gx & 1; gy -= gy & 1;
    hover.x = gx; hover.y = gy;
    return { gx, gy };
  }
  function clearHover() { hover.x = -1; hover.y = -1; }

  return {
    init, resize, draw, pan, panTiles, zoomAt, focusCenter, focusZone, focusSector, centerOnWorld,
    screenToWorld, worldToScreen, adaptQuality, viewRect, sectorCenter, battleDefaultZoom, minimapBattleTile,
    tileSpan: () => cw / (zoomF * 32),
    moveHintInfo,
    addFx, burst, putHover, clearHover, drawMinimap, drawSelectZone, drawUpgradeZone,
    zoneAtWorld, beaconAt, buildingAt, minimapPanelAt, zonePx,
    get zone() { return curZone; },
    get padTop() { return padT; },
    get hover() { return hover; },
    get camX() { return camX; }, set camX(v) { camX = v; clampCam(); },
    get camY() { return camY; }, set camY(v) { camY = v; clampCam(); },
    get tweening() { return !!camTween; },
    addShake(v) { /* 화면 흔들림 제거 — 호출은 받아도 카메라에 아무 변화 없음 */ },
    shake: () => 0,
    flashLeak(v) { leakFlash = Math.max(leakFlash, v); },
    zoom: () => zoomF,
  };
})();
