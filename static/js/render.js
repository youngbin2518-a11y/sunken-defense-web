/* =========================================================================
   render.js — XY 성큰디펜스 렌더러 (우주 플랫폼 / 미로 경로 / 타워 / 아군 / 몬스터)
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
  let camX = MAP.ZW / 2, camY = MAP.ZH / 2, zoomF = 1;
  let fx = [], texts = [], parts = [];
  let hover = { x: -1, y: -1, ok: false };
  let shake = 0, leakFlash = 0;
  let mini = null, mctx = null;
  let backdrop = null;
  let userZoomed = false;

  function init() {
    cv = document.getElementById('game');
    ctx = cv.getContext('2d');
    mini = document.getElementById('minimap');
    mctx = mini.getContext('2d');
    buildBackdrop();
    ART.init();
    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('orientationchange', () => setTimeout(resize, 220));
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

  function autoZoom() {
    // PC·모바일 세로 모두 소용돌이 맵 전체가 한눈에 들어오도록 맞춘다 (핀치/휠로 확대)
    return fitZoom() * 0.985;
  }

  function resize() {
    // offsetWidth/offsetHeight = 레이아웃 크기 (body 회전(가로 강제) 변환에 영향받지 않는다)
    dpr = Math.min(2, window.devicePixelRatio || 1);
    cw = Math.max(280, cv.offsetWidth || window.innerWidth);
    ch = Math.max(200, cv.offsetHeight || window.innerHeight);
    cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    const mw = mini.offsetWidth || 160, mh = mini.offsetHeight || 120;
    mini.width = Math.round(Math.max(120, mw) * dpr);
    mini.height = Math.round(Math.max(90, mh) * dpr);
    mctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!userZoomed) { zoomF = autoZoom(); clampCam(); }
  }

  function clampCam() {
    const vw = cw / zoomF, vh = ch / zoomF;
    if (vw >= MAP.ZW) camX = MAP.ZW / 2;
    else camX = Math.max(vw / 2, Math.min(MAP.ZW - vw / 2, camX));
    if (vh >= MAP.ZH) camY = MAP.ZH / 2;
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
  function addFx(e) {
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
      texts.push({ k: 'dmg', x: e.x * 32, y: e.y * 32 - 16, txt: String(e.d), t: 0, dur: 0.5, col: e.sh ? '#9fe4ff' : '#ffe9a8' });
      fx.push({ k: 'spark', x: e.x * 32, y: e.y * 32, t: 0, dur: 0.16, col: e.sh ? '#b8ecff' : '#ffd27a' });
      if (Math.random() < 0.55) burst(e.x * 32, e.y * 32 - 6, '#ff8a2c', 3);
    } else if (e.k === 'boom') {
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
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, sp = 40 + Math.random() * 130;
      parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 30, t: 0, life: 0.35 + Math.random() * 0.35,
        col: i % 4 === 0 ? '#ffdf8a' : col, r: 1 + Math.random() * 2.2 });
    }
    if (parts.length > 600) parts.splice(0, parts.length - 600);
  }

  // ---------------------------------------------------------------- draw
  function draw(state, now, dt) {
    const t = now;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    const pattern = ctx.createPattern(backdrop, 'repeat');
    if (pattern) {
      ctx.save();
      const px = (-camX * 0.2) % 256, py = (-camY * 0.2) % 256;
      ctx.translate(px, py);
      ctx.fillStyle = pattern; ctx.fillRect(-256, -256, cw + 512, ch + 512);
      ctx.restore();
    } else { ctx.fillStyle = '#04060c'; ctx.fillRect(0, 0, cw, ch); }
    clampCam();

    const z = zoomF;
    const sx = shake > 0 ? (Math.random() - 0.5) * shake * 10 : 0;
    const sy = shake > 0 ? (Math.random() - 0.5) * shake * 10 : 0;
    if (shake > 0) shake = Math.max(0, shake - dt * 1.6);

    ctx.save();
    ctx.translate(cw / 2 + sx, ch / 2 + sy);
    ctx.scale(z, z);
    ctx.translate(-camX, -camY);

    const terrain = ART.terrain();
    if (terrain) ctx.drawImage(terrain, 0, 0, MAP.ZW, MAP.ZH);
    if (state.path) ART.drawPath(ctx, state.path, t);

    const me = state.me;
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

    // 아군 유닛 (밝은 플랫폼 위)
    const allies = me ? (me.units || []) : [];
    allies.sort((a, b) => a.y - b.y);
    const nowMs = performance.now();
    for (const u of allies) {
      const rc = u.shotT ? Math.max(0, 1 - (nowMs - u.shotT) / 170) : 0;
      // 발밑의 옅은 청록 링 — 적(붉은 통로)과 아군(플랫폼)을 한눈에 구분
      ctx.save();
      ctx.strokeStyle = 'rgba(110,240,225,0.55)'; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.ellipse(u.x * 32, u.y * 32 + 3.5, 10.5, 4.6, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
      ART.drawAlly(ctx, u.key, u.x * 32, u.y * 32, t, u.aim, rc);
      if (state.sel && state.sel.kind === 'unit' && state.sel.id === u.id) drawSelection(u, t, 'unit');
    }
    // 몬스터 — 통로 폭 전체에 퍼진 실제 위치로 그린다
    const ms = (me && me.monsters ? me.monsters.slice() : []);
    ms.sort((a, b) => (a.dispY || 0) - (b.dispY || 0));
    for (const m of ms) {
      const mwx = (m.dispX != null ? m.dispX : SPAWN_PT[0]) * 32;
      const mwy = (m.dispY != null ? m.dispY : SPAWN_PT[1]) * 32;
      const dirX = (m.faceX || 0) < -0.01 ? -1 : 1;
      const phase = (m.ph || 0) + (m.id || 0) * 0.37;
      ART.drawMonster(ctx, m.ti, mwx, mwy, t, phase, m.hp, 1, dirX, !!m.att);
    }

    // 정비 시간: 입구에 다음 스테이지 대표 적 미리보기(반투명 예고)
    if (state.next && state.phase !== 'lobby' && !state.waveActive && !state.over) drawNextPreview(state, t);

    if (state.buildMode != null) drawBuildGrid(state);
    if (state.buildMode != null && hover.x >= 0) drawGhost(state, t);

    drawFx(t, dt);
    ctx.restore();

    if (leakFlash > 0) {
      leakFlash = Math.max(0, leakFlash - dt * 1.6);
      const g = ctx.createRadialGradient(cw / 2, ch / 2, Math.min(cw, ch) * 0.25, cw / 2, ch / 2, Math.max(cw, ch) * 0.62);
      g.addColorStop(0, 'rgba(255,40,30,0)'); g.addColorStop(1, `rgba(220,20,20,${leakFlash * 0.5})`);
      ctx.fillStyle = g; ctx.fillRect(0, 0, cw, ch);
    }
    drawMini(state, t);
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
    ART.drawMonster(ctx, nx.ti, bx, by + 2, t, (t * 6) % 8, 1, 1.12, 1, false);
    ctx.restore();
  }

  function drawBuildGrid(state) {
    ctx.save();
    const mask = state.buildable;
    const pulse = 0.78 + Math.sin(performance.now() / 260) * 0.22;
    if (mask) {
      for (let y = 0; y < MAP.GY; y++) {
        for (let x = 0; x < MAP.GX; x++) {
          if (!mask[y] || !mask[y][x]) continue;
          if (state.myUnitsAt && state.myUnitsAt.has(x + ',' + y)) continue;
          const px = x * 32, py = y * 32;
          // 배치 전용 플랫폼 타일: 밝은 청록 강조 + 모서리 브래킷 (적 트랙과 확실히 구분)
          ctx.fillStyle = `rgba(90,235,220,${0.14 * pulse + 0.06})`;
          ctx.fillRect(px + 1.5, py + 1.5, 29, 29);
          ctx.strokeStyle = `rgba(130,250,235,${0.55 * pulse + 0.2})`;
          ctx.lineWidth = 1.1;
          ctx.strokeRect(px + 2, py + 2, 28, 28);
          ctx.strokeStyle = 'rgba(200,255,250,0.85)'; ctx.lineWidth = 1.8; ctx.lineCap = 'butt';
          const c = 5;
          for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
            const cx = px + (dx > 0 ? 3.5 : 28.5), cy = py + (dy > 0 ? 3.5 : 28.5);
            ctx.beginPath(); ctx.moveTo(cx + dx * c, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy + dy * c); ctx.stroke();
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
      ctx.font = 'bold 12px monospace';
      ctx.textAlign = 'center';
      ctx.fillStyle = '#000'; ctx.fillText(d.txt, d.x + 1, d.y - k * 22 + 1);
      ctx.fillStyle = d.col; ctx.fillText(d.txt, d.x, d.y - k * 22);
      ctx.globalAlpha = 1;
    }
  }

  // ---------------------------------------------------------------- minimap
  function miniRect() {
    const W = mini.width / dpr, H = mini.height / dpr;
    // 맵 비율(28:24)을 유지해 미니맵 안에 가운데 맞춤 (세로 모바일에서도 소용돌이 형태 유지)
    const s = Math.min(W / MAP.ZW, H / MAP.ZH);
    const dw = MAP.ZW * s, dh = MAP.ZH * s;
    return { W, H, dw, dh, ox: (W - dw) / 2, oy: (H - dh) / 2 };
  }

  function drawMini(state, t) {
    if (!mctx) return;
    const { W, H, dw, dh, ox, oy } = miniRect();
    mctx.clearRect(0, 0, W, H);
    mctx.fillStyle = '#04070c'; mctx.fillRect(0, 0, W, H);
    const tm = ART.terrainMini();
    if (tm) mctx.drawImage(tm, ox, oy, dw, dh);
    else { mctx.fillStyle = '#20262e'; mctx.fillRect(ox, oy, dw, dh); }
    const MX = (wx) => ox + (wx / MAP.GX) * dw, MY = (wy) => oy + (wy / MAP.GY) * dh;
    if (state.path) {
      mctx.strokeStyle = 'rgba(255,90,130,0.85)'; mctx.lineWidth = 1.5;
      mctx.beginPath();
      mctx.moveTo(MX(state.path[0][0]), MY(state.path[0][1]));
      for (const p of state.path) mctx.lineTo(MX(p[0]), MY(p[1]));
      mctx.stroke();
    }
    const me = state.me;
    if (me) {
      mctx.fillStyle = '#8fe6ff';
      for (const u of me.units || []) mctx.fillRect(MX(u.x) - 1, MY(u.y) - 1, 2, 2);
      for (const m of me.monsters || []) {
        const mwx = m.dispX != null ? m.dispX : SPAWN_PT[0];
        const mwy = m.dispY != null ? m.dispY : SPAWN_PT[1];
        mctx.fillStyle = m.att ? '#ffd166' : '#ff5b52';
        mctx.fillRect(MX(mwx) - 0.9, MY(mwy) - 0.9, 2, 2);
      }
    }
    mctx.fillStyle = '#5ae0ff';
    mctx.fillRect(MX(EXIT_PT[0]) - 1.5, MY(EXIT_PT[1]) - 1.5, 3, 3);
    mctx.fillStyle = '#ff6a4a';
    mctx.fillRect(MX(SPAWN_PT[0]) - 1.5, MY(SPAWN_PT[1]) - 1.5, 3, 3);
    const vw = cw / zoomF, vh = ch / zoomF;
    mctx.strokeStyle = 'rgba(255,255,255,0.55)'; mctx.lineWidth = 1;
    mctx.strokeRect(MX((camX - vw / 2) / 32), MY((camY - vh / 2) / 32), (vw / MAP.ZW) * dw, (vh / MAP.ZH) * dh);
    mctx.strokeStyle = 'rgba(110,150,180,0.5)';
    mctx.strokeRect(ox + 0.5, oy + 0.5, dw - 1, dh - 1);
  }

  function miniToWorld(px, py) {
    const { dw, dh, ox, oy } = miniRect();
    const x = Math.max(0, Math.min(1, (px - ox) / dw)) * MAP.ZW;
    const y = Math.max(0, Math.min(1, (py - oy) / dh)) * MAP.ZH;
    return { x, y };
  }

  function putHover(wx, wy) {
    const gx = Math.floor(wx / 32), gy = Math.floor(wy / 32);
    hover.x = gx; hover.y = gy;
    return { gx, gy };
  }
  function clearHover() { hover.x = -1; hover.y = -1; }

  return {
    init, resize, draw, pan, zoomAt, focusCenter, screenToWorld, worldToScreen, miniToWorld,
    addFx, burst, putHover, clearHover,
    get hover() { return hover; },
    get camX() { return camX; }, set camX(v) { camX = v; clampCam(); },
    get camY() { return camY; }, set camY(v) { camY = v; clampCam(); },
    addShake(v) { shake = Math.max(shake, v); },
    flashLeak(v) { leakFlash = Math.max(leakFlash, v); },
    zoom: () => zoomF,
  };
})();
