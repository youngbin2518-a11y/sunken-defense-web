/* =========================================================================
   art.js — 스타크래프트1 감성 절차적 아트 (지형 / 타워 / 유닛 / 아이콘 / 사망)
   - 모든 스프라이트는 오프스크린 캔버스(3배 슈퍼샘플)에 한 번만 그려 캐시한다.
   - 실루엣이 뚜렷하도록 다층 도형으로 그리고, 애니메이션 부위만 실시간으로 얹는다.
   ========================================================================= */
'use strict';

/* 소용돌이(달팽이 껍질) 절벽 미로 — sim.py LAYOUT 과 같은 배치 (28×24).
   '#'=절벽 벽, '.'=통로/플랫폼 바닥, 'S'=입구, 'E'=중앙 코어(넥서스) */
const MAP_LAYOUT = [
  '############################',
  '#..........................#',
  'S..........................#',
  '#######################....#',
  '#######################....#',
  '#......................##..#',
  '#......................##..#',
  '#..################....##..#',
  '#..################....##..#',
  '#..##..............##..##..#',
  '#..##..............##..##..#',
  '#..##..##..........##..##..#',
  '#..##..##.....E....##..##..#',
  '#..##..##..........##..##..#',
  '#..##..##..........##..##..#',
  '#..##....##########....##..#',
  '#..##....##########....##..#',
  '#..##..................##..#',
  '#..##..................##..#',
  '#....##################....#',
  '#....##################....#',
  '#..........................#',
  '#..........................#',
  '############################',
];

const MAP = (() => {
  const TILE = 32, GX = 28, GY = 24, ZW = GX * TILE, ZH = GY * TILE;
  const SPAWN = [0, 2], EXIT = [14, 12];
  return { TILE, GX, GY, ZW, ZH, SPAWN, EXIT, LAYOUT: MAP_LAYOUT };
})();

/* 유닛 순서는 서버 sim.py 의 MONSTERS 키 순서와 반드시 같아야 한다(ti 인덱스).
   w/h = 그리기 좌표계, pw/ph = 스프라이트 픽셀 크기(스타1 원작 비율 참고),
   base/tint = 같은 몸체를 색만 바꿔 쓰는 변형(마린·파이어뱃 등) */
const MTYPES = ['zergling', 'marine', 'zealot', 'firebat', 'reaver', 'hydralisk', 'dragoon', 'vulture',
  'scourge', 'mutalisk', 'ghost', 'darktemplar', 'goliath', 'siegetank', 'hightemplar', 'ultralisk',
  'torrasque', 'archon', 'guardian', 'battlecruiser', 'hero_archon'];

const MSPR = {
  zergling:      { w: 26, h: 21, pw: 15, ph: 12, bar: 18, fly: 0, name: '저글링',       race: 'zerg' },
  marine:        { w: 24, h: 32, pw: 14, ph: 19, bar: 18, fly: 0, name: '마린',         race: 'terran',
                   base: 'ghost', tint: 'hue-rotate(-35deg) saturate(1.5) brightness(1.25)' },
  zealot:        { w: 25, h: 32, pw: 22, ph: 26, bar: 22, fly: 0, name: '질럿',         race: 'protoss' },
  firebat:       { w: 24, h: 32, pw: 16, ph: 19, bar: 20, fly: 0, name: '파이어뱃',     race: 'terran',
                   base: 'ghost', tint: 'hue-rotate(-95deg) saturate(2.2) brightness(1.15)' },
  reaver:        { w: 42, h: 32, pw: 31, ph: 24, bar: 28, fly: 0, name: '리버',         race: 'protoss' },
  hydralisk:     { w: 32, h: 36, pw: 20, ph: 22, bar: 22, fly: 0, name: '히드라리스크', race: 'zerg' },
  dragoon:       { w: 36, h: 28, pw: 31, ph: 23, bar: 28, fly: 0, name: '드라군',       race: 'protoss' },
  vulture:       { w: 36, h: 28, pw: 26, ph: 20, bar: 22, fly: 0, name: '벌쳐',         race: 'terran',
                   base: 'dragoon', tint: 'hue-rotate(165deg) saturate(1.4) brightness(1.2)' },
  scourge:       { w: 24, h: 22, pw: 15, ph: 13, bar: 16, fly: 1, name: '스커지',       race: 'zerg' },
  mutalisk:      { w: 42, h: 30, pw: 43, ph: 30, bar: 30, fly: 1, name: '뮤탈리스크',   race: 'zerg' },
  ghost:         { w: 24, h: 32, pw: 14, ph: 19, bar: 18, fly: 0, name: '고스트',       race: 'terran' },
  darktemplar:   { w: 24, h: 34, pw: 15, ph: 21, bar: 18, fly: 0, name: '다크 템플러',  race: 'protoss' },
  goliath:       { w: 34, h: 38, pw: 31, ph: 32, bar: 30, fly: 0, name: '골리앗',       race: 'terran' },
  siegetank:     { w: 34, h: 38, pw: 31, ph: 28, bar: 30, fly: 0, name: '시즈 탱크',    race: 'terran',
                   base: 'goliath', tint: 'hue-rotate(20deg) saturate(0.7) brightness(0.9)' },
  hightemplar:   { w: 24, h: 34, pw: 15, ph: 21, bar: 20, fly: 0, name: '하이 템플러',  race: 'protoss',
                   base: 'darktemplar', tint: 'hue-rotate(150deg) saturate(1.5) brightness(1.7)' },
  ultralisk:     { w: 58, h: 42, pw: 37, ph: 28, bar: 36, fly: 0, name: '울트라리스크', race: 'zerg' },
  torrasque:     { w: 58, h: 42, pw: 37, ph: 28, bar: 40, fly: 0, name: '토라스크',     race: 'zerg',
                   base: 'ultralisk', tint: 'hue-rotate(-25deg) saturate(1.4) brightness(0.75)', sc: 1.25 },
  archon:        { w: 34, h: 36, pw: 31, ph: 31, bar: 30, fly: 0, name: '아콘',         race: 'protoss' },
  guardian:      { w: 48, h: 40, pw: 43, ph: 34, bar: 34, fly: 1, name: '가디언',       race: 'zerg' },
  battlecruiser: { w: 80, h: 36, pw: 74, ph: 33, bar: 48, fly: 1, name: '배틀크루저',   race: 'terran' },
  hero_archon:   { w: 34, h: 36, pw: 31, ph: 31, bar: 54, fly: 0, name: '영웅 아콘',    race: 'protoss',
                   base: 'archon', tint: 'hue-rotate(-15deg) saturate(1.6) brightness(1.15)', sc: 1.7 },
};

const MCOLOR = {
  zergling: '#ffb347', marine: '#7fd0ff', zealot: '#6fb4ff', firebat: '#ff9a4d', reaver: '#ffd27a',
  hydralisk: '#9ad14a', dragoon: '#ffa94d', vulture: '#8fe6ff', scourge: '#b47be0', mutalisk: '#c07be0',
  ghost: '#8ef0b8', darktemplar: '#7affd0', goliath: '#a8c0d0', siegetank: '#c0a878', hightemplar: '#ffe08a',
  ultralisk: '#e0a860', torrasque: '#d0703a', archon: '#7fe6ff', guardian: '#b887e8',
  battlecruiser: '#b8c8d8', hero_archon: '#ffe9b0',
};

