/* =========================================================================
   render.js — XY 성큰디펜스 렌더러 (애쉬월드 오픈 전장 / 아군 / 몬스터 / 미니맵)
   ========================================================================= */
'use strict';

const SHOP_KEYS = ['zergling', 'marine', 'zealot', 'firebat', 'vulture', 'hydralisk', 'dragoon', 'goliath',
  'ghost', 'mutalisk', 'darktemplar', 'hightemplar', 'tank', 'lurker', 'reaver', 'archon', 'guardian',
  'torrasque', 'rayner', 'kerrigan', 'battlecruiser'];
const SPAWN_PT = [MAP.SPAWN[0] + 0.5, MAP.SPAWN[1] + 0.5];
const EXIT_PT = [MAP.EXIT[0] + 0.5, MAP.EXIT[1] + 0.5];
/* 서버가 적의 실제 좌표(x,y)를 내려주므로 클라이언트는 속도 시뮬레이션 없이
   부드럽게 보간만 한다 (광폭 통로의 횡대 이동을 그대로 재현). */

const Renderer = (() => {
  let cv = null, ctx = null, cw = 0, ch = 0, dpr = 1;
  let dprCap = 2, qChanged = 0, qSlow = 0, qFast = 0;   // 적응형 해상도
  let camX = MAP.ZW / 2, camY = MAP.ZH / 2, zoomF = 1;
  let fx = [], texts = [], parts = [];
  let hover = { x: -1, y: -1, ok: false };
  let shake = 0, leakFlash = 0;
  let backdrop = null;
  let userZoomed = false;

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

  // ---- 상단 HUD(라운드 배지·자원 HUD·접속자 바·관전 배지)가 맵 위를 덮지 않도록 여백 확보 ----
  //  · 데스크톱: 좌상단 stageBadge/onlineBar · 우상단 resHud 가 1섹터(오른쪽 위 5×5 코너)를 가리지 않게
  //  · 모바일 가로: 탑바 아래 fixed resHud(맵 오른쪽 위) 높이만큼 맵을 아래로 내려 전체 전장이 한눈에 들어온다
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
    for (const id of ['stageBadge', 'resHud', 'onlineBar', 'specBar']) {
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
      if (l + w <= cvL + 1 || l >= cvL + cwCss - 1) continue;   // 가로로 캔버스 밖
      if (t + h <= cvT + 1) continue;                            // 탑바 안(캔버스 위) — 맵을 가리지 않음
      bottom = Math.max(bottom, Math.min(chCss * 0.5, t + h - cvT));
    }
    return Math.max(0, bottom + 2);
  }

  function autoZoom() {
    // 맵 전체가 상단 HUD 아래 가용 영역에 한눈에 들어오도록 맞춘다 (핀치/휠로 확대)
    padT = hudTopInset();
    const availW = Math.max(120, cw - padX * 2);
    const availH = Math.max(100, ch - padT - padB);
    return Math.min(availW / MAP.ZW, availH / MAP.ZH) * 0.985;
  }

  /** 맵을 상단 HUD 아래 가용 영역의 세로 중앙에 놓는 카메라 y */
  function autoCenterY() {
    const targetY = (padT + (ch - padB)) / 2;
    return MAP.ZH / 2 - (targetY - ch / 2) / zoomF;
  }

  function resize() {
    // offsetWidth/offsetHeight = 레이아웃 크기 (body 회전(가로 강제) 변환에 영향받지 않는다)
    dpr = Math.min(dprCap, window.devicePixelRatio || 1);
    cw = Math.max(280, cv.offsetWidth || window.innerWidth);
    ch = Math.max(200, cv.offsetHeight || window.innerHeight);
    cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    if (!userZoomed) { zoomF = autoZoom(); clampCam(); }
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
    const vw = cw / zoomF, vh = ch / zoomF;
    if (vw >= MAP.ZW) camX = MAP.ZW / 2;
    else camX = Math.max(vw / 2, Math.min(MAP.ZW - vw / 2, camX));
    if (vh >= MAP.ZH) camY = autoCenterY();
    else camY = Math.max(vh / 2, Math.min(MAP.ZH - vh / 2, camY));
  }

  function pan(dx, dy) { camX -= dx / zoomF; camY -= dy / zoomF; clampCam(); }

  function zoomAt(mx, my, delta) {
    userZoomed = true;
    const before = zoomF;
    const lo = fitZoom() * 0.9, hi = Math.max(lo * 3.2, 3.4);
    zoomF = Math.max(lo, Math.min(hi, zoomF * (delta > 0 ? 0.88 : 1.12)));
    if (zoomF !== before) {
      const k = 1 / before, k2 = 1 / zoomF;
      const wx = camX + (mx - cw / 2) * k, wy = camY + (my - ch / 2) * k;
      camX = wx - (mx - cw / 2) * k2; camY = wy - (my - ch / 2) * k2;
      clampCam();
    }
  }

  function focusCenter() { camX = MAP.ZW / 2; camY = MAP.ZH / 2; userZoomed = false; zoomF = autoZoom(); clampCam(); }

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
      shake = Math.max(shake, 0.24);
      SFX.play('scan');
      return;
    }
    if (e.k === 'dedupe') return;
    if (e.k === 'speed') return;
    if (e.k === 'sh') {
      const x0 = e.x * 32, y0 = e.y * 32, x1 = e.tx * 32, y1 = e.ty2 * 32;
      const w = e.w;
      if (e.st === 'line' || w === 'lurker') fx.push({ k: 'line', x0, y0, x1, y1, t: 0, dur: 0.22, col: '#f0c8ff' });
      else if (e.st === 'storm') fx.push({ k: 'bolt', x0, y0: y0 - 12, x1, y1: y1 - 10, t: 0, dur: 0.14, col: '#9fe4ff' });
      else if (e.st === 'scarab') fx.push({ k: 'shell', x0, y0: y0 - 8, x1, y1, t: 0, dur: 0.34, big: 1 });
      else if (w === 'tank' || w === 'shell') fx.push({ k: 'shell', x0, y0: y0 - 8, x1, y1, t: 0, dur: 0.32 });
      else if (w === 'unit' || w === 'cannon') fx.push({ k: 'bolt', x0, y0: y0 - 10, x1, y1: y1 - 8, t: 0, dur: 0.1 });
      else fx.push({ k: 'spark', x: x1, y: y1, t: 0, dur: 0.24, col: '#ffb347' });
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
      if (scarab) { shake = Math.max(shake, 0.42); SFX.play('tank'); }
    } else if (e.k === 'die') {
      fx.push({ k: 'death', x: e.x * 32, y: e.y * 32, ti: e.ti, t: 0, dur: 0.68, dir: 1 });
      // 선명한 주황색 폭발/체액 파편
      const dz = ART.MSPR[ART.MTYPES[e.ti]] || {};
      burst(e.x * 32, e.y * 32 - 8, '#ff8a2c', dz.boss || dz.sc ? 34 : 16);
      burst(e.x * 32, e.y * 32 - 8, '#ffd66a', dz.boss || dz.sc ? 16 : 8);
      fx.push({ k: 'flare', x: e.x * 32, y: e.y * 32 - 8, t: 0, dur: 0.26, r: dz.boss || dz.sc ? 46 : 24 });
      if (e.m) texts.push({ k: 'dmg', x: e.x * 32, y: e.y * 32 - 24, txt: '+' + e.m, t: 0, dur: 0.7, col: '#8fd6ff' });
      SFX.play('die', { v: dz.boss ? 1.4 : 1 });
      if (dz.sc) { shake = Math.max(shake, 0.5); SFX.play('boss'); }
    } else if (e.k === 'scan') {
      fx.push({ k: 'scan', t: 0, dur: 1.1 });
      SFX.play('scan');
    } else if (e.k === 'leak') {
      leakFlash = 0.7;
      fx.push({ k: 'leak', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5, d: e.d });
      shake = Math.max(shake, 0.5);
    } else if (e.k === 'built') {
      fx.push({ k: 'dust', x: e.x * 32, y: e.y * 32 + 6, t: 0, dur: 0.55 });
      SFX.play('build');
    } else if (e.k === 'sell') {
      fx.push({ k: 'sell', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5, m: e.m });
      SFX.play('sell');
    } else if (e.k === 'upg') {
      fx.push({ k: 'upg', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.5 });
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
    clampCam();
    drawSpaceBg(camX, camY);

    const z = zoomF;
    const sx = shake > 0 ? (Math.random() - 0.5) * shake * 10 : 0;
    const sy = shake > 0 ? (Math.random() - 0.5) * shake * 10 : 0;
    if (shake > 0) shake = Math.max(0, shake - dt * 1.6);

    ctx.save();
    ctx.translate(cw / 2 + sx, ch / 2 + sy);
    ctx.scale(z, z);
    ctx.translate(-camX, -camY);

    const PF = window.__prof ? performance.now() : 0;
    const mark = (k) => { if (window.__prof) { const n = performance.now(); window.__prof[k] = (window.__prof[k] || 0) + (n - (window.__prof.last || n)); window.__prof.last = n; } };
    if (window.__prof) window.__prof.last = PF;
    const terrain = ART.terrain();
    if (terrain) ctx.drawImage(terrain, 0, 0, MAP.ZW, MAP.ZH);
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
    const vL = (camX - halfW) * 32 - 72, vR = (camX + halfW) * 32 + 72;
    const vT = (camY - halfH) * 32 - 90, vB = (camY + halfH) * 32 + 60;
    const nowMs = performance.now();
    // 타일이 작은 화면(모바일 가로)에서 대형 유닛이 이웃 타일·아군을 가리지 않도록 상한을 둔다
    const tilePx = 32 * z;
    const capMon = (big) => (big ? 2.35 : 1.55) * Math.max(18, tilePx);
    const capAlly = (big) => (big ? 1.95 : 1.35) * Math.max(18, tilePx);
    // 아군 유닛 (단일 전장 어디에든 배치·길막)
    const allies = me ? (me.units || []) : [];
    allies.sort((a, b) => a.y - b.y);
    const selIds = (state.sel && state.sel.kind === 'unit') ? new Set(state.sel.ids || []) : null;
    for (const u of allies) {
      const ux = u.x * 32, uy = u.y * 32;
      if (ux < vL || ux > vR || uy < vT || uy > vB) continue;
      const rc = u.shotT ? Math.max(0, 1 - (nowMs - u.shotT) / 170) : 0;
      // 발밑의 옅은 모래빛 링 — 아군 위치 표시
      ctx.save();
      ctx.strokeStyle = 'rgba(255,226,160,0.45)'; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.ellipse(ux, uy + 3.5, 10.5, 4.6, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
      const abox = ART.allySize(u.key);
      const acap = capAlly(abox > 70);
      ART.drawAlly(ctx, u.key, ux, uy, t, u.aim, rc, abox > acap ? acap / abox : 1);
      // 아군 체력바 — 길막 유닛이 얼마나 버티는지 한눈에
      if (u.hp != null && u.hp < 0.999) {
        const bw = 20, by = uy - 24;
        ctx.fillStyle = 'rgba(0,0,0,0.72)'; ctx.fillRect(ux - bw / 2 - 0.5, by - 0.5, bw + 1, 4);
        ctx.fillStyle = u.hp > 0.5 ? '#6ff58f' : u.hp > 0.25 ? '#ffd76a' : '#ff7a6a';
        ctx.fillRect(ux - bw / 2, by, bw * Math.max(0, Math.min(1, u.hp)), 3);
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
      if (mwx < vL || mwx > vR || mwy < vT || mwy > vB) continue;
      const dirX = (m.faceX || 0) < -0.01 ? -1 : 1;
      const phase = (m.ph || 0) + (m.id || 0) * 0.37;
      const barHp = (many && !(m.sc > 1.05)) ? 1 : m.hp;
      const msc = m.sc || 1;
      const mbox = (typeof ART.monsterBox === 'function' ? ART.monsterBox(m.ti) : 60) * msc;
      const mcap = capMon(msc > 1.05);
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

    if (state.specMe == null && state.buildMode != null) drawBuildGrid(state);
    if (state.specMe == null && state.buildMode != null && hover.x >= 0) drawGhost(state, t);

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
        if (ids.has(u.id) && smap) fromSecs.add(smap[Math.floor(u.y)][Math.floor(u.x)]);
      }
    }
    if (mask) {
      for (let y = 0; y < MAP.GY; y++) {
        for (let x = 0; x < MAP.GX; x++) {
          if (!mask[y] || !mask[y][x]) continue;
          if (state.myUnitsAt && state.myUnitsAt.has(x + ',' + y)) continue;
          const px = x * 32, py = y * 32;
          const sec = smap ? smap[y][x] : 0;
          const full = sec > 0 && secCnt[sec - 1] >= secCap && !(kind === 'move' && fromSecs.has(sec));
          const sel = sec === selSec;
          // 코너 섹터 배치 그리드 (올리브그린) — 선택한 섹터는 밝게, 다른 섹터는 은은하게, 가득 찬 섹터는 붉게
          if (full) {
            ctx.fillStyle = `rgba(255,70,80,${0.10 + 0.05 * pulse})`;
            ctx.fillRect(px + 1.5, py + 1.5, 29, 29);
            ctx.strokeStyle = 'rgba(255,110,110,0.50)';
            ctx.lineWidth = 1;
            ctx.strokeRect(px + 2, py + 2, 28, 28);
            // 가득 참 표시 — 엑스
            ctx.strokeStyle = 'rgba(255,120,120,0.55)'; ctx.lineWidth = 1.4;
            ctx.beginPath(); ctx.moveTo(px + 10, py + 10); ctx.lineTo(px + 22, py + 22);
            ctx.moveTo(px + 22, py + 10); ctx.lineTo(px + 10, py + 22); ctx.stroke();
            continue;
          }
          ctx.fillStyle = sel ? `rgba(198,232,120,${0.20 * pulse + 0.08})` : `rgba(176,214,120,${0.07 * pulse + 0.035})`;
          ctx.fillRect(px + 1.5, py + 1.5, 29, 29);
          ctx.strokeStyle = sel ? `rgba(206,240,140,${0.66 * pulse + 0.24})` : `rgba(190,226,140,${0.30 * pulse + 0.13})`;
          ctx.lineWidth = sel ? 1.4 : 1;
          ctx.strokeRect(px + 2, py + 2, 28, 28);
          ctx.strokeStyle = sel ? 'rgba(230,250,180,0.95)' : 'rgba(214,240,165,0.55)';
          ctx.lineWidth = sel ? 1.8 : 1.4; ctx.lineCap = 'butt';
          const c = 5;
          for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
            const cx = px + (dx > 0 ? 3.5 : 28.5), cy = py + (dy > 0 ? 3.5 : 28.5);
            ctx.beginPath(); ctx.moveTo(cx + dx * c, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + dy * c); ctx.stroke();
          }
          // 선택 섹터 타일에는 섹터 번호를 옅게 표시
          if (sel && sec > 0) {
            ctx.save();
            ctx.fillStyle = 'rgba(226,246,178,0.55)';
            ctx.font = "800 15px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
            ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
            ctx.fillText(String(sec), px + 16, py + 16);
            ctx.restore();
          }
        }
      }
    }
    if (hover.x >= 0) {
      const ok = hover.ok;
      const px = hover.x * 32, py = hover.y * 32;
      ctx.fillStyle = ok ? 'rgba(80,255,190,0.34)' : 'rgba(255,70,90,0.34)';
      ctx.fillRect(px + 1, py + 1, 30, 30);
      ctx.strokeStyle = ok ? '#8dffcf' : '#ff8578';
      ctx.lineWidth = 2.4;
      ctx.strokeRect(px + 1.5, py + 1.5, 29, 29);
      if (ok) {
        ctx.fillStyle = 'rgba(220,255,245,0.9)';
        ctx.beginPath(); ctx.arc(px + 16, py + 16, 2.4, 0, 7); ctx.fill();
      }
    }
    ctx.restore();
  }

  function drawGhost(state, t) {
    const x = hover.x * 32 + 16, y = hover.y * 32 + 16;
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
    const s = 20, o2 = 5;
    ctx.strokeStyle = '#7dffc0'; ctx.lineWidth = 2.4;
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

  /** 미니맵 — 현재 보고 있는 구역(내 구역 또는 관전 중인 상대 구역)의 유닛·적·코어를 실시간 표시 */
  function drawMinimap(state) {
    const mc = document.getElementById('minimap');
    if (!mc) return;
    const mg = mc.getContext('2d');
    const W = mc.width, H = mc.height;
    const mini = ART.terrainMini ? ART.terrainMini() : null;
    mg.clearRect(0, 0, W, H);
    if (mini) mg.drawImage(mini, 0, 0, W, H);
    else { mg.fillStyle = '#101418'; mg.fillRect(0, 0, W, H); }
    const sx = W / MAP.ZW, sy = H / MAP.ZH;
    const k = W / 216;   // 마커 크기 배율 (작은 미니맵 216px 기준 → 큰 미니맵 380px)
    const me = state.specMe || state.me;
    if (!me) return;
    // 적 (빨간 점 / 보스는 주황 큰 점)
    for (const m of (me.monsters || [])) {
      const mx = (m.dispX != null ? m.dispX : m.x) * 32 * sx, my = (m.dispY != null ? m.dispY : m.y) * 32 * sy;
      const big = (m.sc || 1) > 1.05;
      mg.fillStyle = big ? '#ffb347' : '#ff5b52';
      mg.beginPath(); mg.arc(mx, my, (big ? 2.8 : 1.6) * k, 0, Math.PI * 2); mg.fill();
    }
    // 아군 (청록 점)
    for (const u of (me.units || [])) {
      const ux = u.x * 32 * sx, uy = u.y * 32 * sy;
      mg.fillStyle = '#63f0d0';
      mg.fillRect(ux - 1.6 * k, uy - 1.6 * k, 3.2 * k, 3.2 * k);
    }
    // 코어(생명 건물) — 남은 HP 비율에 따라 색상
    const cx = (MAP.EXIT[0] + 0.5) * 32 * sx, cy = (MAP.EXIT[1] + 0.5) * 32 * sy;
    const lr = Math.max(0, Math.min(1, (me.l || 0) / (me.lm || 1000)));
    mg.strokeStyle = lr > 0.5 ? '#5ae0ff' : lr > 0.25 ? '#ffd76a' : '#ff6a5a';
    mg.lineWidth = 1.6 * k;
    mg.beginPath(); mg.arc(cx, cy, 5.5 * k, 0, Math.PI * 2); mg.stroke();
    mg.fillStyle = mg.strokeStyle;
    mg.beginPath(); mg.arc(cx, cy, 2.2 * k, 0, Math.PI * 2); mg.fill();
  }

  function putHover(wx, wy) {
    const gx = Math.floor(wx / 32), gy = Math.floor(wy / 32);
    hover.x = gx; hover.y = gy;
    return { gx, gy };
  }
  function clearHover() { hover.x = -1; hover.y = -1; }

  return {
    init, resize, draw, pan, zoomAt, focusCenter, screenToWorld, worldToScreen, adaptQuality,
    addFx, burst, putHover, clearHover, drawMinimap,
    get padTop() { return padT; },
    get hover() { return hover; },
    get camX() { return camX; }, set camX(v) { camX = v; clampCam(); },
    get camY() { return camY; }, set camY(v) { camY = v; clampCam(); },
    addShake(v) { shake = Math.max(shake, v); },
    flashLeak(v) { leakFlash = Math.max(leakFlash, v); },
    zoom: () => zoomF,
  };
})();