const ART = (() => {
  const SS = 3;                    // 스프라이트 슈퍼샘플 배율(안티앨리어싱 후 픽셀로 다듬음)
  const PIX = 1.45;                // 스프라이트 1픽셀이 화면에서 커지는 비율
  const PIXR = 0.68;               // 그리기 좌표 → 스프라이트 픽셀 밀도(기본값)
  const OUTLINE = [14, 10, 8];     // 스타1 느낌의 진한 외곽선
  const cache = new Map();
  const TAU = Math.PI * 2;

  // ---------------------------------------------------------------- helpers
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function mk(w, h) {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h));
    const g = c.getContext('2d');
    return { c, g };
  }
  function sprite(key, w, h, draw, pixW, pixH) {
    let s = cache.get(key);
    if (s) return s;
    const { c, g } = mk(w * SS, h * SS);
    g.scale(SS, SS);
    g.lineJoin = 'round'; g.lineCap = 'round';
    draw(g, w, h);
    const pw = Math.max(4, Math.round(pixW || w * PIXR));
    const ph = Math.max(4, Math.round(pixH || h * PIXR));
    s = pixify(c, pw, ph, OUTLINE);
    cache.set(key, s);
    return s;
  }

  /** 벡터 도형을 스타1 감성 픽셀 스프라이트로 변환 (알파 정리 + 외곽선) */
  function pixify(src, pw, ph, outline) {
    const dst = document.createElement('canvas');
    dst.width = pw; dst.height = ph;
    const g = dst.getContext('2d');
    g.imageSmoothingEnabled = true;
    g.drawImage(src, 1, 1, pw - 2, ph - 2);
    const img = g.getImageData(0, 0, pw, ph);
    const d = img.data;
    const a = new Uint8Array(pw * ph);
    for (let i = 0; i < pw * ph; i++) {
      const o = i * 4;
      if (d[o + 3] > 64) {
        a[i] = 1;
        d[o] = d[o] & 0xF8; d[o + 1] = d[o + 1] & 0xF8; d[o + 2] = d[o + 2] & 0xF8;
        d[o + 3] = 255;
      } else {
        d[o + 3] = 0;
      }
    }
    if (outline) {
      for (let y = 0; y < ph; y++) {
        for (let x = 0; x < pw; x++) {
          const i = y * pw + x;
          if (a[i]) continue;
          const n = (x > 0 && a[i - 1]) || (x < pw - 1 && a[i + 1]) ||
            (y > 0 && a[i - pw]) || (y < ph - 1 && a[i + pw]);
          if (n) {
            const o = i * 4;
            d[o] = outline[0]; d[o + 1] = outline[1]; d[o + 2] = outline[2]; d[o + 3] = 255;
          }
        }
      }
    }
    g.putImageData(img, 0, 0);
    return dst;
  }
  function poly(g, pts, fill) {
    if (!pts.length) return;
    g.beginPath();
    g.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]);
    g.closePath();
    if (fill) { g.fillStyle = fill; g.fill(); }
  }
  function ell(g, x, y, rx, ry, rot, fill, stroke, lw) {
    g.beginPath(); g.ellipse(x, y, Math.max(0.2, rx), Math.max(0.2, ry), rot || 0, 0, TAU);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = lw || 1; g.stroke(); }
  }
  function line(g, x0, y0, x1, y1, col, w, cap) {
    g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1);
    g.strokeStyle = col; g.lineWidth = w || 1; g.lineCap = cap || 'round'; g.stroke();
  }
  function curve(g, pts, col, w) {
    g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
    for (let i = 0; i < pts.length - 1; i++) {
      const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
      g.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
    }
    const L = pts[pts.length - 1];
    g.lineTo(L[0], L[1]);
    g.strokeStyle = col; g.lineWidth = w || 1; g.lineCap = 'round'; g.stroke();
  }
  function vgrad(g, y0, y1, stops, x) {
    const gr = g.createLinearGradient(x || 0, y0, x || 0, y1);
    stops.forEach(s => gr.addColorStop(s[0], s[1]));
    return gr;
  }
  function rgrad(g, x, y, r0, r1, stops) {
    const gr = g.createRadialGradient(x, y, Math.max(0.01, r0), x, y, Math.max(0.02, r1));
    stops.forEach(s => gr.addColorStop(s[0], s[1]));
    return gr;
  }
  function glow(g, x, y, r, col) {
    g.save();
    g.globalCompositeOperation = 'lighter';
    g.fillStyle = rgrad(g, x, y, 0, r, [[0, col], [0.45, col.replace(/[\d.]+\)$/, '0.28)')], [1, 'rgba(0,0,0,0)']]);
    g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
    g.restore();
  }
  function taperLine(g, x0, y0, cx, cy, x1, y1, w0, w1, col) {
    const N = 7;
    let px = x0, py = y0;
    g.strokeStyle = col; g.lineCap = 'round';
    for (let i = 1; i <= N; i++) {
      const t = i / N, mt = 1 - t;
      const x = mt * mt * x0 + 2 * mt * t * cx + t * t * x1;
      const y = mt * mt * y0 + 2 * mt * t * cy + t * t * y1;
      g.lineWidth = w0 + (w1 - w0) * t;
      g.beginPath(); g.moveTo(px, py); g.lineTo(x, y); g.stroke();
      px = x; py = y;
    }
  }
  function blit(ctx, cv, x, y, w, h, flip) {
    ctx.save();
    if (flip) { ctx.translate(x, y); ctx.scale(-1, 1); ctx.drawImage(cv, -w / 2, -h, w, h); }
    else ctx.drawImage(cv, x - w / 2, y - h, w, h);
    ctx.restore();
  }

  // =====================================================================
  // 지형 — 소용돌이 절벽 미로 (통로 바닥 / 건설 플랫폼 / 3D 절벽 벽)
  // =====================================================================
  let terrain = null, terrainMini = null, layoutKey = '';
  const SPAWN_TILE = [0, 2];
  const EXIT_TILE = [14, 12];
  const TILE = 32;
  const GX = 28, GY = 24;

  function layoutChar(lay, x, y) {
    if (y < 0 || y >= MAP.GY || x < 0 || x >= MAP.GX) return '#';
    return (lay[y] || '')[x] || '#';
  }
  function isFloorAt(lay, x, y) { return layoutChar(lay, x, y) !== '#'; }

  function buildTerrain(layArg) {
    const lay = layArg || MAP.LAYOUT;
    const T = MAP.TILE;
    const { c, g } = mk(MAP.ZW, MAP.ZH);
    const R = rng(20261218);
    g.lineJoin = 'round'; g.lineCap = 'round';

    // ---- 우주 배경 ----
    const bg = g.createLinearGradient(0, 0, MAP.ZW * 0.7, MAP.ZH);
    bg.addColorStop(0, '#05070f'); bg.addColorStop(0.5, '#080c18'); bg.addColorStop(1, '#05070d');
    g.fillStyle = bg; g.fillRect(0, 0, MAP.ZW, MAP.ZH);
    for (let i = 0; i < 26; i++) {
      const x = R() * MAP.ZW, y = R() * MAP.ZH, r = 40 + R() * 120;
      const hue = R() > 0.5 ? '80,60,150' : '30,80,140';
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(${hue},${0.05 + R() * 0.07})`);
      gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
    }
    for (let i = 0; i < 700; i++) {
      const x = R() * MAP.ZW, y = R() * MAP.ZH, v = R();
      g.fillStyle = v > 0.94 ? 'rgba(210,235,255,0.95)' : v > 0.7 ? 'rgba(150,180,220,0.6)' : 'rgba(110,140,180,0.35)';
      const s = v > 0.94 ? 2 : 1;
      g.fillRect(x | 0, y | 0, s, s);
    }

    // ---- 바닥 종류: 0 절벽 / 1 통로 / 2 건설 플랫폼(광장·코어) ----
    const kind = [];
    for (let y = 0; y < MAP.GY; y++) {
      const row = [];
      for (let x = 0; x < MAP.GX; x++) {
        if (!isFloorAt(lay, x, y)) { row.push(0); continue; }
        let n = 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          if (isFloorAt(lay, x + dx, y + dy)) n++;
        }
        row.push(n >= 6 ? 2 : 1);
      }
      kind.push(row);
    }

    // ---- 1) 바닥(통로 + 플랫폼) ----
    for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
      const k = kind[y][x];
      if (!k) continue;
      const px = x * T, py = y * T;
      if (k === 1) {
        // 통로 — 어둡고 거친 암반 바닥 (스타1 스페이스 플랫폼 감성)
        const sh = 0.82 + R() * 0.28;
        g.fillStyle = `rgb(${(38 * sh) | 0},${(43 * sh) | 0},${(52 * sh) | 0})`;
        g.fillRect(px, py, T, T);
        // 자갈 / 먼지 얼룩
        for (let i = 0; i < 5; i++) {
          const rx = px + 2 + R() * (T - 6), ry = py + 2 + R() * (T - 6), rr = 1 + R() * 2.4;
          g.fillStyle = R() > 0.5 ? 'rgba(120,132,148,0.12)' : 'rgba(6,8,12,0.28)';
          g.beginPath(); g.ellipse(rx, ry, rr * 1.5, rr, R() * 3, 0, TAU); g.fill();
        }
        // 금 간 자국
        if (R() > 0.72) {
          g.strokeStyle = 'rgba(6,8,12,0.45)'; g.lineWidth = 1;
          g.beginPath();
          let cx = px + R() * T, cy = py + R() * T;
          g.moveTo(cx, cy);
          for (let i = 0; i < 3; i++) { cx += (R() - 0.5) * 14; cy += (R() - 0.5) * 14; g.lineTo(cx, cy); }
          g.stroke();
        }
        // 타일 이음매
        g.strokeStyle = 'rgba(8,10,14,0.55)'; g.lineWidth = 1;
        g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
        g.strokeStyle = 'rgba(150,170,195,0.05)';
        g.beginPath(); g.moveTo(px + 1.5, py + 1.5); g.lineTo(px + T - 1.5, py + 1.5); g.stroke();
      } else {
        // 건설 플랫폼(광장·코어) — 강철/석판 바닥
        const gg = g.createLinearGradient(px, py, px + T, py + T);
        gg.addColorStop(0, '#3c4a5b'); gg.addColorStop(1, '#2a3543');
        g.fillStyle = gg; g.fillRect(px, py, T, T);
        // 판금 안쪽 면
        g.fillStyle = 'rgba(90,110,135,0.14)';
        g.fillRect(px + 3, py + 3, T - 6, T - 6);
        g.strokeStyle = 'rgba(140,170,200,0.22)'; g.lineWidth = 1;
        g.strokeRect(px + 2.5, py + 2.5, T - 5, T - 5);
        // 모서리 리벳
        g.fillStyle = 'rgba(170,195,220,0.4)';
        for (const [bx, by] of [[5, 5], [T - 6, 5], [5, T - 6], [T - 6, T - 6]]) {
          g.fillRect(px + bx, py + by, 2, 2);
        }
        // 미세 스크래치
        if (R() > 0.55) {
          g.strokeStyle = 'rgba(190,210,230,0.07)'; g.lineWidth = 1;
          const sy = py + 4 + R() * (T - 8);
          g.beginPath(); g.moveTo(px + 5, sy); g.lineTo(px + T - 5, sy + (R() - 0.5) * 4); g.stroke();
        }
      }
    }

    // ---- 2) 3D 절벽 벽 ----
    const wallBase = (x, y) => {
      const h = (x * 73 + y * 157) % 97;
      return 0.75 + (h / 97) * 0.5;
    };
    for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
      if (kind[y][x] !== 0) continue;
      const px = x * T, py = y * T;
      const below = isFloorAt(lay, x, y + 1);
      const above = isFloorAt(lay, x, y - 1);
      const left = isFloorAt(lay, x - 1, y);
      const right = isFloorAt(lay, x + 1, y);
      const sh = wallBase(x, y);
      // 암반 몸체
      g.fillStyle = `rgb(${(18 * sh) | 0},${(23 * sh) | 0},${(30 * sh) | 0})`;
      g.fillRect(px, py, T, T);

      // 바위 면(다면체 느낌) — 셀마다 2~3개의 돌 조각
      for (let i = 0; i < 3; i++) {
        const bx = px + 3 + R() * 22, by = py + 3 + R() * 22;
        const w = 8 + R() * 14, h = 5 + R() * 10;
        const tone = 26 + R() * 26;
        g.fillStyle = `rgba(${(tone + 8) | 0},${(tone + 14) | 0},${(tone + 24) | 0},0.55)`;
        g.beginPath();
        g.moveTo(bx, by + h * 0.4); g.lineTo(bx + w * 0.35, by);
        g.lineTo(bx + w, by + h * 0.25); g.lineTo(bx + w * 0.7, by + h);
        g.lineTo(bx + w * 0.15, by + h * 0.85);
        g.closePath(); g.fill();
      }
      // 암석 균열
      g.strokeStyle = 'rgba(3,5,8,0.65)'; g.lineWidth = 1;
      g.beginPath();
      let cx = px + R() * T, cy = py + R() * T;
      g.moveTo(cx, cy);
      for (let i = 0; i < 3; i++) { cx += (R() - 0.5) * 18; cy += (R() - 0.5) * 18; g.lineTo(cx, cy); }
      g.stroke();

      // 위쪽 면 하이라이트 (빛은 왼쪽 위에서)
      if (!isFloorAt(lay, x, y - 1) || above) {
        g.fillStyle = 'rgba(130,160,190,0.20)';
        g.fillRect(px, py, T, 2);
        g.fillStyle = 'rgba(160,190,220,0.10)';
        g.fillRect(px, py + 2, T, 3);
      }
      if (left) {
        g.fillStyle = 'rgba(120,150,180,0.16)';
        g.fillRect(px, py, 2, T);
      }
      if (right) {
        g.fillStyle = 'rgba(0,0,0,0.45)';
        g.fillRect(px + T - 3, py, 3, T);
      }
      // 아래쪽이 바닥이면 → 절벽 단면(3D 벽면)과 그림자
      if (below) {
        const faceH = 13;
        const fg = g.createLinearGradient(0, py + T - faceH, 0, py + T);
        fg.addColorStop(0, '#71849c'); fg.addColorStop(0.25, '#4a5b70'); fg.addColorStop(1, '#1e2833');
        g.fillStyle = fg;
        g.fillRect(px, py + T - faceH, T, faceH);
        // 단면 균열
        g.strokeStyle = 'rgba(8,12,16,0.6)'; g.lineWidth = 1;
        for (let i = 0; i < 3; i++) {
          const sx = px + 4 + R() * (T - 8);
          g.beginPath(); g.moveTo(sx, py + T - faceH + 2); g.lineTo(sx + (R() - 0.5) * 5, py + T - 1); g.stroke();
        }
        // 윗 모서리 밝은 선
        g.fillStyle = 'rgba(205,228,250,0.6)';
        g.fillRect(px, py + T - faceH, T, 2);
        // 바닥에 드리우는 그림자
        const sg = g.createLinearGradient(0, py + T, 0, py + T + 12);
        sg.addColorStop(0, 'rgba(0,0,0,0.62)'); sg.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = sg;
        g.fillRect(px, py + T, T, 12);
      }
    }

    // ---- 3) 바깥 테두리 프레임 (위험 스트라이프 + 금속선) ----
    g.strokeStyle = 'rgba(120,150,180,0.28)'; g.lineWidth = 2;
    g.strokeRect(3, 3, MAP.ZW - 6, MAP.ZH - 6);
    g.strokeStyle = 'rgba(232,200,119,0.20)'; g.lineWidth = 1;
    g.strokeRect(6.5, 6.5, MAP.ZW - 13, MAP.ZH - 13);

    // ---- 4) 입구(데드라인) / 출구(코어) 바닥 표시 ----
    const sx = (SPAWN_TILE[0] + 0.5) * T, sy = (SPAWN_TILE[1] + 0.5) * T;
    const rg = g.createRadialGradient(sx + 16, sy, 2, sx + 16, sy, 70);
    rg.addColorStop(0, 'rgba(200,50,35,0.34)'); rg.addColorStop(1, 'rgba(120,20,10,0)');
    g.fillStyle = rg; g.beginPath(); g.arc(sx + 16, sy, 70, 0, TAU); g.fill();
    for (let i = 0; i < 5; i++) {
      g.fillStyle = i % 2 ? 'rgba(230,70,45,0.55)' : 'rgba(18,10,8,0.7)';
      g.fillRect(1, sy - 30 + i * 12, 7, 12);
    }
    const ex = (EXIT_TILE[0] + 0.5) * T, ey = (EXIT_TILE[1] + 0.5) * T;
    const eg = g.createRadialGradient(ex, ey, 4, ex, ey, 92);
    eg.addColorStop(0, 'rgba(60,170,255,0.34)'); eg.addColorStop(0.55, 'rgba(40,110,220,0.14)'); eg.addColorStop(1, 'rgba(20,60,140,0)');
    g.fillStyle = eg; g.beginPath(); g.arc(ex, ey, 92, 0, TAU); g.fill();
    for (let i = 1; i <= 3; i++) {
      g.strokeStyle = `rgba(110,210,255,${0.42 - i * 0.1})`; g.lineWidth = 2;
      g.beginPath(); g.arc(ex, ey, 12 * i, 0, TAU); g.stroke();
    }
    // 코어 중앙 표식
    g.strokeStyle = 'rgba(150,230,255,0.5)'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(ex - 18, ey); g.lineTo(ex - 8, ey); g.moveTo(ex + 8, ey); g.lineTo(ex + 18, ey);
    g.moveTo(ex, ey - 18); g.lineTo(ex, ey - 8); g.moveTo(ex, ey + 8); g.lineTo(ex, ey + 18); g.stroke();

    terrain = c;

    // ---- 미니맵용 ----
    const mm = mk(MAP.ZW / 6, MAP.ZH / 6);
    const gg2 = mm.g;
    gg2.fillStyle = '#070b12'; gg2.fillRect(0, 0, mm.c.width, mm.c.height);
    const mw = mm.c.width / MAP.GX, mh = mm.c.height / MAP.GY;
    for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
      const k = kind[y][x];
      if (k === 0) gg2.fillStyle = '#0c1118';
      else if (k === 1) gg2.fillStyle = '#3d4a59';
      else gg2.fillStyle = '#5b6f85';
      gg2.fillRect(x * mw, y * mh, Math.ceil(mw), Math.ceil(mh));
      if (k !== 0 && y > 0 && kind[y - 1][x] === 0) {
        gg2.fillStyle = 'rgba(160,190,220,0.35)';
        gg2.fillRect(x * mw, y * mh, Math.ceil(mw), 1);
      }
    }
    gg2.fillStyle = '#ff5a3c';
    gg2.fillRect(SPAWN_TILE[0] * mw - 1, SPAWN_TILE[1] * mh - 1, mw + 2, mh + 2);
    gg2.fillStyle = '#5ae0ff';
    gg2.fillRect(EXIT_TILE[0] * mw, EXIT_TILE[1] * mh, mw, mh);
    gg2.strokeStyle = 'rgba(120,150,180,0.45)'; gg2.lineWidth = 1;
    gg2.strokeRect(0.5, 0.5, mm.c.width - 1, mm.c.height - 1);
    terrainMini = mm.c;
  }

  /** 미로 경로 표시 (서버가 계산한 최단경로) */
  function drawPath(ctx, path, time) {
    if (!path || path.length < 2) return;
    ctx.save();
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(path[0][0] * TILE, path[0][1] * TILE);
    for (let i = 1; i < path.length; i++) ctx.lineTo(path[i][0] * TILE, path[i][1] * TILE);
    ctx.strokeStyle = 'rgba(120,210,255,0.10)'; ctx.lineWidth = 26; ctx.stroke();
    ctx.strokeStyle = 'rgba(150,230,255,0.28)'; ctx.lineWidth = 2.4; ctx.stroke();
    // 흐르는 점선
    ctx.setLineDash([7, 11]);
    ctx.lineDashOffset = -((time * 26) % 18);
    ctx.strokeStyle = 'rgba(190,245,255,0.45)'; ctx.lineWidth = 2;
    ctx.stroke();
    ctx.setLineDash([]);
    // 방향 화살표
    for (let i = 3; i < path.length - 1; i += 6) {
      const [ax, ay] = path[i], [bx, by] = path[i + 1];
      const cx = (ax + bx) / 2 * TILE, cy = (ay + by) / 2 * TILE;
      const dx = (bx - ax) * 5, dy = (by - ay) * 5;
      const nn = Math.hypot(dx, dy) || 1;
      const ux = dx / nn, uy = dy / nn;
      poly(ctx, [[cx + ux * 6, cy + uy * 6], [cx - uy * 4, cy + ux * 4], [cx + uy * 4, cy - ux * 4]],
        'rgba(200,245,255,0.35)');
    }
    ctx.restore();
  }

  /** 입구 비콘 */
  function drawEntrance(ctx, x, y, time) {
    const pulse = 0.6 + Math.sin(time * 2.6) * 0.2;
    ctx.save();
    const gr = rgrad(ctx, x, y, 2, 34, [[0, `rgba(255,90,50,${0.35 * pulse})`], [1, 'rgba(120,20,10,0)']]);
    ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(x, y, 34, 0, TAU); ctx.fill();
    ell(ctx, x, y, 15, 9, 0, '#141a20');
    ell(ctx, x, y, 12.5, 7, 0, '#2b1410');
    for (let i = 0; i < 3; i++) {
      const r = 4 + i * 3 + Math.sin(time * 2 + i) * 1.2;
      ctx.strokeStyle = `rgba(255,120,70,${0.5 - i * 0.12})`; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.ellipse(x, y, r, r * 0.62, time * 0.4 + i, 0, TAU); ctx.stroke();
    }
    poly(ctx, [[x - 6, y - 2], [x + 8, y - 10], [x + 8, y - 2]], 'rgba(255,150,90,0.8)');
    ctx.restore();
  }

  /** 상점 유닛(아군) */
  const ALLY_SPR = {
    // 저그
    zergling: { type: 'zergling', pw: 15, ph: 12 },
    hydralisk: { type: 'hydralisk', pw: 20, ph: 22 },
    mutalisk: { type: 'mutalisk', pw: 43, ph: 30 },
    guardian: { type: 'guardian', pw: 43, ph: 34 },
    torrasque: { type: 'torrasque', pw: 37, ph: 28 },
    kerrigan: { type: 'kerrigan', pw: 31, ph: 33 },
    lurker: { tower: 5 },
    // 테란
    marine: { type: 'marine', pw: 14, ph: 19 },
    firebat: { type: 'firebat', pw: 16, ph: 19 },
    vulture: { type: 'vulture', pw: 26, ph: 20 },
    goliath: { type: 'goliath', pw: 31, ph: 32 },
    tank: { tower: 4 },
    ghost: { type: 'ghost', pw: 14, ph: 19 },
    rayner: { type: 'marine', pw: 16, ph: 22, tint: 'hue-rotate(-24deg) saturate(1.9) brightness(1.35)' },
    battlecruiser: { type: 'battlecruiser', pw: 74, ph: 33 },
    // 프로토스
    zealot: { type: 'zealot', pw: 22, ph: 26 },
    dragoon: { type: 'dragoon', pw: 31, ph: 23 },
    hightemplar: { type: 'hightemplar', pw: 15, ph: 21 },
    darktemplar: { type: 'darktemplar', pw: 15, ph: 21 },
    archon: { type: 'archon', pw: 31, ph: 31 },
    reaver: { type: 'reaver', pw: 31, ph: 24 },
  };

  function allySprite(key, fr) {
    const A = ALLY_SPR[key] || ALLY_SPR.zergling;
    const ck = 'al_' + key + '_' + fr;
    let cv = cache.get(ck);
    if (cv) return cv;
    const M = MSPR[A.type] || { w: 26, h: 21 };
    cv = sprite('alb_' + key + '_' + fr, M.w, M.h, (g, w, h) => drawUnitBody(g, A.type, w, h, fr), A.pw, A.ph);
    if (A.tint) cv = tintSprite(cv, A.tint, ck);
    cache.set(ck, cv);
    return cv;
  }

  function drawAlly(ctx, key, x, y, time, aim) {
    const A = ALLY_SPR[key] || ALLY_SPR.zergling;
    if (A.tower != null) {
      drawTower(ctx, A.tower, x, y, time, { aim: aim != null ? aim : -1.2, fa: -99 });
      return;
    }
    const M = MSPR[A.type] || { bar: 20 };
    const spr = allySprite(key, 0);
    const w = spr.width * PIX, h = spr.height * PIX;
    ctx.save();
    ctx.globalAlpha = 0.4; ctx.fillStyle = '#000';
    ctx.beginPath(); ctx.ellipse(x, y + 1, w * 0.3, h * 0.12, 0, 0, TAU); ctx.fill();
    ctx.restore();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(spr, Math.round(x - w / 2), Math.round(y - h), w, h);
    // 아군 표시(파란 발판 링)
    ctx.strokeStyle = 'rgba(110,200,255,0.55)'; ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.ellipse(x, y + 1, w * 0.36, h * 0.16, 0, 0, TAU); ctx.stroke();
  }

  // =====================================================================
  // 유닛 스프라이트
  // =====================================================================
  const frameCache = new Map();
  function tintSprite(src, tint, key) {
    const c = document.createElement('canvas');
    c.width = src.width; c.height = src.height;
    const g = c.getContext('2d');
    g.filter = tint;
    g.drawImage(src, 0, 0);
    g.filter = 'none';
    return c;
  }
  function baseSprite(name, fr) {
    const M = MSPR[name];
    const key = 'ub_' + name + '_' + fr;
    let cv = cache.get(key);
    if (!cv) {
      cv = sprite(key, M.w, M.h, (g, w, h) => drawUnitBody(g, name, w, h, fr), M.pw, M.ph);
    }
    return cv;
  }
  function unitSprite(ti, fr) {
    const T = MTYPES[ti], M = MSPR[T];
    const key = 'u' + ti + '_' + fr;
    if (frameCache.has(key)) return frameCache.get(key);
    let cv = baseSprite(M.base || T, fr);
    if (M.tint) cv = tintSprite(cv, M.tint, key);
    frameCache.set(key, cv);
    return cv;
  }

  function legs(g, pts, ph, col, thick, dark) {
    pts.forEach((p, i) => {
      const [x, y, dx, dy] = p;
      const k = Math.sin(ph + i * 1.6);
      const mx = x + dx * 0.55 + k * 1.6, my = y + dy * 0.5 - Math.abs(k) * 1.2;
      curve(g, [[x, y], [mx, my], [x + dx + k * 2.0, y + dy + Math.abs(k) * 0.4]], dark || '#1d1409', thick + 1.4);
      curve(g, [[x, y], [mx, my], [x + dx + k * 2.0, y + dy + Math.abs(k) * 0.4]], col, thick);
    });
  }

  function drawUnitBody(g, T, w, h, fr) {
    const ph = fr * 1.5708;
    const cx = w * 0.5, cy = h * 0.5;
    const bob = (fr % 2) ? 0 : 1;
    switch (T) {
      // ---------------------------------------------------------- 저글링
      case 'zergling': {
        const bx = cx + 1, by = cy + 3;
        legs(g, [[bx - 7, by - 2, -5, 6], [bx - 4, by - 1, -3, 7], [bx + 4, by - 1, 3, 7], [bx + 7, by - 2, 5, 6]], ph, '#7a4c1e', 2.0, '#2a1808');
        // 몸통(등판)
        poly(g, [[bx - 9, by - 2], [bx - 5, by - 8], [bx + 3, by - 9], [bx + 9, by - 5],
          [bx + 8, by + 1], [bx + 1, by + 4], [bx - 6, by + 3]], '#8a5c24');
        poly(g, [[bx - 7, by - 3], [bx - 4, by - 7], [bx + 3, by - 8], [bx + 7, by - 5],
          [bx + 2, by - 2]], '#b0803c');
        poly(g, [[bx + 1, by - 8], [bx + 4, by - 11], [bx + 6, by - 6]], '#4a3014');
        // 등 가시
        for (let i = 0; i < 3; i++) {
          const sx = bx - 3 + i * 4;
          poly(g, [[sx, by - 6 + i * 0.6], [sx + 1.4, by - 11 + i * 0.4], [sx + 3, by - 6 + i * 0.6]], '#3a240e');
        }
        // 꼬리
        curve(g, [[bx + 8, by + 1], [bx + 12, by - 1], [bx + 13, by - 6]], '#6b471c', 3);
        poly(g, [[bx + 13, by - 7], [bx + 15.5, by - 10], [bx + 13.5, by - 5]], '#4a3115');
        // 머리 + 턱
        poly(g, [[bx - 9, by - 3], [bx - 13, by - 5], [bx - 14, by - 1], [bx - 11, by + 2], [bx - 8, by + 1]], '#8a5c24');
        poly(g, [[bx - 12, by - 4], [bx - 15, by - 4.5], [bx - 13, by - 2]], '#c9a05a');
        poly(g, [[bx - 11, by + 1], [bx - 14.5, by + 3], [bx - 11, by + 2.5]], '#c9a05a');
        ell(g, bx - 11, by - 2, 1.3, 1.3, 0, '#ffe36a');
        glow(g, bx - 11, by - 2, 3.2, 'rgba(255,200,80,0.55)');
        // 앞 발톱
        curve(g, [[bx - 7, by + 2], [bx - 11, by + 5], [bx - 13, by + 4]], '#d8cbb0', 1.6);
        break;
      }
      // ---------------------------------------------------- 히드라리스크
      case 'hydralisk': {
        const bx = cx + 1, by = cy + 9;
        legs(g, [[bx - 5, by - 3, -4, 6], [bx, by - 2, -1, 6], [bx + 5, by - 2, 3, 6]], ph, '#5c7a28', 1.9, '#1e2a0d');
        // 꼬리 (오른쪽으로 감겨 올라감)
        curve(g, [[bx + 4, by - 5], [bx + 13, by - 3], [bx + 15, by + 4], [bx + 9, by + 7], [bx + 5, by + 4]], '#33471a', 5);
        curve(g, [[bx + 4, by - 5], [bx + 13, by - 3], [bx + 15, by + 4], [bx + 9, by + 7], [bx + 5, by + 4]], '#5d7c2a', 2.6);
        // 몸통 (S자)
        poly(g, [[bx - 6, by - 2], [bx - 8, by - 9], [bx - 5, by - 16], [bx + 1, by - 18],
          [bx + 6, by - 14], [bx + 7, by - 6], [bx + 4, by - 1]], '#4f6a25');
        poly(g, [[bx - 3, by - 3], [bx - 5, by - 9], [bx - 3, by - 15], [bx + 1, by - 16],
          [bx + 4, by - 12], [bx + 4, by - 6], [bx + 2, by - 2]], '#71912f');
        // 갑각 마디
        for (let i = 0; i < 4; i++) {
          curve(g, [[bx - 5 + i * 0.6, by - 4 - i * 3.2], [bx + 1, by - 5 - i * 3.2], [bx + 5, by - 4 - i * 3.2]], 'rgba(40,58,16,0.45)', 1.1);
        }
        // 갈기(후드) — 머리 뒤로 부채처럼
        for (let i = 0; i < 7; i++) {
          const a = 0.15 + i * 0.19;
          const ex = bx - 3 + Math.cos(a) * 15, ey = by - 15 - Math.sin(a) * 13;
          poly(g, [[bx - 4, by - 13], [ex, ey], [bx - 1 + i * 0.6, by - 15]], i % 2 ? '#93b34a' : '#6f8f34');
          line(g, bx - 4, by - 13, ex, ey, 'rgba(40,58,16,0.35)', 0.8);
        }
        // 머리 (왼쪽으로 길게)
        poly(g, [[bx - 4, by - 18], [bx - 12, by - 21], [bx - 16, by - 19], [bx - 14, by - 15],
          [bx - 7, by - 14], [bx - 3, by - 15]], '#6a8934');
        poly(g, [[bx - 5, by - 17], [bx - 12, by - 19.5], [bx - 14, by - 18], [bx - 8, by - 15.5]], '#87a844');
        // 턱
        poly(g, [[bx - 13, by - 16], [bx - 18, by - 15], [bx - 13, by - 14]], '#c9d2a0');
        poly(g, [[bx - 12, by - 19], [bx - 17, by - 20], [bx - 12, by - 18]], '#c9d2a0');
        // 눈
        ell(g, bx - 9, by - 18, 1.3, 1.3, 0, '#ff5d4d');
        glow(g, bx - 9, by - 18, 3.6, 'rgba(255,80,60,0.55)');
        // 낫 발톱 (앞으로)
        const sw = (fr % 2) ? 1.2 : -1.2;
        for (const s of [0, 1]) {
          const ox = bx - 4 - s * 3, oy = by - 10 + s * 3;
          curve(g, [[ox, oy], [ox - 8, oy + 2 + sw], [ox - 13, oy - 4 + sw]], '#d5dcb0', 2.6);
          curve(g, [[ox, oy], [ox - 7, oy + 2 + sw], [ox - 11, oy - 2 + sw]], '#8f9a6a', 1.1);
        }
        // 등판 가시
        for (let i = 0; i < 4; i++) {
          poly(g, [[bx - 2 + i * 2.2, by - 12 - i * 0.4], [bx - 1 + i * 2.2, by - 17 - i * 0.4], [bx + 0.8 + i * 2.2, by - 12 - i * 0.4]], '#9dbb52');
        }
        break;
      }
      // ------------------------------------------------------------ 질럿
      case 'zealot': {
        const bx = cx, by = cy + 4;
        legs(g, [[bx - 3, by + 2, -2, 7], [bx + 3, by + 2, 2, 7]], ph, '#22406e', 3, '#101f36');
        // 몸(가슴 갑주)
        poly(g, [[bx - 5, by + 2], [bx - 6, by - 6], [bx - 3, by - 11], [bx + 3, by - 11],
          [bx + 6, by - 6], [bx + 5, by + 2]], '#2f5fa8');
        poly(g, [[bx - 4, by - 1], [bx - 4, by - 8], [bx, by - 10], [bx + 4, by - 8], [bx + 4, by - 1]], '#4a86d8');
        poly(g, [[bx - 1, by - 9], [bx + 1, by - 9], [bx + 1, by - 2], [bx - 1, by - 2]], '#8fd0ff');
        // 금장 어깨 갑주
        poly(g, [[bx - 7, by - 9], [bx - 4, by - 12], [bx - 2, by - 9], [bx - 5, by - 7]], '#e2bf52');
        poly(g, [[bx + 7, by - 9], [bx + 4, by - 12], [bx + 2, by - 9], [bx + 5, by - 7]], '#e2bf52');
        // 투구 + 바이저
        poly(g, [[bx - 3, by - 12], [bx, by - 16], [bx + 3, by - 12], [bx + 2, by - 9], [bx - 2, by - 9]], '#24477f');
        poly(g, [[bx - 2, by - 13], [bx + 2, by - 13], [bx + 1.4, by - 11.5], [bx - 1.4, by - 11.5]], '#7fe6ff');
        glow(g, bx, by - 12.5, 5, 'rgba(110,230,255,0.55)');
        // 사이오닉 블레이드 (양팔)
        const gl = 9 + (fr % 2) * 2;
        for (const s of [-1, 1]) {
          curve(g, [[bx + s * 5, by - 5], [bx + s * 9, by - 7], [bx + s * 6, by - 6 - gl]], 'rgba(150,240,255,0.95)', 2.6);
          curve(g, [[bx + s * 5, by - 5], [bx + s * 9, by - 7], [bx + s * 6, by - 6 - gl]], 'rgba(255,255,255,0.85)', 1.1);
          glow(g, bx + s * 6, by - 6 - gl * 0.6, 6, 'rgba(120,230,255,0.35)');
        }
        // 허리 띠
        poly(g, [[bx - 5, by + 1], [bx + 5, by + 1], [bx + 4, by + 3], [bx - 4, by + 3]], '#d9b23e');
        break;
      }
      // ----------------------------------------------------------- 드라군
      case 'dragoon': {
        const bx = cx, by = cy + 2;
        // 4족 다리
        legs(g, [[bx - 8, by + 4, -6, 7], [bx - 3, by + 6, -3, 7], [bx + 3, by + 6, 3, 7], [bx + 8, by + 4, 6, 7]], ph, '#8a5c26', 2.2, '#3a240c');
        // 몸체(갑주)
        poly(g, [[bx - 12, by + 2], [bx - 10, by - 6], [bx - 3, by - 9], [bx + 6, by - 8],
          [bx + 12, by - 2], [bx + 10, by + 5], [bx - 4, by + 7]], '#7a4a1e');
        poly(g, [[bx - 9, by - 1], [bx - 6, by - 7], [bx + 2, by - 7], [bx + 8, by - 2],
          [bx + 4, by + 3], [bx - 6, by + 3]], '#b06a2c');
        poly(g, [[bx - 6, by - 4], [bx - 2, by - 6.5], [bx + 3, by - 5], [bx + 1, by - 2]], '#d08a3c');
        // 에너지 코어
        const pulse = 0.8 + 0.2 * Math.sin(fr * 1.6);
        glow(g, bx + 1, by - 4, 9 * pulse, 'rgba(120,220,255,0.45)');
        ell(g, bx + 1, by - 4, 3.6, 3.6, 0, '#8fe6ff');
        ell(g, bx + 1, by - 4, 2, 2, 0, '#eafcff');
        // 포신
        curve(g, [[bx - 11, by - 2], [bx - 16, by - 3], [bx - 19, by - 1 + (fr % 2)]], '#8a8f96', 3);
        poly(g, [[bx - 19, by - 3 + (fr % 2)], [bx - 22, by - 3 + (fr % 2)], [bx - 22, by + 0.5 + (fr % 2)], [bx - 19, by + 0.5 + (fr % 2)]], '#5b636b');
        ell(g, bx - 22, by - 1 + (fr % 2), 1.4, 1.4, 0, '#ffd08a');
        // 금장 장식
        poly(g, [[bx - 4, by + 5], [bx + 5, by + 5], [bx + 3, by + 7], [bx - 2, by + 7]], '#e8c06a');
        break;
      }
      // -------------------------------------------------------- 뮤탈리스크
      case 'mutalisk': {
        const bx = cx, by = cy + 2;
        const flap = (fr % 2) ? 1 : -1;
        // 날개 2쌍
        for (const s of [-1, 1]) {
          const wx = bx + s * 20, wy = by - 6 * flap;
          poly(g, [[bx + s * 3, by - 2], [wx, wy - 6], [wx - s * 2, wy + 3], [bx + s * 9, by + 2]], '#6a3f86');
          poly(g, [[bx + s * 3, by - 2], [wx, wy - 6], [bx + s * 10, by - 4]], '#a873c8');
          g.globalAlpha = 0.5;
          poly(g, [[bx + s * 4, by - 1], [wx - s * 3, wy - 3], [wx - s * 6, wy + 2], [bx + s * 10, by + 1]], '#c79ae0');
          g.globalAlpha = 1;
          // 날개 뼈대
          line(g, bx + s * 3, by - 2, wx, wy - 5, 'rgba(60,30,80,0.8)', 1.2);
        }
        // 몸통
        poly(g, [[bx - 7, by], [bx - 5, by - 6], [bx + 2, by - 7], [bx + 8, by - 2],
          [bx + 6, by + 4], [bx - 2, by + 5]], '#7a4a9a');
        poly(g, [[bx - 4, by - 2], [bx - 2, by - 6], [bx + 3, by - 5], [bx + 5, by - 1],
          [bx + 2, by + 3], [bx - 3, by + 2]], '#a06ac0');
        // 머리 / 눈
        ell(g, bx - 6, by - 3, 3.4, 3, 0, '#8f5ab0');
        ell(g, bx - 6.5, by - 3, 1.4, 1.4, 0, '#ffe36a');
        glow(g, bx - 6.5, by - 3, 4, 'rgba(255,210,90,0.5)');
        // 꼬리 + 침
        curve(g, [[bx + 7, by + 2], [bx + 14, by + 5], [bx + 17, by + 1]], '#5a3372', 2.6);
        poly(g, [[bx + 17, by + 1], [bx + 21, by - 1], [bx + 17, by + 3]], '#d9a8f0');
        // 다리(접힌)
        curve(g, [[bx - 1, by + 4], [bx - 3, by + 8], [bx - 6, by + 8]], '#4a2b5e', 1.6);
        curve(g, [[bx + 3, by + 4], [bx + 5, by + 8], [bx + 8, by + 8]], '#4a2b5e', 1.6);
        break;
      }
      // ------------------------------------------------------------ 스커지
      case 'scourge': {
        const bx = cx, by = cy;
        for (let i = 0; i < 4; i++) {
          const a = i / 4 * TAU + ph * 0.5;
          curve(g, [[bx, by], [bx + Math.cos(a) * 7, by + Math.sin(a) * 5],
            [bx + Math.cos(a + 0.5) * 11, by + Math.sin(a + 0.5) * 8]], '#4a2b5e', 2);
        }
        ell(g, bx, by, 5, 4.6, 0, '#5f3378');
        ell(g, bx - 0.5, by - 1, 3.4, 3, 0, '#9a60c0');
        // 발광 낭
        glow(g, bx + 2, by + 1, 6, 'rgba(200,120,255,0.5)');
        ell(g, bx + 2, by + 1, 1.8, 1.6, 0, '#e8c0ff');
        ell(g, bx - 3, by - 1.5, 1, 1, 0, '#ffe0ff');
        break;
      }
      // ------------------------------------------------------------- 아콘
      case 'archon': {
        const bx = cx, by = cy + 1;
        const pulse = 0.85 + 0.15 * Math.sin(fr * 1.7);
        glow(g, bx, by, 17 * pulse, 'rgba(90,180,255,0.55)');
        glow(g, bx, by, 10 * pulse, 'rgba(150,230,255,0.55)');
        // 소용돌이 껍질
        ell(g, bx, by, 8.5, 9.5, 0, 'rgba(80,170,255,0.55)');
        ell(g, bx, by, 6.5, 7.5, 0, 'rgba(130,215,255,0.75)');
        ell(g, bx, by, 4.2, 4.6, 0, '#dff7ff');
        ell(g, bx - 1.4, by - 1.8, 1.8, 1.8, 0, '#ffffff');
        // 번개 호
        for (let i = 0; i < 4; i++) {
          const a = i * 1.7 + ph * 0.6;
          g.beginPath();
          g.moveTo(bx + Math.cos(a) * 5, by + Math.sin(a) * 5.5);
          g.lineTo(bx + Math.cos(a + 0.3) * 9, by + Math.sin(a + 0.3) * 10);
          g.lineTo(bx + Math.cos(a + 0.15) * 12, by + Math.sin(a + 0.15) * 13);
          g.strokeStyle = 'rgba(210,245,255,0.9)'; g.lineWidth = 1.4; g.stroke();
        }
        // 하단 소용돌이
        ell(g, bx, by + 8, 5, 2.2, 0, 'rgba(120,200,255,0.4)');
        break;
      }
      // ------------------------------------------------------ 울트라리스크
      case 'ultralisk': {
        const bx = cx, by = cy + 9;
        // 4족
        legs(g, [[bx - 15, by - 2, -6, 8], [bx - 7, by + 1, -3, 9], [bx + 7, by + 1, 3, 9], [bx + 15, by - 2, 6, 8]], ph, '#6a4a22', 3.6, '#22160a');
        // 몸통
        poly(g, [[bx - 21, by - 1], [bx - 19, by - 12], [bx - 8, by - 18], [bx + 7, by - 17],
          [bx + 18, by - 9], [bx + 20, by + 1], [bx + 6, by + 5], [bx - 12, by + 5]], '#4f3518');
        poly(g, [[bx - 17, by - 6], [bx - 14, by - 15], [bx - 4, by - 18], [bx + 9, by - 14],
          [bx + 15, by - 7], [bx + 4, by - 3], [bx - 9, by - 3]], '#7a5426');
        // 등 갑각 판 (3열)
        for (let r = 0; r < 2; r++) {
          for (let i = -2; i <= 2; i++) {
            const px = bx + i * 7 + r * 3.5, py = by - 12 - r * 4;
            poly(g, [[px - 4, py + 3], [px, py - 5 - Math.abs(i) * 0.6], [px + 4, py + 3]], r ? '#6b4c1e' : '#3f2a10');
            poly(g, [[px - 2.4, py + 2], [px, py - 3.4 - Math.abs(i) * 0.6], [px + 2.4, py + 2]], r ? '#a87c34' : '#8a6430');
          }
        }
        // 카이저 블레이드 (거대한 상아)
        const sw = (fr % 2) ? 1.6 : -1.6;
        poly(g, [[bx - 20, by - 6], [bx - 33, by - 17 + sw], [bx - 28, by - 6], [bx - 21, by - 2]], '#f2e8ce');
        poly(g, [[bx - 20, by - 6], [bx - 31, by - 15 + sw], [bx - 25, by - 7], [bx - 20, by - 4]], '#cbbfa4');
        poly(g, [[bx - 19, by + 1], [bx - 31, by + 6 - sw], [bx - 24, by + 8], [bx - 18, by + 5]], '#e2d6ba');
        poly(g, [[bx - 19, by + 2], [bx - 29, by + 6 - sw], [bx - 23, by + 7]], '#b9ac8f');
        // 머리
        poly(g, [[bx - 20, by - 8], [bx - 26, by - 9], [bx - 27, by - 3], [bx - 21, by + 1]], '#5a3c18');
        poly(g, [[bx - 22, by - 7], [bx - 25, by - 8], [bx - 25.5, by - 4], [bx - 22, by - 2]], '#8a6430');
        ell(g, bx - 23, by - 6, 1.7, 1.7, 0, '#ff7a4a');
        glow(g, bx - 23, by - 6, 4.4, 'rgba(255,110,60,0.5)');
        // 꼬리
        curve(g, [[bx + 19, by - 2], [bx + 25, by + 1], [bx + 24, by + 5]], '#3f2a10', 3.4);
        // 다리 갑각
        poly(g, [[bx + 8, by + 2], [bx + 15, by + 3], [bx + 17, by + 6], [bx + 9, by + 6]], '#3f2a10');
        break;
      }
      // ----------------------------------------------------------- 케리건
      case 'kerrigan': {
        const bx = cx, by = cy + 6;
        // 뼈 날개
        for (const s of [-1, 1]) {
          g.globalAlpha = 0.92;
          poly(g, [[bx + s * 4, by - 10], [bx + s * 22, by - 26], [bx + s * 16, by - 10],
            [bx + s * 19, by + 4], [bx + s * 8, by - 4]], '#5b3a4a');
          poly(g, [[bx + s * 5, by - 11], [bx + s * 19, by - 23], [bx + s * 14, by - 11],
            [bx + s * 15, by - 1], [bx + s * 8, by - 6]], '#8a5f70');
          g.globalAlpha = 1;
          for (let i = 0; i < 3; i++) {
            line(g, bx + s * 5, by - 9, bx + s * (18 - i * 2), by - (22 - i * 7), 'rgba(200,160,180,0.5)', 1);
          }
        }
        // 다리
        legs(g, [[bx - 3, by + 6, -2, 8], [bx + 3, by + 6, 2, 8]], ph, '#3d2148', 2.6, '#1a0d21');
        // 몸통
        poly(g, [[bx - 6, by + 6], [bx - 5, by - 6], [bx, by - 11], [bx + 5, by - 6], [bx + 6, by + 6]], '#5a2f6e');
        poly(g, [[bx - 4, by + 2], [bx - 3, by - 5], [bx, by - 8], [bx + 3, by - 5], [bx + 4, by + 2]], '#7a3f92');
        poly(g, [[bx - 1.5, by - 4], [bx + 1.5, by - 4], [bx + 1, by + 4], [bx - 1, by + 4]], '#a86ac0');
        // 머리 + 머리카락
        ell(g, bx, by - 14, 3.2, 3.6, 0, '#c98aa8');
        poly(g, [[bx - 4, by - 20], [bx + 4, by - 20], [bx + 3, by - 14], [bx - 3, by - 14]], '#a84f2a');
        for (let i = -3; i <= 3; i++) curve(g, [[bx + i * 1.2, by - 18], [bx + i * 2.4, by - 22], [bx + i * 3.4, by - 25]], '#8a3f1e', 1.6);
        ell(g, bx - 1.4, by - 14.5, 0.8, 0.8, 0, '#ffe0f0');
        ell(g, bx + 1.4, by - 14.5, 0.8, 0.8, 0, '#ffe0f0');
        // 사이오닉 칼날
        for (const s of [-1, 1]) {
          curve(g, [[bx + s * 5, by - 6], [bx + s * 10, by - 8], [bx + s * 12, by - 16]], 'rgba(210,120,255,0.9)', 2.4);
          glow(g, bx + s * 11, by - 13, 6, 'rgba(190,90,255,0.35)');
        }
        // 에너지 오라
        g.globalAlpha = 0.25;
        ell(g, bx, by - 4, 9, 14, 0, '#a04ad0');
        g.globalAlpha = 1;
        break;
      }
      // ------------------------------------------------------ 배틀크루저
      case 'battlecruiser': {
        const bx = cx, by = cy + 2, bobY = (fr % 2) ? 0 : 1;
        // 엔진 불꽃
        glow(g, bx - 30, by + 3 + bobY, 9, 'rgba(110,210,255,0.55)');
        poly(g, [[bx - 30, by + 1 + bobY], [bx - 38, by + 3 + bobY], [bx - 30, by + 6 + bobY]], '#8fe6ff');
        // 선체
        poly(g, [[bx - 30, by + 2 + bobY], [bx - 24, by - 8 + bobY], [bx + 10, by - 10 + bobY],
          [bx + 30, by - 3 + bobY], [bx + 24, by + 7 + bobY], [bx - 12, by + 9 + bobY]], '#4e5b68');
        poly(g, [[bx - 24, by - 6 + bobY], [bx - 14, by - 10 + bobY], [bx + 12, by - 9 + bobY],
          [bx + 26, by - 4 + bobY], [bx + 8, by + 1 + bobY], [bx - 17, by + 2 + bobY]], '#8b9aa8');
        poly(g, [[bx - 16, by - 6 + bobY], [bx - 4, by - 9 + bobY], [bx + 14, by - 8 + bobY],
          [bx + 4, by - 4 + bobY], [bx - 10, by - 3 + bobY]], '#b3c2d0');
        // 함교
        poly(g, [[bx - 2, by - 9 + bobY], [bx + 6, by - 9 + bobY], [bx + 4, by - 15 + bobY],
          [bx + 1, by - 15 + bobY]], '#a9b8c6');
        poly(g, [[bx + 1, by - 13 + bobY], [bx + 5, by - 13 + bobY], [bx + 4, by - 11 + bobY], [bx + 2, by - 11 + bobY]], '#ffe08a');
        // 포탑
        for (const px of [-16, -4, 10]) {
          poly(g, [[bx + px - 3, by + 7 + bobY], [bx + px + 3, by + 7 + bobY], [bx + px + 2, by + 10 + bobY], [bx + px - 2, by + 10 + bobY]], '#2f3a44');
          line(g, bx + px, by + 8 + bobY, bx + px + 5, by + 5 + bobY, '#cfe6ff', 1.4);
        }
        // 창문
        for (let i = 0; i < 5; i++) {
          const wx = bx - 12 + i * 5;
          g.fillStyle = i % 2 ? '#ffe08a' : '#bfe6ff';
          g.fillRect(wx, by - 3 + bobY, 2, 1.6);
        }
        // 측면 장갑
        poly(g, [[bx - 26, by + 3 + bobY], [bx - 10, by + 6 + bobY], [bx + 10, by + 6 + bobY],
          [bx + 22, by + 3 + bobY], [bx + 20, by + 8 + bobY], [bx - 10, by + 10 + bobY], [bx - 26, by + 7 + bobY]], '#3a4652');
        break;
      }
      // ------------------------------------------------------------- 리버
      case 'reaver': {
        const bx = cx, by = cy + 3;
        // 다리 4개
        legs(g, [[bx - 9, by + 5, -5, 7], [bx - 3, by + 7, -2, 7], [bx + 3, by + 7, 2, 7], [bx + 9, by + 5, 5, 7]], ph, '#a2802f', 2.4, '#3e2f0d');
        // 둥근 몸체
        ell(g, bx, by, 14, 10, 0, '#6b5420');
        ell(g, bx, by - 1, 13, 9, 0, '#a98a3a');
        ell(g, bx - 1, by - 3, 10, 6.4, 0, '#c9a94e');
        ell(g, bx - 2, by - 5, 6.6, 3.6, 0, '#e8cf86');
        // 등판 홈
        for (let i = -2; i <= 2; i++) {
          curve(g, [[bx + i * 4, by - 7], [bx + i * 4 + 1, by - 3], [bx + i * 4, by + 1]], 'rgba(90,70,25,0.55)', 1.2);
        }
        // 앞 스카라브 발사구
        poly(g, [[bx - 13, by - 1], [bx - 19, by - 4], [bx - 19, by + 3], [bx - 13, by + 4]], '#4a3a12');
        ell(g, bx - 17, by - 0.5, 2.2, 2.6, 0, '#ffd27a');
        glow(g, bx - 17, by - 0.5, 6, 'rgba(255,200,90,0.4)');
        // 금장 테두리
        ell(g, bx, by - 1, 13.5, 9.5, 0, null, '#e8c06a', 1.2);
        break;
      }
      // ------------------------------------------------------------ 고스트
      case 'ghost': {
        const bx = cx, by = cy + 4;
        legs(g, [[bx - 3, by + 2, -2, 8], [bx + 3, by + 2, 2, 8]], ph, '#2b3a4a', 3, '#101820');
        // 슈트
        poly(g, [[bx - 5, by + 2], [bx - 6, by - 7], [bx - 3, by - 11], [bx + 3, by - 11],
          [bx + 6, by - 7], [bx + 5, by + 2]], '#33465a');
        poly(g, [[bx - 3, by - 2], [bx - 3, by - 8], [bx + 3, by - 8], [bx + 3, by - 2]], '#45607a');
        // 어깨 패드
        poly(g, [[bx - 7, by - 8], [bx - 4, by - 11], [bx - 3, by - 7], [bx - 6, by - 6]], '#25303c');
        poly(g, [[bx + 7, by - 8], [bx + 4, by - 11], [bx + 3, by - 7], [bx + 6, by - 6]], '#25303c');
        // 투구 + 바이저
        ell(g, bx, by - 13, 3.6, 4, 0, '#2b3a4a');
        poly(g, [[bx - 3, by - 13.5], [bx + 3, by - 13.5], [bx + 2.4, by - 11.6], [bx - 2.4, by - 11.6]], '#7af0b0');
        glow(g, bx, by - 12.5, 5.5, 'rgba(110,240,170,0.5)');
        // 저격총
        poly(g, [[bx + 4, by - 6], [bx + 17, by - 7.5], [bx + 17, by - 4.5], [bx + 4, by - 3]], '#20292f');
        poly(g, [[bx + 8, by - 5], [bx + 13, by - 5.6], [bx + 13, by - 3.6], [bx + 8, by - 3.2]], '#8ef0b8');
        // 케이프(클로킹)
        g.globalAlpha = 0.3;
        poly(g, [[bx - 5, by - 8], [bx - 9, by + 4], [bx - 2, by + 3]], '#63e0c0');
        g.globalAlpha = 1;
        break;
      }
      // ----------------------------------------------------------- 골리앗
      case 'goliath': {
        const bx = cx, by = cy + 3;
        // 다리(기계)
        for (const s of [-1, 1]) {
          curve(g, [[bx + s * 5, by + 4], [bx + s * 8, by + 12], [bx + s * 5, by + 17]], '#5b6a72', 4);
          curve(g, [[bx + s * 5, by + 4], [bx + s * 8, by + 12], [bx + s * 5, by + 17]], '#8698a2', 1.6);
          poly(g, [[bx + s * 2, by + 16], [bx + s * 9, by + 16], [bx + s * 9, by + 18.5], [bx + s * 2, by + 18.5]], '#3a464c');
        }
        // 몸통
        poly(g, [[bx - 8, by + 4], [bx - 9, by - 8], [bx - 4, by - 13], [bx + 4, by - 13],
          [bx + 9, by - 8], [bx + 8, by + 4]], '#6b7d86');
        poly(g, [[bx - 5, by - 2], [bx - 6, by - 8], [bx - 1, by - 11], [bx + 5, by - 8], [bx + 5, by - 1]], '#93a7b2');
        // 조종석
        poly(g, [[bx - 3, by - 12], [bx + 3, by - 12], [bx + 2, by - 16], [bx - 2, by - 16]], '#3f4d55');
        poly(g, [[bx - 2, by - 14.6], [bx + 2, by - 14.6], [bx + 1.6, by - 12.8], [bx - 1.6, by - 12.8]], '#ffd48a');
        // 미사일 포드 2기
        for (const s of [-1, 1]) {
          poly(g, [[bx + s * 8, by - 8], [bx + s * 13, by - 11], [bx + s * 14, by - 4], [bx + s * 9, by - 2]], '#3f4d55');
          for (let i = 0; i < 3; i++) {
            g.fillStyle = '#c8d8e2';
            g.fillRect(bx + s * 10 - 1, by - 9 + i * 2, 3, 1.2);
          }
        }
        // 기관포
        poly(g, [[bx + 6, by - 3], [bx + 16, by - 5], [bx + 16, by - 2], [bx + 6, by]], '#8a9aa4');
        poly(g, [[bx - 6, by - 3], [bx - 16, by - 5], [bx - 16, by - 2], [bx - 6, by]], '#8a9aa4');
        break;
      }
      // ------------------------------------------------------ 다크 템플러
      case 'darktemplar': {
        const bx = cx, by = cy + 4;
        // 로브
        poly(g, [[bx - 6, by + 8], [bx - 7, by - 4], [bx - 3, by - 12], [bx + 3, by - 12],
          [bx + 7, by - 4], [bx + 6, by + 8], [bx, by + 6]], '#26303a');
        poly(g, [[bx - 4, by + 6], [bx - 5, by - 4], [bx - 2, by - 9], [bx + 2, by - 9], [bx + 4, by - 3], [bx + 3, by + 6]], '#394857');
        // 후드
        poly(g, [[bx - 4, by - 10], [bx, by - 15], [bx + 4, by - 10], [bx + 3, by - 6], [bx - 3, by - 6]], '#1c242c');
        ell(g, bx, by - 10, 2.2, 2, 0, '#0d1216');
        // 눈(초록)
        ell(g, bx - 1, by - 10.5, 0.7, 0.7, 0, '#7affd0');
        ell(g, bx + 1, by - 10.5, 0.7, 0.7, 0, '#7affd0');
        glow(g, bx, by - 10.5, 4.5, 'rgba(110,255,200,0.45)');
        // 워프 블레이드
        const sw = (fr % 2) ? 1.5 : -1.5;
        curve(g, [[bx + 5, by - 2], [bx + 12, by - 6], [bx + 14, by - 16 + sw]], 'rgba(140,255,210,0.9)', 2.6);
        curve(g, [[bx + 5, by - 2], [bx + 12, by - 6], [bx + 14, by - 16 + sw]], 'rgba(255,255,255,0.85)', 1);
        glow(g, bx + 12, by - 10, 7, 'rgba(110,255,200,0.4)');
        // 그림자 잔상
        g.globalAlpha = 0.22;
        poly(g, [[bx - 9, by + 8], [bx - 10, by - 2], [bx - 6, by + 2], [bx - 5, by + 8]], '#5cffcf');
        g.globalAlpha = 1;
        break;
      }
      // ----------------------------------------------------------- 가디언
      case 'guardian': {
        const bx = cx, by = cy + 2, bobY = (fr % 2) ? 0 : 1;
        // 처진 날개
        for (const s of [-1, 1]) {
          poly(g, [[bx + s * 3, by - 4], [bx + s * 20, by - 12 + bobY], [bx + s * 22, by + 4 + bobY],
            [bx + s * 10, by + 8 + bobY], [bx + s * 4, by + 2]], '#4a3159');
          poly(g, [[bx + s * 4, by - 3], [bx + s * 17, by - 9 + bobY], [bx + s * 18, by + 2 + bobY],
            [bx + s * 9, by + 5 + bobY]], '#6b4a80');
          g.globalAlpha = 0.45;
          poly(g, [[bx + s * 5, by - 2], [bx + s * 15, by - 7 + bobY], [bx + s * 14, by + 1 + bobY]], '#9a7ab0');
          g.globalAlpha = 1;
          line(g, bx + s * 3, by - 3, bx + s * 19, by - 8 + bobY, 'rgba(30,18,38,0.7)', 1.2);
        }
        // 몸통 + 산성 낭
        ell(g, bx, by, 9, 8, 0, '#543a66');
        ell(g, bx - 1, by - 2, 7, 5.6, 0, '#7a5390');
        glow(g, bx - 1, by + 2, 9, 'rgba(150,220,120,0.35)');
        ell(g, bx - 1, by + 2, 4.4, 3.6, 0, '#a8d878');
        ell(g, bx - 2, by + 1, 2, 1.6, 0, '#d8f0a0');
        // 머리 + 눈
        ell(g, bx - 9, by - 3, 3.4, 3, 0, '#6b4a80');
        ell(g, bx - 10, by - 3, 1.3, 1.3, 0, '#ffe36a');
        glow(g, bx - 10, by - 3, 4, 'rgba(255,220,90,0.45)');
        // 촉수 다리
        for (const s of [-1, 1]) curve(g, [[bx + s * 6, by + 5], [bx + s * 9, by + 10], [bx + s * 6, by + 13]], '#3d2a4a', 2);
        break;
      }
    }
  }

  function drawMonster(ctx, ti, x, y, time, phase, hpRatio, scale = 1, dirX = 1) {
    const T = MTYPES[ti], M = MSPR[T];
    const frame = Math.floor(phase * 5) % 4;
    const spr = unitSprite(ti, frame);
    const pw = M.pw, ph = M.ph;
    const sm = (M.sc || 1) * scale;
    const w = pw * PIX * sm, h = ph * PIX * sm;
    const fly = M.fly;
    const bob = fly ? Math.sin(time * 3 + phase * 2) * 2.2 : 0;
    // 그림자
    ctx.save();
    ctx.globalAlpha = fly ? 0.26 : 0.42;
    ctx.fillStyle = '#000';
    ctx.beginPath();
    ctx.ellipse(x + 1, y + 1 + (fly ? 8 : 0), w * 0.32, h * 0.13, 0, 0, TAU);
    ctx.fill();
    ctx.restore();
    // 본체 (픽셀 유지)
    ctx.imageSmoothingEnabled = false;
    blit(ctx, spr, x, y + bob, w, h, dirX < 0);
    // 체력바
    if (hpRatio < 0.999) {
      const bw = Math.max(15, M.bar * scale * 0.92);
      const bx = x - bw / 2, by = y - h - 5 + bob;
      ctx.fillStyle = 'rgba(0,0,0,0.75)'; ctx.fillRect(bx - 1, by - 1, bw + 2, 5);
      const r = Math.max(0, Math.min(1, hpRatio));
      ctx.fillStyle = r > 0.6 ? '#5ef07a' : r > 0.3 ? '#ffd24a' : '#ff5b52';
      ctx.fillRect(bx, by, bw * r, 3);
      ctx.strokeStyle = 'rgba(150,220,255,0.22)'; ctx.lineWidth = 1;
      ctx.strokeRect(bx - 0.5, by - 0.5, bw + 1, 4);
    }
  }

  // =====================================================================
  // 타워
  // =====================================================================
  const TOWER_W = 62, TOWER_H = 64;

  function creepPatch(g, cx, cy, rx, ry, seed) {
    const R = rng(seed);
    g.save();
    g.fillStyle = rgrad(g, cx, cy, rx * 0.2, rx * 1.15,
      [[0, 'rgba(120,52,116,0.85)'], [0.55, 'rgba(80,30,84,0.62)'], [1, 'rgba(48,18,52,0)']]);
    g.beginPath();
    const N = 18;
    for (let i = 0; i <= N; i++) {
      const a = i / N * TAU;
      const r = 0.72 + R() * 0.4;
      const px = cx + Math.cos(a) * rx * r, py = cy + Math.sin(a) * ry * r;
      i ? g.lineTo(px, py) : g.moveTo(px, py);
    }
    g.closePath(); g.fill();
    // 점막 혈관
    for (let i = 0; i < 9; i++) {
      const a = R() * TAU;
      g.strokeStyle = `rgba(180,92,190,${0.14 + R() * 0.2})`; g.lineWidth = 1;
      g.beginPath();
      g.moveTo(cx, cy);
      g.quadraticCurveTo(cx + Math.cos(a + 0.4) * rx * 0.5, cy + Math.sin(a + 0.4) * ry * 0.5,
        cx + Math.cos(a) * rx * 0.85, cy + Math.sin(a) * ry * 0.85);
      g.stroke();
    }
    // 발광 포자
    for (let i = 0; i < 12; i++) {
      const a = R() * TAU, r = R() * 0.85;
      g.fillStyle = R() > 0.5 ? 'rgba(220,140,235,0.55)' : 'rgba(140,230,180,0.3)';
      g.beginPath(); g.arc(cx + Math.cos(a) * rx * r, cy + Math.sin(a) * ry * r, 0.7 + R() * 0.9, 0, TAU); g.fill();
    }
    g.restore();
  }

  function towerSprite(type) {
    const key = 'tw' + type;
    return sprite(key, TOWER_W, TOWER_H, (g, w, h) => {
      const cx = w / 2, cy = h * 0.62;
      if (type <= 2) {                            // 성큰 콜로니 계열
        const big = type === 2 ? 1.18 : type === 1 ? 1.08 : 1;
        creepPatch(g, cx, cy + 10, 30 * big, 16 * big, 9001 + type);
        // 흙더미 / 살덩이 기둥
        ell(g, cx, cy + 7, 20 * big, 8.5 * big, 0, '#1b0f14');
        ell(g, cx, cy + 5, 19 * big, 8 * big, 0, '#3f231d');
        ell(g, cx, cy + 2, 17 * big, 7.2 * big, 0, '#5c3326');
        // 주름진 육질 기둥
        poly(g, [[cx - 11 * big, cy + 3], [cx - 9 * big, cy - 10 * big], [cx - 3 * big, cy - 15 * big],
          [cx + 4 * big, cy - 15 * big], [cx + 10 * big, cy - 9 * big], [cx + 11 * big, cy + 3]], '#6b3b2a');
        poly(g, [[cx - 7 * big, cy + 1], [cx - 6 * big, cy - 9 * big], [cx - 1 * big, cy - 13 * big],
          [cx + 4 * big, cy - 12 * big], [cx + 7 * big, cy - 7 * big], [cx + 7 * big, cy + 1]], '#8a5236');
        poly(g, [[cx - 4 * big, cy - 1], [cx - 3 * big, cy - 8 * big], [cx + 1 * big, cy - 11 * big],
          [cx + 4 * big, cy - 8 * big], [cx + 4 * big, cy - 1]], '#a96b45');
        // 주름
        for (let i = -2; i <= 2; i++) {
          curve(g, [[cx + i * 4 * big, cy - 12 * big], [cx + i * 4.6 * big, cy - 5 * big], [cx + i * 4 * big, cy + 2]], 'rgba(58,28,18,0.5)', 1.2);
        }
        // 갑각 뿔 테두리
        const n = type === 2 ? 11 : type === 1 ? 9 : 8;
        for (let i = 0; i < n; i++) {
          const a = -Math.PI * 0.92 + i * (Math.PI * 1.84 / (n - 1));
          const bx = cx + Math.cos(a) * 15 * big, by = cy - 4 + Math.sin(a) * 7.4 * big;
          const ex = cx + Math.cos(a) * 22 * big, ey = cy - 8 + Math.sin(a) * 12 * big;
          poly(g, [[bx - 2.4, by], [ex, ey], [bx + 2.4, by]], i % 2 ? '#d6c8a8' : '#b0a184');
          poly(g, [[bx - 1.2, by], [ex, ey], [bx + 0.6, by]], '#f0e6cf');
        }
        // 중앙 구멍(아가리)
        const mawR = type === 2 ? 7.4 : type === 1 ? 6.4 : 5.6;
        ell(g, cx, cy - 8 * big, mawR * 1.15, mawR * 0.62, 0, '#1c0616');
        ell(g, cx, cy - 8 * big, mawR * 0.92, mawR * 0.48, 0, type === 2 ? '#7a1f6e' : '#5d1856');
        ell(g, cx, cy - 8 * big, mawR * 0.6, mawR * 0.3, 0, type === 2 ? '#e26bd0' : type === 1 ? '#c050b0' : '#9b3a92');
        ell(g, cx, cy - 8 * big, mawR * 0.28, mawR * 0.14, 0, '#ffd9ff');
        glow(g, cx, cy - 8 * big, mawR * 2.4, 'rgba(230,110,220,0.35)');
        // 이빨
        for (let i = 0; i < 9; i++) {
          const a = i / 9 * TAU;
          const px = cx + Math.cos(a) * mawR * 0.95, py = cy - 8 * big + Math.sin(a) * mawR * 0.52;
          poly(g, [[px - 1.4, py], [px, py + (Math.sin(a) > 0 ? -2.4 : 2.4)], [px + 1.4, py]], '#efe4c8');
        }
        if (type === 2) {      // 킹 성큰 왕관
          for (let i = -3; i <= 3; i++) {
            const bx = cx + i * 5.4;
            poly(g, [[bx - 2, cy - 16], [bx, cy - 26 + Math.abs(i) * 1.4], [bx + 2, cy - 16]], '#e8c96a');
            poly(g, [[bx - 1, cy - 16], [bx, cy - 24 + Math.abs(i) * 1.4], [bx + 0.8, cy - 16]], '#fff0b8');
          }
        }
      } else if (type === 3) {                    // 포토 캐논
        // 황금 3각 받침
        ell(g, cx, cy + 12, 21, 8, 0, 'rgba(0,0,0,0.4)');
        for (let i = 0; i < 3; i++) {
          const a = -Math.PI / 2 + i * TAU / 3;
          const bx = cx + Math.cos(a) * 13, by = cy + 10 + Math.sin(a) * 6;
          poly(g, [[cx + Math.cos(a) * 5, cy + 6], [bx - 3, by], [bx + 3, by], [cx + Math.cos(a) * 8, cy + 6]], '#8a6f2a');
          poly(g, [[cx + Math.cos(a) * 6, cy + 5], [bx - 1.4, by - 1], [bx + 1.4, by - 1]], '#e8c96a');
        }
        // 받침 링
        ell(g, cx, cy + 8, 15, 6.6, 0, '#6b551f');
        ell(g, cx, cy + 6.5, 14, 6, 0, '#a9873a');
        ell(g, cx, cy + 5.5, 12, 5, 0, '#e0bf62');
        ell(g, cx, cy + 5, 9.6, 4, 0, '#8f7429');
        // 황금 기둥
        poly(g, [[cx - 5, cy + 4], [cx - 3, cy - 6], [cx + 3, cy - 6], [cx + 5, cy + 4]], '#c9a94e');
        poly(g, [[cx - 3, cy + 3], [cx - 1.6, cy - 5], [cx + 1.6, cy - 5], [cx + 3, cy + 3]], '#f0dc9a');
        // 상단 링 + 프롱
        ell(g, cx, cy - 7, 9.6, 4.6, 0, '#8a6f2a');
        ell(g, cx, cy - 8, 9, 4.2, 0, '#e8c96a');
        ell(g, cx, cy - 8, 6.6, 3, 0, '#5c4a18');
        for (const s of [-1, 1]) {
          poly(g, [[cx + s * 7, cy - 9], [cx + s * 12, cy - 14], [cx + s * 9, cy - 7]], '#d8bd66');
        }
      } else if (type === 4) {                    // 시즈 탱크 (시즈 모드)
        ell(g, cx, cy + 12, 22, 8, 0, 'rgba(0,0,0,0.42)');
        // 전개 다리 4개
        for (const s of [-1, 1]) {
          for (const off of [-7, 7]) {
            const bx = cx + off, by = cy + 8;
            curve(g, [[bx, by], [bx + s * 8, by + 4], [bx + s * 11, by + 9]], '#3b4750', 3.4);
            curve(g, [[bx, by], [bx + s * 8, by + 4], [bx + s * 11, by + 9]], '#6c7d88', 1.5);
            poly(g, [[bx + s * 8, by + 8], [bx + s * 14, by + 8], [bx + s * 13, by + 11], [bx + s * 9, by + 11]], '#2b343b');
          }
        }
        // 차체
        poly(g, [[cx - 17, cy + 6], [cx - 15, cy - 3], [cx + 15, cy - 3], [cx + 17, cy + 6],
          [cx + 12, cy + 9], [cx - 12, cy + 9]], '#39444d');
        poly(g, [[cx - 15, cy + 2], [cx - 13, cy - 6], [cx + 13, cy - 6], [cx + 15, cy + 2],
          [cx + 10, cy + 5], [cx - 10, cy + 5]], '#54636e');
        poly(g, [[cx - 11, cy - 1], [cx - 9, cy - 7], [cx + 9, cy - 7], [cx + 11, cy - 1], [cx + 6, cy + 1], [cx - 6, cy + 1]], '#6f8090');
        // 장갑 판
        for (let i = 0; i < 4; i++) line(g, cx - 10 + i * 6, cy - 6, cx - 10 + i * 6, cy + 4, 'rgba(20,26,30,0.6)', 1);
        // 해치 / 배기
        ell(g, cx - 10, cy + 6, 3.2, 1.8, 0, '#1d2429');
        ell(g, cx + 10, cy + 6, 3.2, 1.8, 0, '#1d2429');
        // 궤도 흔적
        poly(g, [[cx - 17, cy + 6], [cx - 19, cy + 8], [cx - 19, cy + 10], [cx - 13, cy + 10]], '#2b343b');
      } else if (type === 5) {                    // 러커
        creepPatch(g, cx, cy + 8, 27, 14, 9007);
        ell(g, cx, cy + 6, 18, 8, 0, '#1d1424');
        ell(g, cx, cy + 3, 16, 7, 0, '#3f2c4a');
        // 등껍질
        ell(g, cx, cy - 1, 14, 8.4, 0, '#5a3f68');
        ell(g, cx - 1, cy - 3, 11, 6.2, 0, '#755487');
        // 등 가시 다발
        for (let i = -4; i <= 4; i++) {
          const bx = cx + i * 3.1;
          poly(g, [[bx - 1.8, cy - 2], [bx, cy - 12 - Math.abs(i) * 0.7], [bx + 1.8, cy - 2]], i % 2 ? '#c0a4d8' : '#8a6ba0');
          poly(g, [[bx - 0.8, cy - 3], [bx, cy - 10 - Math.abs(i) * 0.7], [bx + 0.8, cy - 3]], '#e8dcf2');
        }
        // 다리
        for (let i = -2; i <= 2; i++) curve(g, [[cx + i * 5, cy + 5], [cx + i * 7, cy + 9], [cx + i * 8, cy + 11]], '#2a1e33', 1.8);
        // 배 밑 발광
        glow(g, cx, cy + 4, 10, 'rgba(190,140,230,0.35)');
        ell(g, cx, cy + 4, 4.4, 1.8, 0, '#d0a8e8');
      } else if (type === 6) {                    // 탐지탑 (레이더 돔 + 회전 안테나)
        ell(g, cx, cy + 12, 20, 8, 0, 'rgba(0,0,0,0.4)');
        // 금속 받침 3각
        for (let i = 0; i < 3; i++) {
          const a = -Math.PI / 2 + i * TAU / 3;
          poly(g, [[cx + Math.cos(a) * 4, cy + 6], [cx + Math.cos(a) * 15, cy + 11 + Math.sin(a) * 5],
            [cx + Math.cos(a) * 17, cy + 13 + Math.sin(a) * 5]], '#3a4a5c');
        }
        ell(g, cx, cy + 10, 15, 6, 0, '#1e2a36');
        ell(g, cx, cy + 8, 13.5, 5.4, 0, '#3f556b');
        // 기둥
        poly(g, [[cx - 4, cy + 8], [cx - 3, cy - 2], [cx + 3, cy - 2], [cx + 4, cy + 8]], '#55708a');
        poly(g, [[cx - 2, cy + 7], [cx - 1.4, cy - 2], [cx + 1.4, cy - 2], [cx + 2, cy + 7]], '#8fb4d2');
        // 레이더 접시(돔)
        ell(g, cx, cy - 9, 14, 8.4, 0, '#28415a');
        ell(g, cx, cy - 10, 12.4, 7.2, 0, '#4f7fa3');
        ell(g, cx, cy - 11, 10, 5.4, 0, '#9fd3f2');
        ell(g, cx, cy - 12, 6.4, 3.2, 0, '#dff6ff');
        // 안테나 + 발광
        line(g, cx, cy - 16, cx, cy - 27, '#b8d6e8', 1.8);
        ell(g, cx, cy - 28, 2.4, 2.4, 0, '#ff5a4a');
        glow(g, cx, cy - 28, 7, 'rgba(255,90,60,0.7)');
        glow(g, cx, cy - 10, 15, 'rgba(110,200,255,0.35)');
        // 측면 스캐너 그릴
        for (const sx2 of [-1, 1]) {
          poly(g, [[cx + sx2 * 11, cy - 2], [cx + sx2 * 17, cy - 6], [cx + sx2 * 17, cy + 2], [cx + sx2 * 11, cy + 4]], '#31455a');
        }
      }
    });
  }

  function drawTower(ctx, type, x, y, time, st) {
    const spr = towerSprite(type);
    const fireAge = st && st.fa != null ? time - st.fa : 99;
    const aim = st && st.aim != null ? st.aim : -Math.PI / 2;
    const dw = spr.width * 1.25, dh = spr.height * 1.25;
    // 성큰: 촉수를 먼저(아래) 그린다
    if (type <= 2) drawTentacles(ctx, x, y, time, type, aim, fireAge);
    if (type === 5) drawLurkerSpines(ctx, x, y, time, aim, fireAge);
    if (type === 3) {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const gg = rgrad(ctx, x, y - 8, 1, 22, [[0, 'rgba(120,220,255,0.22)'], [1, 'rgba(40,120,220,0)']]);
      ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(x, y - 8, 22, 0, TAU); ctx.fill();
      ctx.restore();
    }
    if (type === 6) {
      // 탐지탑: 회전하는 스캔 링
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const a0 = (time * 1.4) % TAU;
      for (let i = 0; i < 2; i++) {
        const a = a0 + i * Math.PI;
        const sweep = rgrad(ctx, x + Math.cos(a) * 10, y - 10 + Math.sin(a) * 6, 1, 26,
          [[0, 'rgba(120,220,255,0.30)'], [1, 'rgba(40,120,220,0)']]);
        ctx.fillStyle = sweep; ctx.beginPath(); ctx.arc(x, y - 10, 26, 0, TAU); ctx.fill();
      }
      ctx.strokeStyle = 'rgba(110,210,255,0.45)'; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(x, y - 8, 15 + Math.sin(time * 2.4) * 1.5, 0, TAU); ctx.stroke();
      ctx.restore();
    }
    ctx.save();
    ctx.globalAlpha = 0.42;
    ctx.fillStyle = '#000';
    ctx.beginPath(); ctx.ellipse(x + 2, y + 10, 17, 6.5, 0, 0, TAU); ctx.fill();
    ctx.restore();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(spr, Math.round(x - dw / 2), Math.round(y - dh * 0.66), dw, dh);

    if (type === 3) drawCannonHead(ctx, x, y, time, aim, fireAge);
    else if (type === 4) drawTankHead(ctx, x, y, time, aim, fireAge);
  }

  function drawTentacles(ctx, x, y, time, type, aim, fireAge) {
    const n = type === 2 ? 9 : type === 1 ? 8 : 7;
    const big = type === 2 ? 1.2 : type === 1 ? 1.1 : 1;
    const glowCol = type === 2 ? '#ffc0ff' : type === 1 ? '#e0a8ff' : '#c98cf0';
    const mid = type === 2 ? '#8a3f9a' : '#6e3a78';
    const dark = type === 2 ? '#4a1f4e' : '#3d203f';
    const pulse = 0.10 + Math.sin(time * 2.1 + x) * 0.04;
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const gg = rgrad(ctx, x, y + 2, 2, 26 * big, [[0, `rgba(170,80,190,${pulse + 0.12})`], [1, 'rgba(80,30,90,0)']]);
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(x, y + 2, 26 * big, 0, TAU); ctx.fill();
    ctx.restore();
    for (let i = 0; i < n; i++) {
      const base = i / n * TAU + 0.35;
      let ang = base + Math.sin(time * 1.3 + i * 1.7) * 0.18;
      let len = (10 + Math.sin(time * 2 + i * 1.3) * 2) * big;
      let curveAmt = Math.sin(time * 1.7 + i) * 3.4;
      let w0 = 4.6 * big, w1 = 1.3;
      let striking = false;
      if (fireAge < 0.42) {
        const t = fireAge / 0.42;
        const near = Math.abs(((base - aim + Math.PI * 3) % TAU) - Math.PI);
        if (near < 1.35) {
          const k = t < 0.28 ? t / 0.28 : t < 0.6 ? 1 : 1 - (t - 0.6) / 0.4;
          ang = ang + (aim - ang) * 0.9;
          len = len + (34 * big - len) * k;
          curveAmt *= 0.2;
          w0 = 6.4 * big; w1 = 1.7;
          striking = true;
        }
      }
      const bx = x + Math.cos(base) * 9 * big;
      const by = y + 2 + Math.sin(base) * 5.6 * big;
      const mx = bx + Math.cos(ang) * len * 0.55 - Math.sin(ang) * curveAmt;
      const my = by + Math.sin(ang) * len * 0.55 + Math.cos(ang) * curveAmt;
      const ex = bx + Math.cos(ang) * len, ey = by + Math.sin(ang) * len;
      ctx.globalAlpha = 0.5;
      taperLine(ctx, bx, by, mx, my + 1.6, ex, ey + 1.6, w0 * 1.2, w1, '#120a14');
      ctx.globalAlpha = 1;
      taperLine(ctx, bx, by, mx, my, ex, ey, w0, w1, dark);
      taperLine(ctx, bx, by - 0.6, mx, my - 0.6, ex, ey, w0 * 0.6, w1 * 0.85, mid);
      // 가시 끝
      poly(ctx, [[ex + Math.cos(ang) * 4, ey + Math.sin(ang) * 4],
        [ex + Math.cos(ang + 2.2) * 2.2, ey + Math.sin(ang + 2.2) * 2.2],
        [ex + Math.cos(ang - 2.2) * 2.2, ey + Math.sin(ang - 2.2) * 2.2]], striking ? '#ffe0ff' : '#d8a8f0');
      ctx.fillStyle = striking ? '#fff0ff' : glowCol;
      ctx.beginPath(); ctx.arc(ex, ey, striking ? 2.2 : 1.4, 0, TAU); ctx.fill();
    }
    if (fireAge < 0.32) {
      const a = 1 - fireAge / 0.32;
      const hx = x + Math.cos(aim) * 38, hy = y + 2 + Math.sin(aim) * 38;
      ctx.globalAlpha = a * 0.9;
      ctx.fillStyle = '#ffd6ff';
      ctx.beginPath(); ctx.arc(hx, hy, 3 + (1 - a) * 9, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(255,200,255,0.7)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(hx, hy, 8 + (1 - a) * 12, 0, TAU); ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }

  function drawCannonHead(ctx, x, y, time, aim, fireAge) {
    ctx.save();
    ctx.translate(x, y - 12);
    // 부유하는 플라즈마 구체
    const chg = Math.min(1, Math.max(0, 1 - fireAge / 0.42));
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const gg = rgrad(ctx, 0, 0, 1, 13 + chg * 5, [[0, 'rgba(190,245,255,0.95)'], [0.4, 'rgba(90,190,255,0.55)'], [1, 'rgba(40,110,220,0)']]);
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(0, 0, 13 + chg * 5, 0, TAU); ctx.fill();
    ctx.restore();
    ell(ctx, 0, 0, 4.6, 4.6, 0, '#cdf6ff');
    ell(ctx, -1, -1, 2.6, 2.6, 0, '#ffffff');
    // 링 회전
    ctx.strokeStyle = 'rgba(180,240,255,0.85)'; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.ellipse(0, 0, 7.4, 3.2, Math.sin(time * 1.4) * 0.5, 0, TAU); ctx.stroke();
    ctx.strokeStyle = 'rgba(120,200,255,0.6)'; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.ellipse(0, 0, 3.2, 7.4, Math.cos(time * 1.1) * 0.5, 0, TAU); ctx.stroke();
    ctx.restore();
    if (fireAge < 0.14) {
      const a = 1 - fireAge / 0.14;
      ctx.save();
      ctx.globalAlpha = a;
      ctx.strokeStyle = '#bff2ff'; ctx.lineWidth = 2.4; ctx.lineCap = 'round';
      line(ctx, x + Math.cos(aim) * 8, y - 12 + Math.sin(aim) * 8,
        x + Math.cos(aim) * 26, y - 12 + Math.sin(aim) * 26, '#cdf6ff', 2.4);
      ctx.restore();
    }
  }

  function drawTankHead(ctx, x, y, time, aim, fireAge) {
    const recoil = fireAge < 0.3 ? (1 - fireAge / 0.3) * 7 : 0;
    ctx.save();
    ctx.translate(x, y - 8);
    ctx.rotate(aim);
    // 포탑
    ell(ctx, 0, 0, 8, 7, 0, '#39444d');
    ell(ctx, 0, -1, 6.6, 5.6, 0, '#67757f');
    poly(ctx, [[2, -3], [10, -4], [10, 4], [2, 3]], '#4e5b66');
    // 포신
    poly(ctx, [[5 - recoil, -2.4], [24 - recoil, -1.8], [24 - recoil, 1.8], [5 - recoil, 2.4]], '#8b99a4');
    poly(ctx, [[5 - recoil, -1.2], [24 - recoil, -0.9], [24 - recoil, 0.3], [5 - recoil, 0.4]], '#c3d2de');
    // 포구 제동기
    poly(ctx, [[22 - recoil, -3.4], [27 - recoil, -3], [27 - recoil, 3], [22 - recoil, 3.4]], '#5c6b77');
    ctx.restore();
    if (fireAge < 0.16) {
      const a = 1 - fireAge / 0.16;
      ctx.save();
      ctx.globalAlpha = a;
      const bx = x + Math.cos(aim) * 26, by = y - 8 + Math.sin(aim) * 26;
      ctx.globalCompositeOperation = 'lighter';
      const grd = rgrad(ctx, bx, by, 0, 16, [[0, '#fff6d0'], [0.35, '#ffb347'], [1, 'rgba(255,120,40,0)']]);
      ctx.fillStyle = grd; ctx.beginPath(); ctx.arc(bx, by, 16, 0, TAU); ctx.fill();
      ctx.restore();
    }
  }

  function drawLurkerSpines(ctx, x, y, time, aim, fireAge) {
    const k = fireAge < 0.32 ? (1 - fireAge / 0.32) : 0;
    ctx.save();
    ctx.translate(x, y - 2);
    for (let i = -3; i <= 3; i++) {
      const a = aim + i * 0.09;
      const len = 11 + k * 20;
      ctx.strokeStyle = k > 0.4 ? '#f0d8ff' : 'rgba(168,136,192,0.75)';
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(a) * len, Math.sin(a) * len); ctx.stroke();
      poly(ctx, [[Math.cos(a) * len, Math.sin(a) * len],
        [Math.cos(a + 0.25) * (len + 4), Math.sin(a + 0.25) * (len + 4)],
        [Math.cos(a - 0.25) * (len + 4), Math.sin(a - 0.25) * (len + 4)]], k > 0.4 ? '#fff0ff' : '#c8a8e0');
    }
    ctx.restore();
  }

  // =====================================================================
  // 출구 기지(넥서스/수정탑) + 스폰 포털 + 크립 맥동
  // =====================================================================
  function drawBase(ctx, x, y, time, ratio) {
    ctx.save();
    const pulse = 0.55 + Math.sin(time * 2.2) * 0.12;
    // 크립 바닥
    const grd = rgrad(ctx, x, y + 8, 2, 46,
      [[0, `rgba(120,50,120,${0.34 * pulse + 0.18})`], [0.6, 'rgba(70,28,72,0.22)'], [1, 'rgba(40,16,44,0)']]);
    ctx.fillStyle = grd; ctx.beginPath(); ctx.arc(x, y + 8, 46, 0, TAU); ctx.fill();
    // 넥서스 받침(황금 링)
    ell(ctx, x, y + 14, 24, 10, 0, '#231829');
    ell(ctx, x, y + 12, 22, 9, 0, '#4a3050');
    ell(ctx, x, y + 11, 19, 7.6, 0, '#8a6f2a');
    ell(ctx, x, y + 10.5, 17, 6.6, 0, '#d8b45c');
    ell(ctx, x, y + 10, 13, 4.8, 0, '#6e5518');
    // 수정탑 지지 기둥
    for (const s of [-1, 1]) {
      poly(ctx, [[x + s * 14, y + 10], [x + s * 18, y - 2], [x + s * 22, y + 8]], '#3a2c3c');
      poly(ctx, [[x + s * 15, y + 9], [x + s * 18, y + 1], [x + s * 20, y + 8]], '#7a5f80');
    }
    // 수정 본체
    const h = 30 * (0.45 + 0.55 * ratio);
    const cg = vgrad(ctx, y - h, y + 10, [[0, '#f2ffff'], [0.35, '#9fe4ff'], [0.75, '#2f86e0'], [1, '#12408f']], x);
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = rgrad(ctx, x, y - 4, 2, 40 * (0.6 + ratio * 0.5),
      [[0, `rgba(150,220,255,${0.5 * pulse + 0.2})`], [1, 'rgba(30,90,200,0)']]);
    ctx.beginPath(); ctx.arc(x, y - 4, 40 * (0.6 + ratio * 0.5), 0, TAU); ctx.fill();
    ctx.restore();
    ctx.beginPath();
    ctx.moveTo(x, y - h);
    ctx.lineTo(x + 11, y - h * 0.42);
    ctx.lineTo(x + 7, y + 6);
    ctx.lineTo(x - 7, y + 6);
    ctx.lineTo(x - 11, y - h * 0.42);
    ctx.closePath();
    ctx.fillStyle = cg; ctx.fill();
    ctx.strokeStyle = 'rgba(220,250,255,0.85)'; ctx.lineWidth = 1.2; ctx.stroke();
    // 수정 면
    poly(ctx, [[x, y - h], [x + 4, y - h * 0.45], [x + 2, y + 4], [x - 1, y - h * 0.1]], 'rgba(255,255,255,0.5)');
    // 라이프 감소 균열
    if (ratio < 0.7) {
      ctx.strokeStyle = 'rgba(30,10,50,0.85)'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(x - 2, y - h * 0.8); ctx.lineTo(x + 2, y - h * 0.45);
      ctx.lineTo(x - 1.5, y - 4); ctx.lineTo(x + 1, y + 4); ctx.stroke();
    }
    if (ratio < 0.35) {
      ctx.strokeStyle = 'rgba(30,10,50,0.7)'; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(x + 4, y - h * 0.55); ctx.lineTo(x + 1, y - h * 0.2); ctx.stroke();
    }
    ctx.restore();
  }

  function drawSpawnPortal(ctx, x, y, time) {
    const pulse = 0.6 + Math.sin(time * 2.4) * 0.2;
    ctx.save();
    const g = rgrad(ctx, x, y, 2, 38,
      [[0, `rgba(190,90,220,${0.5 * pulse})`], [0.5, 'rgba(90,30,110,0.3)'], [1, 'rgba(40,10,50,0)']]);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 38, 0, TAU); ctx.fill();
    // 둥지 테두리(갑각)
    ell(ctx, x, y, 17, 12, 0, '#1d1020');
    ell(ctx, x, y - 1, 15.5, 10.5, 0, '#3b1f42');
    ell(ctx, x, y - 1, 13.5, 9, 0, '#12070f');
    // 소용돌이
    for (let i = 0; i < 3; i++) {
      const r = 4 + i * 3.4 + Math.sin(time * 2 + i) * 1.2;
      ctx.strokeStyle = `rgba(210,130,240,${0.5 - i * 0.12})`; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.ellipse(x, y - 1, r, r * 0.66, time * 0.4 + i, 0, TAU); ctx.stroke();
    }
    // 갑각 뿔
    for (let i = 0; i < 8; i++) {
      const a = i / 8 * TAU;
      const bx = x + Math.cos(a) * 15, by = y - 1 + Math.sin(a) * 10;
      poly(ctx, [[bx - 2, by], [x + Math.cos(a) * 21, y - 3 + Math.sin(a) * 15], [bx + 2, by]], '#8a6f7e');
    }
    for (let i = 0; i < 5; i++) {
      const a = i / 5 * TAU + time * 0.7;
      ctx.fillStyle = 'rgba(220,150,255,0.6)';
      ctx.beginPath(); ctx.arc(x + Math.cos(a) * 12, y - 1 + Math.sin(a) * 8, 1.5, 0, TAU); ctx.fill();
    }
    ctx.restore();
  }

  function drawCreepPulse(ctx, time) {
    const spots = [[1.5, 2.5, 140], [22, 14.5, 120]];
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    for (const [cx, cy, r] of spots) {
      const p = 0.028 + Math.sin(time * 1.6 + cx) * 0.012;
      const grd = rgrad(ctx, cx * 32, cy * 32, r * 0.15, r, [[0, `rgba(140,60,150,${p})`], [1, 'rgba(60,20,70,0)']]);
      ctx.fillStyle = grd; ctx.beginPath(); ctx.arc(cx * 32, cy * 32, r, 0, TAU); ctx.fill();
    }
    ctx.restore();
  }

  // =====================================================================
  // 사망 연출 (종족별)
  // =====================================================================
  function deathDraw(ctx, ti, x, y, k, dirX) {
    const T = MTYPES[ti], M = MSPR[T];
    const race = M.race;
    const w = M.pw * PIX, h = M.ph * PIX;
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    if (race === 'zerg') {
      // 체액/수축 소멸
      const sc = 1 - k * 0.35;
      ctx.globalAlpha = Math.max(0, 1 - k * 1.15);
      const spr = unitSprite(ti, 1);
      blit(ctx, spr, x, y + k * 4, w * sc, h * sc, dirX < 0);
      ctx.globalAlpha = 1;
      // 보라/초록 체액
      for (let i = 0; i < 7; i++) {
        const a = i * 0.9 + k * 2, r = 4 + k * 16 + (i % 3) * 3;
        ctx.globalAlpha = (1 - k) * 0.8;
        ctx.fillStyle = i % 2 ? 'rgba(150,60,170,0.9)' : 'rgba(120,200,90,0.75)';
        ctx.beginPath();
        ctx.ellipse(x + Math.cos(a) * r, y - h * 0.35 + Math.sin(a) * r * 0.5, 2 + (1 - k) * 2.4, 1.6, a, 0, TAU);
        ctx.fill();
      }
    } else if (race === 'protoss') {
      // 푸른 플라즈마 섬광 + 소멸
      ctx.globalAlpha = Math.max(0, 1 - k * 1.4);
      const spr = unitSprite(ti, 1);
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      blit(ctx, spr, x, y - k * 6, w * (1 - k * 0.2), h * (1 - k * 0.2), dirX < 0);
      ctx.restore();
      ctx.globalAlpha = 1;
      if (k < 0.6) {
        const a = 1 - k / 0.6;
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        const g = rgrad(ctx, x, y - h * 0.4, 0, 8 + k * 30,
          [[0, `rgba(230,250,255,${a})`], [0.4, `rgba(110,200,255,${a * 0.7})`], [1, 'rgba(40,110,220,0)']]);
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y - h * 0.4, 8 + k * 30, 0, TAU); ctx.fill();
        ctx.strokeStyle = `rgba(180,240,255,${a * 0.8})`; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(x, y - h * 0.4, 6 + k * 26, 0, TAU); ctx.stroke();
        ctx.restore();
      }
      for (let i = 0; i < 8; i++) {
        const a = i * 0.8 + 0.4;
        ctx.globalAlpha = (1 - k) * 0.85;
        ctx.fillStyle = i % 2 ? '#bfefff' : '#7fd0ff';
        ctx.fillRect(x + Math.cos(a) * k * 20, y - h * 0.4 + Math.sin(a) * k * 14 - k * 10, 2, 2);
      }
    } else {
      // 테란/기계: 화염 + 연기 + 파편
      const spr = unitSprite(ti, 0);
      ctx.globalAlpha = Math.max(0, 1 - k * 1.6);
      blit(ctx, spr, x, y, w * (1 - k * 0.15), h * (1 - k * 0.15), dirX < 0);
      ctx.globalAlpha = 1;
      // 폭발
      if (k < 0.5) {
        const a = 1 - k / 0.5;
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        const r = 6 + k * 26;
        const g = rgrad(ctx, x, y - h * 0.4, 0, r,
          [[0, `rgba(255,250,220,${a})`], [0.35, `rgba(255,170,70,${a * 0.9})`], [1, 'rgba(180,50,10,0)']]);
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y - h * 0.4, r, 0, TAU); ctx.fill();
        ctx.restore();
      }
      // 연기
      for (let i = 0; i < 5; i++) {
        const a = i * 1.3;
        ctx.globalAlpha = Math.max(0, (1 - k) * 0.5);
        ctx.fillStyle = '#4a4a4a';
        ctx.beginPath();
        ctx.arc(x + Math.cos(a) * k * 10, y - h * 0.5 - k * 18 - (i % 2) * 4, 3 + k * 7, 0, TAU);
        ctx.fill();
      }
      // 파편
      for (let i = 0; i < 6; i++) {
        const a = i * 1.1 + 0.5, d = k * 22;
        ctx.globalAlpha = Math.max(0, 1 - k * 1.2);
        ctx.fillStyle = i % 2 ? '#c8d0d8' : '#7c8a96';
        ctx.save();
        ctx.translate(x + Math.cos(a) * d, y - h * 0.35 + Math.sin(a) * d * 0.7 + k * k * 14);
        ctx.rotate(a + k * 4);
        ctx.fillRect(-1.6, -1, 3.2, 2);
        ctx.restore();
      }
    }
    ctx.restore();
  }

  // =====================================================================
  // 콘솔 와이어프레임 / 커맨드 아이콘
  // =====================================================================
  const TOWER_NAMES = ['성큰 콜로니', '강화 성큰', '킹 성큰', '포토 캐논', '시즈 탱크', '러커'];

  function drawWire(ctx, w, h, type, time) {
    ctx.clearRect(0, 0, w, h);
    ctx.save();
    ctx.translate(w / 2, h / 2 + 6);
    const s = Math.min(w, h) / 74;
    ctx.scale(s, s);
    ctx.strokeStyle = '#57f0b0';
    ctx.lineWidth = 1.3;
    ctx.shadowColor = 'rgba(70,240,170,0.85)';
    ctx.shadowBlur = 6;
    ctx.fillStyle = 'rgba(30,120,90,0.14)';
    if (type < 0) {
      // 선택 없음: 출구 수정 와이어
      ctx.beginPath();
      ctx.moveTo(0, -26); ctx.lineTo(11, -6); ctx.lineTo(5, 12); ctx.lineTo(-5, 12); ctx.lineTo(-11, -6);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, -26); ctx.lineTo(0, 12); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, 16, 16, 5, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, 16, 11, 3.4, 0, 0, TAU); ctx.stroke();
      ctx.restore();
      return;
    }
    if (type <= 2) {
      ctx.beginPath(); ctx.ellipse(0, 6, 26, 12, 0, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, 0, 18, 9, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, -3, 9, 5, 0, 0, TAU); ctx.stroke();
      for (let i = 0; i < 5; i++) {
        const a = -2.6 + i * 0.55 + Math.sin(time + i) * 0.08;
        ctx.beginPath(); ctx.moveTo(0, -3);
        ctx.quadraticCurveTo(Math.cos(a) * 16, Math.sin(a) * 16 - 6, Math.cos(a) * 28, Math.sin(a) * 28);
        ctx.stroke();
      }
      for (let i = 0; i < 6; i++) {
        const a = -2.7 + i * 0.5;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 20, 4 + Math.sin(a) * 9);
        ctx.lineTo(Math.cos(a) * 28, -4 + Math.sin(a) * 15);
        ctx.stroke();
      }
    } else if (type === 3) {
      ctx.beginPath(); ctx.ellipse(0, 10, 24, 9, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -2, 12, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -2, 6, 0, TAU); ctx.stroke();
      for (let i = 0; i < 3; i++) {
        const a = -1.3 + i * 2.1;
        ctx.beginPath(); ctx.moveTo(Math.cos(a) * 8, 6 + Math.sin(a) * 4); ctx.lineTo(Math.cos(a) * 24, 14 + Math.sin(a) * 9); ctx.stroke();
      }
      ctx.beginPath(); ctx.arc(0, -2, 3, 0, TAU); ctx.stroke();
    } else if (type === 4) {
      ctx.strokeRect(-26, 4, 52, 12);
      ctx.strokeRect(-22, -6, 44, 10);
      ctx.beginPath(); ctx.arc(0, -2, 9, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(6, -2); ctx.lineTo(36, -2); ctx.stroke();
      for (let i = 0; i < 6; i++) { ctx.beginPath(); ctx.moveTo(-24 + i * 9, 6); ctx.lineTo(-24 + i * 9, 14); ctx.stroke(); }
      for (const s of [-1, 1]) {
        ctx.beginPath(); ctx.moveTo(s * 10, 10); ctx.lineTo(s * 18, 20); ctx.stroke();
      }
    } else if (type === 5) {
      ctx.beginPath(); ctx.ellipse(0, 8, 26, 11, 0, 0, TAU); ctx.stroke();
      for (let i = -4; i <= 4; i++) {
        ctx.beginPath(); ctx.moveTo(i * 6, 4); ctx.lineTo(i * 6, -14 - Math.abs(i) * 1.6); ctx.stroke();
      }
      ctx.beginPath(); ctx.ellipse(0, 4, 8, 4, 0, 0, TAU); ctx.stroke();
    } else {
      // 탐지탑 와이어프레임: 접시 안테나 + 스캔파
      ctx.beginPath(); ctx.ellipse(0, 16, 20, 7, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, -8, 18, 10, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, -10, 11, 5.5, 0, 0, TAU); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, -10); ctx.lineTo(0, -28); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -8, 24, -2.5, -1.9); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -8, 30, -2.5, -1.9); ctx.stroke();
    }
    ctx.restore();
  }

  function drawCmdIcon(canvas, kind, time) {
    const g = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, w, h);
    const grd = rgrad(g, w / 2, h * 0.4, 2, w * 0.7, [[0, 'rgba(60,90,120,0.35)'], [1, 'rgba(8,12,18,0.05)']]);
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
    if (kind >= 0 && kind <= 6) {
      const spr = towerSprite(kind);
      const s = Math.min(w / spr.width, h / spr.height) * 0.96;
      g.imageSmoothingEnabled = false;
      g.drawImage(spr, w / 2 - spr.width * s / 2, h / 2 - spr.height * s / 2 + 3, spr.width * s, spr.height * s);
      return;
    }
    g.save();
    g.translate(w / 2, h / 2);
    g.lineWidth = 2.2; g.lineCap = 'round';
    if (kind === 6) {
      g.strokeStyle = '#ff9a5a'; g.fillStyle = 'rgba(255,120,60,0.25)';
      g.beginPath(); g.moveTo(0, -12); g.lineTo(9, 8); g.lineTo(-9, 8); g.closePath(); g.fill(); g.stroke();
      g.strokeStyle = '#ffd6a8'; g.beginPath(); g.moveTo(-4, 12); g.lineTo(4, 12); g.stroke();
    } else if (kind === 7) {
      g.strokeStyle = '#7fe0ff'; g.fillStyle = 'rgba(80,200,255,0.22)';
      g.beginPath(); g.moveTo(-4, -13); g.lineTo(7, -2); g.lineTo(1, -1); g.lineTo(4, 13); g.lineTo(-8, 2); g.lineTo(-2, 1); g.closePath(); g.fill(); g.stroke();
    } else if (kind === 9) {
      g.strokeStyle = '#9dff7a'; g.fillStyle = 'rgba(90,230,120,0.22)';
      g.beginPath(); g.moveTo(0, -13); g.lineTo(10, 0); g.lineTo(4, 0); g.lineTo(4, 12); g.lineTo(-4, 12); g.lineTo(-4, 0); g.lineTo(-10, 0); g.closePath();
      g.fill(); g.stroke();
      g.strokeStyle = 'rgba(160,255,180,0.75)'; g.lineWidth = 1;
      g.beginPath(); g.moveTo(-12, 14); g.lineTo(12, 14); g.stroke();
    } else if (kind === 10) {
      g.strokeStyle = '#ffd76a'; g.fillStyle = 'rgba(255,200,80,0.22)';
      g.beginPath(); g.arc(0, 0, 11, 0, TAU); g.fill(); g.stroke();
      g.strokeStyle = '#fff0bb';
      g.font = 'bold 15px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillStyle = '#fff0bb'; g.fillText('$', 0, 1);
    } else if (kind === 8) {
      g.strokeStyle = '#ffd76a'; g.fillStyle = 'rgba(255,200,80,0.2)';
      g.save(); g.rotate(time * 0.6);
      g.beginPath(); g.rect(-9, -9, 18, 18); g.fill(); g.stroke();
      g.fillStyle = '#ffe9a3';
      g.beginPath(); g.arc(-3, -3, 1.6, 0, TAU); g.fill();
      g.beginPath(); g.arc(3, 3, 1.6, 0, TAU); g.fill();
      g.beginPath(); g.arc(3, -3, 1.6, 0, TAU); g.fill();
      g.restore();
    }
    g.restore();
  }

  function setLayout(rows) {
    if (!rows || !rows.length) return;
    const key = rows.join('/');
    if (key === layoutKey) return;
    layoutKey = key;
    buildTerrain(rows);
  }

  function init() { layoutKey = MAP.LAYOUT.join('/'); buildTerrain(MAP.LAYOUT); }

  return {
    init, setLayout, drawUnit: drawUnitBody, drawMonster, drawTower, drawBase, drawSpawnPortal: drawEntrance,
    drawEntrance, drawPath, drawAlly, drawCreepPulse,
    drawWire, drawCmdIcon, towerSprite, deathDraw, MSPR, MTYPES, TOWER_NAMES, MCOLOR,
    terrain: () => terrain, terrainMini: () => terrainMini,
    raceOf: (ti) => (MSPR[MTYPES[ti]] ? MSPR[MTYPES[ti]].race : 'zerg'),
  };
})();
