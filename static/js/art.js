/* =========================================================================
   art.js — 스타크래프트1 감성 고해상도 3D 입체 렌더링 아트
   - 픽셀화(pixify) 제거: 4x 오프스크린 슈퍼샘플 → 부드러운(고해상도) 3D 셰이딩 스프라이트
   - 구형/원통/다층 갑주 명암(방사형·선형 그라데이션, 스페큘러 하이라이트, 림 라이트)
   - 프레임 기반 위상 애니메이션(보행 다리 교차, 날갯짓, 부유·엔진 맥동, 공격 자세)
   - 스타1 애쉬월드(Ashworld): 회색 자갈 바닥(단일 전장) + 회색 절벽 암벽(벽면)
   - 발판/트랙/네온 구분 없음 — 벽이 아닌 바닥 전체가 하나의 전장이다
   ========================================================================= */
'use strict';

/* 회색 애쉬월드 오픈 전장 — sim.py LAYOUT 과 같은 배치 (76×70 대확장) 사각 소용돌이 10칸 통로.
   '#'=회색 절벽 벽면(이동·배치 불가), '.'=회색 자갈 전장 바닥(적 행군로),
   'S'=상단 통로 왼쪽 끝 입구(스폰 (0,5)), 'E'=안쪽 코어(생명 건물, 41,35)
   통로는 10칸 폭, 아군 유닛 배치·이동은 4개 코너 정사각형 섹터(10×10 = 5×5 슬롯)에만 가능
   아군 유닛 1기 = 2×2 타일(4칸) — 섹터마다 25기 자리
   평행 통로 사이 절벽 두께 20~23칸(안쪽 끝↔오른쪽 통로 23칸) — 최장 사거리 18칸도 넘어서 쏠 수 없다 */
const MAP_LAYOUT = [
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  'S...........................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '##################################################################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '.........................................E.#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '...........................................#######################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '..........########################################################..........',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................',
  '............................................................................'
];

/* 섹터 1/2/3/4 — sim.py SECTOR_ROWS 와 동일. 코너 정사각형(10×10) 4곳만 1~4, 나머지 통로·벽=0
   1섹터 오른쪽 위 (66..75, 0..9) · 2섹터 왼쪽 아래 (0..9, 60..69) · 3섹터 왼쪽 안쪽 (0..9, 30..39) · 4섹터 코어 앞 (30..39, 30..39) */
const MAP_SECTOR_ROWS = [
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000001111111111',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '3333333333000000000000000000004444444444000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '0000000000000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000',
  '2222222222000000000000000000000000000000000000000000000000000000000000000000'
];
const MAP_SECTOR = MAP_SECTOR_ROWS.map(r => r.split('').map(Number));

/* 코너 정사각형 패드 번호·표식 앵커 (월드 px) — 각 10×10 정사각형의 중심 */
const MAP_SECTOR_LABELS = [
  { n: 1, num: '1', text: 'SECTOR 1', x: 71.0 * 32, y: 5.0 * 32, rot: 0 },
  { n: 2, num: '2', text: 'SECTOR 2', x: 5.0 * 32, y: 65.0 * 32, rot: 0 },
  { n: 3, num: '3', text: 'SECTOR 3', x: 5.0 * 32, y: 35.0 * 32, rot: 0 },
  { n: 4, num: '4', text: 'SECTOR 4', x: 35.0 * 32, y: 35.0 * 32, rot: 0 },
];

const MAP = (() => {
  const TILE = 32, GX = 76, GY = 70, ZW = GX * TILE, ZH = GY * TILE;
  const SPAWN = [0, 5], EXIT = [41, 35];
  // 5.0 3구역 — 하나의 세계(104×70 타일)에 세 구역을 배치한다.
  //   ⚔️ battle  (0,0)   76×70 : 방어 전투 구역 (76×70 대확장 사각 소용돌이 · 10칸 통로 · 10×10 코너 섹터)
  //   💠 select  (80,0)  24×24 : 별도 중앙 영역 — 전체 맵 사진의 1|2 / 3|4 비콘 선택 블록 (전장 오른쪽)
  //   🏛️ upgrade (80,28) 12×12 : 업그레이드 건물 4동 (선택 구역 아래쪽)
  const ZONES = {
    battle:  { x: 0,  y: 0,  w: 76, h: 70, label: '⚔️ 방어 전장' },
    select:  { x: 80, y: 0,  w: 24, h: 24, label: '💠 유닛 선택' },
    upgrade: { x: 80, y: 28, w: 12, h: 12, label: '🏛️ 업그레이드' },
  };
  const WGX = 104, WGY = 70, WZW = WGX * TILE, WZH = WGY * TILE;
  return { TILE, GX, GY, ZW, ZH, SPAWN, EXIT, LAYOUT: MAP_LAYOUT, SECTOR: MAP_SECTOR, SECTOR_LABELS: MAP_SECTOR_LABELS,
           ZONES, WGX, WGY, WZW, WZH };
})();

/* 💠 유닛 선택 구역(select) — 전체 맵 사진의 1|2 / 3|4 블록.
   패드 1개(11×11 타일) = 한 구역. 패드 안에 파란 비콘 4개(세트 4종)가 2×2로 놓이고,
   비콘마다 그 세트의 유닛 5기가 둘러선다. */
const SELECT_PADS = { 1: { x: 1, y: 1 }, 2: { x: 12, y: 1 }, 3: { x: 1, y: 12 }, 4: { x: 12, y: 12 } };
const SELECT_CELLS = [[2.75, 2.75], [8.25, 2.75], [2.75, 8.25], [8.25, 8.25]];   // 패드 기준 비콘 중심(타일)
const SELECT_CELL_R = 2.35;   // 비콘 클릭 반경(타일)

/* 🏛️ 업그레이드 건물 4동 중심 (세계 타일 좌표) — 2×2 클러스터, 스폰 바로 아래 왼쪽 별도 공간 */
const UPGRADE_BLDS = [[83, 31], [89, 31], [83, 37], [89, 37]];
function selectPadOrigin(sec) { const p = SELECT_PADS[sec] || SELECT_PADS[1]; return { x: MAP.ZONES.select.x + p.x, y: MAP.ZONES.select.y + p.y }; }
function beaconPos(sec, set) {
  const o = selectPadOrigin(sec), c = SELECT_CELLS[set] || SELECT_CELLS[0];
  return { x: (o.x + c[0]) * MAP.TILE, y: (o.y + c[1]) * MAP.TILE };
}
function bldPos(i) { const p = UPGRADE_BLDS[i] || UPGRADE_BLDS[0]; return { x: p[0] * MAP.TILE + 16, y: p[1] * MAP.TILE + 16 }; }

/* 3구역 세계 레이아웃(104×70) — 전투 구역은 서버 LAYOUT(76×70)을 그대로 쓰고 나머지 두 구역은 클라이언트가 만든다.
   ' ' = 구역 바깥(우주 배경) / '.' 바닥 / '#' 절벽 벽 / 'S' 입구 / 'E' 코어 */
function buildWorldLayout(battleRows) {
  const gy = MAP.GY, gx = MAP.GX;
  const ok = battleRows && battleRows.length === gy && String(battleRows[0]).length === gx;
  const src = ok ? battleRows : MAP_LAYOUT;
  const rows = [];
  for (let y = 0; y < MAP.WGY; y++) {
    const row = new Array(MAP.WGX).fill(' ');
    if (y < gy) for (let x = 0; x < gx; x++) row[x] = (src[y] || MAP_LAYOUT[y])[x] || '#';
    const U = MAP.ZONES.upgrade;
    if (y >= U.y && y < U.y + U.h) {
      const ly = y - U.y;
      for (let lx = 0; lx < U.w; lx++) row[U.x + lx] = (lx === 0 || lx === U.w - 1 || ly === 0 || ly === U.h - 1) ? '#' : '.';
    }
    const S = MAP.ZONES.select;
    if (y >= S.y && y < S.y + S.h) {
      const ly = y - S.y;
      for (let lx = 0; lx < S.w; lx++) row[S.x + lx] = (lx === 0 || lx === S.w - 1 || ly === 0 || ly === S.h - 1) ? '#' : '.';
    }
    rows.push(row.join(''));
  }
  return rows;
}
const WORLD_LAYOUT = buildWorldLayout(MAP_LAYOUT);

/* 유닛 순서는 서버 sim.py 의 MONSTERS 키 순서와 반드시 같아야 한다(ti 인덱스).
   w/h = 그리기 좌표계, pw/ph = 화면 스프라이트 크기(기존 스타1 비율 유지) */
const MTYPES = ['zergling', 'marine', 'zealot', 'firebat', 'reaver', 'hydralisk', 'dragoon', 'vulture',
  'scourge', 'mutalisk', 'ghost', 'darktemplar', 'goliath', 'siegetank', 'hightemplar', 'ultralisk',
  'torrasque', 'archon', 'guardian', 'battlecruiser', 'hero_archon',
  // 원작 《개인 물량 막기 1 A2.3 hell》 23라운드 영웅/보스 유닛 (sim.py MONSTERS 뒤에 이어지는 순서 그대로)
  'devouring_one', 'hunter_killer', 'fenix_zealot', 'fenix_dragoon', 'alan_goliath', 'edmund_tank',
  'kerrigan_ghost', 'twilight_archon', 'tassadar', 'infested_kerrigan', 'infested_duran', 'jim_vulture',
  'broodling'];

const MSPR = {
  zergling:      { w: 26, h: 21, pw: 16, ph: 13, bar: 18, fly: 0, name: '저글링',       race: 'zerg' },
  marine:        { w: 24, h: 32, pw: 15, ph: 20, bar: 18, fly: 0, name: '마린',         race: 'terran' },
  zealot:        { w: 25, h: 32, pw: 18, ph: 24, bar: 22, fly: 0, name: '질럿',         race: 'protoss' },
  firebat:       { w: 24, h: 32, pw: 16, ph: 20, bar: 20, fly: 0, name: '파이어뱃',     race: 'terran' },
  reaver:        { w: 42, h: 32, pw: 31, ph: 24, bar: 28, fly: 0, name: '리버',         race: 'protoss' },
  hydralisk:     { w: 32, h: 36, pw: 20, ph: 22, bar: 22, fly: 0, name: '히드라리스크', race: 'zerg' },
  dragoon:       { w: 36, h: 28, pw: 31, ph: 23, bar: 28, fly: 0, name: '드라군',       race: 'protoss' },
  vulture:       { w: 36, h: 28, pw: 26, ph: 20, bar: 22, fly: 0, name: '벌쳐',         race: 'terran' },
  scourge:       { w: 24, h: 22, pw: 17, ph: 15, bar: 16, fly: 1, name: '스커지',       race: 'zerg' },
  mutalisk:      { w: 42, h: 30, pw: 43, ph: 30, bar: 30, fly: 1, name: '뮤탈리스크',   race: 'zerg' },
  ghost:         { w: 24, h: 32, pw: 15, ph: 20, bar: 18, fly: 0, name: '고스트',       race: 'terran' },
  darktemplar:   { w: 24, h: 34, pw: 17, ph: 23, bar: 18, fly: 0, name: '다크 템플러',  race: 'protoss' },
  goliath:       { w: 34, h: 38, pw: 31, ph: 32, bar: 30, fly: 0, name: '골리앗',       race: 'terran' },
  siegetank:     { w: 34, h: 38, pw: 31, ph: 28, bar: 30, fly: 0, name: '시즈 탱크',    race: 'terran' },
  hightemplar:   { w: 24, h: 34, pw: 17, ph: 23, bar: 20, fly: 0, name: '하이 템플러',  race: 'protoss' },
  ultralisk:     { w: 58, h: 42, pw: 37, ph: 28, bar: 36, fly: 0, name: '울트라리스크', race: 'zerg' },
  torrasque:     { w: 58, h: 42, pw: 37, ph: 28, bar: 40, fly: 0, name: '토라스크',     race: 'zerg', sc: 1.25 },
  archon:        { w: 34, h: 36, pw: 31, ph: 31, bar: 30, fly: 0, name: '아콘',         race: 'protoss' },
  guardian:      { w: 48, h: 40, pw: 43, ph: 34, bar: 34, fly: 1, name: '가디언',       race: 'zerg' },
  battlecruiser: { w: 80, h: 36, pw: 74, ph: 33, bar: 48, fly: 1, name: '배틀크루저',   race: 'terran' },
  hero_archon:   { w: 34, h: 36, pw: 31, ph: 31, bar: 54, fly: 0, name: '영웅 아콘',    race: 'protoss', sc: 1.7 },
  // --- 원작 23라운드 유닛: 기존 리마스터 스프라이트를 spr 키로 빌려 쓰고, 영웅은 살짝 크게 ---
  devouring_one:     { w: 26, h: 21, pw: 16, ph: 13, bar: 22, fly: 0, name: '포식자',       race: 'zerg',    spr: 'zergling',   sc: 1.22 },
  hunter_killer:     { w: 32, h: 36, pw: 20, ph: 22, bar: 26, fly: 0, name: '추적 도살자',  race: 'zerg',    spr: 'hydralisk',  sc: 1.22 },
  fenix_zealot:      { w: 25, h: 32, pw: 18, ph: 24, bar: 28, fly: 0, name: '아이어 광전사', race: 'protoss', spr: 'zealot',     sc: 1.24 },
  fenix_dragoon:     { w: 36, h: 28, pw: 31, ph: 23, bar: 32, fly: 0, name: '불멸자',       race: 'protoss', spr: 'dragoon',    sc: 1.22 },
  alan_goliath:      { w: 34, h: 38, pw: 31, ph: 32, bar: 34, fly: 0, name: '스파르타 중대', race: 'terran',  spr: 'goliath',    sc: 1.20 },
  edmund_tank:       { w: 34, h: 38, pw: 31, ph: 28, bar: 34, fly: 0, name: '공성 파괴단',  race: 'terran',  spr: 'siegetank',  sc: 1.22 },
  kerrigan_ghost:    { w: 24, h: 32, pw: 15, ph: 20, bar: 34, fly: 0, name: '사라 케리건',  race: 'terran',  spr: 'kerrigan',   sc: 1.26 },
  twilight_archon:   { w: 34, h: 36, pw: 31, ph: 31, bar: 40, fly: 0, name: '황혼 집정관',  race: 'protoss', spr: 'archon',     sc: 1.26 },
  tassadar:          { w: 24, h: 34, pw: 17, ph: 23, bar: 32, fly: 0, name: '심판관',       race: 'protoss', spr: 'hightemplar', sc: 1.28 },
  infested_kerrigan: { w: 24, h: 32, pw: 15, ph: 20, bar: 44, fly: 0, name: '감염된 케리건', race: 'zerg',   spr: 'kerrigan',   sc: 1.34 },
  infested_duran:    { w: 24, h: 32, pw: 15, ph: 20, bar: 40, fly: 0, name: '감염된 듀란',  race: 'zerg',    spr: 'ghost',      sc: 1.30 },
  jim_vulture:       { w: 36, h: 28, pw: 26, ph: 20, bar: 44, fly: 0, name: '짐 레이너',    race: 'terran',  spr: 'rayner',     sc: 1.28 },
  broodling:         { w: 26, h: 21, pw: 16, ph: 13, bar: 16, fly: 0, name: '공생충',       race: 'zerg',    spr: 'zergling',   sc: 0.78 },
};

const MCOLOR = {
  zergling: '#ffb347', marine: '#7fd0ff', zealot: '#6fb4ff', firebat: '#ff9a4d', reaver: '#ffd27a',
  hydralisk: '#9ad14a', dragoon: '#ffa94d', vulture: '#8fe6ff', scourge: '#b47be0', mutalisk: '#c07be0',
  ghost: '#8ef0b8', darktemplar: '#7affd0', goliath: '#a8c0d0', siegetank: '#c0a878', hightemplar: '#ffe08a',
  ultralisk: '#e0a860', torrasque: '#d0703a', archon: '#7fe6ff', guardian: '#b887e8',
  battlecruiser: '#b8c8d8', hero_archon: '#ffe9b0',
  devouring_one: '#ffcf6a', hunter_killer: '#a6e05a', fenix_zealot: '#79b8ff', fenix_dragoon: '#ffb45c',
  alan_goliath: '#b6ccdc', edmund_tank: '#d6b880', kerrigan_ghost: '#ff8fe0', twilight_archon: '#9fe6ff',
  tassadar: '#ffe9a0', infested_kerrigan: '#d98cff', infested_duran: '#9ef0c0', jim_vulture: '#9ff0ff',
  broodling: '#ffc98a',
};

const ART = (() => {
  const SS = 4;                    // 스프라이트 슈퍼샘플 배율 → 고해상도 3D 렌더(픽셀화 없음)
  const PIX = 3.2;                 // 화면 표시 배율 — 10×10 섹터·2×2 유닛(4칸)에 맞춰 확대(2.6→3.2: 마린 64px = 2타일)
  /** MTYPES 키 → 실제로 그릴 리마스터 스프라이트 키(영웅 변형은 기존 스프라이트를 빌려 쓴다) */
  function sprKey(T) { const M = MSPR[T]; return (M && M.spr) || T; }
  const NF = 8;                    // 애니메이션 프레임 수(보행/날갯짓 위상)
  const cache = new Map();
  const TAU = Math.PI * 2;
  const OUT = 'rgba(5,7,12,0.78)';

  // =====================================================================
  // 원작 스타크래프트(리마스터) 유닛 스프라이트 — static/sprites/{key}.png
  // 로드 완료된 스프라이트를 우선 사용하고, 로딩 중/누락 시에만 기존 벡터 폴백
  // =====================================================================
  const SPR_KEYS = ['zergling', 'marine', 'zealot', 'firebat', 'vulture', 'hydralisk', 'dragoon', 'goliath',
    'ghost', 'mutalisk', 'darktemplar', 'hightemplar', 'tank', 'siegetank', 'lurker', 'reaver', 'archon',
    'guardian', 'ultralisk', 'torrasque', 'rayner', 'kerrigan', 'battlecruiser', 'scourge', 'hero_archon'];
  const SPR = {};
  let sprReady = 0;
  function preloadSprites() {
    SPR_KEYS.forEach((k) => {
      if (SPR[k]) return;
      const im = new Image();
      im.decoding = 'async';
      im.onload = () => {
        SPR[k] = im; sprReady++;
        // 실제 리마스터(SCR) 다프레임 시트가 있는 유닛은 그 시트를 쓴다.
        // 시트가 없는 유닛만 오프스크린 8프레임 걷기/날갯짓 시트(메쉬 워프)를 생성한다.
        if (ANIM_SHEET[k]) loadSheet(k);
        else setTimeout(() => { try { buildAnimFrames(k); } catch (e) { } }, 0);
      };
      im.onerror = () => { SPR[k] = null; };
      im.src = '/static/sprites/' + k + '.png';
      SPR[k] = im;
    });
  }
  // ---------------------------------------------------------------------
  // 실제 리마스터(SCR) 다프레임 애니메이션 시트
  // 공개 위키(starcraft.fandom.com)의 SCR 인게임 애니메이션 GIF 에서 프레임을 그대로 추출해
  // 배경 투명 · 128×128 · 접지선 통일 · 채도/대비 보정한 가로 스트립 시트.
  //   Zergling     File:Zergling SCR Game1.gif      6프레임
  //   Goliath      File:Goliath SCR Game1.gif       0~9프레임(걷기)
  //   DarkTemplar  File:DarkTemplar SCR GameAnim1.gif 6~11프레임(걷기)
  //   Ultralisk    File:Ultralisk SCR Game1.gif     0~14프레임(걷기) → 토라스크는 같은 프레임 크림슨
  // static/sprites/{key}_anim.png = 프레임당 128×128 가로 스트립
  // ---------------------------------------------------------------------
  const ANIM_SHEET = {
    zergling:    { src: 'zergling_anim.png',    n: 6,  fps: 12 },
    goliath:     { src: 'goliath_anim.png',     n: 10, fps: 10 },
    darktemplar: { src: 'darktemplar_anim.png', n: 6,  fps: 10 },
    ultralisk:   { src: 'ultralisk_anim.png',   n: 15, fps: 7 },
    torrasque:   { src: 'torrasque_anim.png',   n: 15, fps: 7 },
  };
  // 시트 아트가 바라보는 기본 방향 (스틸 PNG 와 다를 수 있어 따로 둔다)
  const SHEET_FACE = { goliath: 1, darktemplar: 1 };
  const SHEET = {};          // key -> true (실제 프레임 로드 완료)
  const ANIM_FPS = {};       // key -> 실제 시트 재생 fps
  function loadSheet(key) {
    const S = ANIM_SHEET[key];
    if (!S || SHEET[key] != null) return;
    SHEET[key] = false;
    const im = new Image();
    im.decoding = 'async';
    im.onload = () => {
      const n = S.n || Math.max(1, Math.floor(im.naturalWidth / 128));
      const frs = [];
      for (let i = 0; i < n; i++) {
        const c = document.createElement('canvas');
        c.width = 128; c.height = 128;
        const g = c.getContext('2d');
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        g.drawImage(im, i * 128, 0, 128, 128, 0, 0, 128, 128);
        frs.push(c);
      }
      ANIM[key] = frs; SHEET[key] = true; ANIM_FPS[key] = S.fps || 10;
    };
    im.onerror = () => {           // 시트 실패 시 메쉬 워프 폴백
      SHEET[key] = false;
      try { buildAnimFrames(key); } catch (e) { }
    };
    im.src = '/static/sprites/' + S.src;
  }
  function usesSheet(key) { return SHEET[key] === true; }

  /** 아군 유닛 key → MTYPES 인덱스 (사망 모션용, 없으면 -1) */
  function mtypeIndex(key) { return MTYPES.indexOf(key); }

  function hasSprite(key) {
    const im = SPR[key];
    return !!(im && im.complete && im.naturalWidth > 0);
  }
  function spritesReady() { return SPR_KEYS.every(hasSprite); }

  // =====================================================================
  // 스프라이트 기본 방향(좌우 반전 버그 수정) + 멀티프레임 걷기·비행 모션
  // =====================================================================
  // 원본 128×128 PNG 가 바라보는 기본 방향 (+1 = 오른쪽, -1 = 왼쪽).
  // 원작 리마스터 렌더는 대부분 왼쪽을 보고 있고, 고스트만 오른쪽을 본다.
  // 이동/조준 벡터의 좌우와 이 기본 방향을 비교해 반전 여부를 정확히 결정한다.
  const SPR_BASE_FACE = {
    zergling: -1, marine: -1, zealot: -1, firebat: -1, reaver: -1, hydralisk: -1, dragoon: -1,
    vulture: -1, scourge: -1, mutalisk: -1, ghost: 1, darktemplar: -1, goliath: -1, siegetank: -1,
    hightemplar: -1, ultralisk: -1, torrasque: -1, archon: -1, guardian: -1, battlecruiser: -1,
    hero_archon: -1, tank: -1, lurker: -1, kerrigan: -1, rayner: -1,
  };
  function sprBaseFace(key) { return (SPR_BASE_FACE[key] || -1); }
  /** 실제 렌더에 쓰이는 아트(시트 우선)가 바라보는 기본 방향 */
  function faceOf(key) { return SHEET[key] ? (SHEET_FACE[key] || -1) : sprBaseFace(key); }
  /** 원하는 바라보는 방향(faceRight=true→오른쪽)에 맞춰 좌우 반전이 필요한지 */
  function flipFor(key, faceRight) { return (faceOf(key) > 0) !== !!faceRight; }

  // 공개 스프라이트 시트(스타크래프트 fandom·spriters-resource·github)를 확인했으나
  // 현재 128×128 리마스터 렌더와 같은 화풍/각도의 걷기 프레임 시트는 구할 수 없었다
  // (fandom 은 클래식 저해상도·등각 게임 GIF 뿐, spriters-resource 는 클래식 픽셀 시트,
  //  Factorio HD 모드 저장소는 그래픽 파일이 저장소에 없음).
  // 대신 각 유닛 PNG 를 부위(다리·몸통·꼬리·머리/포탑·날개)별로 다르게 변형하는
  // 메시 워프로 8프레임 걷기/뛰기/비행 스프라이트 시트를 오프스크린에서 생성한다.
  const ANIM_N = 8;
  const ANIM = {};
  const ANIM_CFG = {
    // 저그 — 네 발 · 꼬리 · 날개
    zergling: { mode: 'quad', legFrac: 0.42, legSwing: 7.0, legLift: 5.2, bob: 2.2, lean: 4.5, squash: 0.05, tail: 5.5, head: 1.8, fps: 12 },
    hydralisk: { mode: 'quad', legFrac: 0.30, legSwing: 4.2, legLift: 3.2, bob: 2.2, lean: 4.0, squash: 0.04, tail: 6.5, head: 2.4, fps: 10 },
    ultralisk: { mode: 'quad', legFrac: 0.34, legSwing: 5.2, legLift: 3.8, bob: 2.4, lean: 3.6, squash: 0.04, tail: 3.0, head: 1.5, fps: 8 },
    torrasque: { mode: 'quad', legFrac: 0.34, legSwing: 5.4, legLift: 4.0, bob: 2.6, lean: 3.8, squash: 0.04, tail: 3.2, head: 1.6, fps: 8 },
    lurker: { mode: 'quad', legFrac: 0.36, legSwing: 5.4, legLift: 3.4, bob: 1.8, lean: 3.2, squash: 0.03, tail: 4.5, head: 1.2, fps: 10 },
    mutalisk: { mode: 'flyer', wingAmp: 0.24, wingY: 0.34, bob: 3.0, lean: 3.0, tail: 5.0, head: 1.5, fps: 12 },
    scourge: { mode: 'flyer', wingAmp: 0.28, wingY: 0.40, bob: 2.4, lean: 2.0, tail: 3.0, head: 1.2, fps: 13 },
    guardian: { mode: 'flyer', wingAmp: 0.20, wingY: 0.34, bob: 2.8, lean: 2.6, tail: 4.0, head: 1.4, fps: 9 },
    // 테란 — 2족 보행 · 차량/기계
    marine: { mode: 'biped', legFrac: 0.40, legSwing: 5.4, legLift: 4.2, bob: 1.8, lean: 3.0, squash: 0.03, head: 1.4, fps: 12 },
    firebat: { mode: 'biped', legFrac: 0.36, legSwing: 4.4, legLift: 3.4, bob: 1.6, lean: 2.4, squash: 0.03, head: 1.2, fps: 10 },
    ghost: { mode: 'biped', legFrac: 0.42, legSwing: 4.8, legLift: 3.8, bob: 1.6, lean: 2.6, squash: 0.03, head: 1.3, fps: 10 },
    rayner: { mode: 'biped', legFrac: 0.40, legSwing: 5.4, legLift: 4.2, bob: 1.8, lean: 3.0, squash: 0.03, head: 1.4, fps: 12 },
    goliath: { mode: 'biped', legFrac: 0.42, legSwing: 5.8, legLift: 4.2, bob: 2.0, lean: 2.6, squash: 0.03, head: 1.2, fps: 9 },
    vulture: { mode: 'hover', legFrac: 0.30, legSwing: 2.6, legLift: 1.4, bob: 2.4, lean: 3.0, head: 1.4, fps: 13 },
    tank: { mode: 'tread', legFrac: 0.34, legSwing: 2.6, bob: 1.0, lean: 1.6, head: 1.5, fps: 8 },
    siegetank: { mode: 'tread', legFrac: 0.32, legSwing: 2.4, bob: 1.0, lean: 1.6, head: 1.4, fps: 8 },
    battlecruiser: { mode: 'flyer', wingAmp: 0.045, wingY: 0.46, bob: 2.6, lean: 1.8, head: 1.0, fps: 7 },
    // 프로토스 — 2족/기계 · 에너지 생명체
    zealot: { mode: 'biped', legFrac: 0.40, legSwing: 5.6, legLift: 4.2, bob: 1.8, lean: 3.2, squash: 0.03, head: 1.5, fps: 12 },
    dragoon: { mode: 'quad', legFrac: 0.38, legSwing: 4.8, legLift: 3.8, bob: 2.0, lean: 2.4, squash: 0.03, head: 1.2, fps: 9 },
    hightemplar: { mode: 'biped', legFrac: 0.36, legSwing: 4.2, legLift: 3.2, bob: 1.6, lean: 2.6, squash: 0.03, head: 1.3, fps: 10 },
    darktemplar: { mode: 'biped', legFrac: 0.38, legSwing: 4.6, legLift: 3.4, bob: 1.6, lean: 2.8, squash: 0.03, head: 1.3, fps: 10 },
    reaver: { mode: 'hover', legFrac: 0.28, legSwing: 2.8, legLift: 1.6, bob: 2.0, lean: 2.2, head: 1.2, fps: 8 },
    archon: { mode: 'energy', pulse: 0.055, bob: 3.0, lean: 2.0, head: 1.5, fps: 12 },
    hero_archon: { mode: 'energy', pulse: 0.06, bob: 3.2, lean: 2.0, head: 1.6, fps: 12 },
    kerrigan: { mode: 'flyer', wingAmp: 0.16, wingY: 0.36, pulse: 0.035, bob: 2.8, lean: 2.4, tail: 2.0, head: 1.4, fps: 11 },
  };

  /** 원본 PNG → 8프레임 걷기/비행 스프라이트 시트(오프스크린 캔버스 배열) 생성 */
  function buildAnimFrames(key) {
    if (ANIM[key]) return ANIM[key];
    const img = SPR[key];
    if (!img || !img.complete || !img.naturalWidth) return null;
    const W = 128, H = 128;
    const scv = document.createElement('canvas'); scv.width = W; scv.height = H;
    const sg = scv.getContext('2d');
    sg.imageSmoothingEnabled = true; sg.imageSmoothingQuality = 'high';
    sg.drawImage(img, 0, 0, W, H);
    let sd;
    try { sd = sg.getImageData(0, 0, W, H).data; } catch (e) { ANIM[key] = [scv]; return ANIM[key]; }
    let x0 = W, x1 = -1, y0 = H, y1 = -1;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        if (sd[(y * W + x) * 4 + 3] > 20) {
          if (x < x0) x0 = x; if (x > x1) x1 = x;
          if (y < y0) y0 = y; if (y > y1) y1 = y;
        }
      }
    }
    if (x1 <= x0 || y1 <= y0) { ANIM[key] = [scv]; return ANIM[key]; }
    const C = Object.assign({}, ANIM_CFG.marine, ANIM_CFG[key] || {});
    const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
    const cx = (x0 + x1) / 2;
    const y1f = y1;
    const legTop = y1 - bh * (C.legFrac != null ? C.legFrac : 0.4);
    const legH = Math.max(1, y1 - legTop);
    const pivY = y0 + bh * 0.46;
    const wingY = y0 + bh * (C.wingY != null ? C.wingY : 0.36);
    const fwd = sprBaseFace(key) < 0 ? -1 : 1;       // 원본이 보는 방향 기준 앞쪽 부호
    const ss = (a, b, v) => { let t = (v - a) / ((b - a) || 1e-6); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); };
    const frames = [];
    for (let f = 0; f < ANIM_N; f++) {
      const th = (f / ANIM_N) * Math.PI * 2;
      const out = new ImageData(W, H);
      const od = out.data;
      const s1 = Math.sin(th);
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          const legW = ss(legTop - 3, legTop + 5, y);
          const tLeg = Math.max(0, Math.min(1.2, (y - legTop) / legH));
          const sideW = ss(cx + 4, cx - 4, x);      // 1 = 왼쪽 절반, 0 = 오른쪽 절반
          let dx = 0, dy = 0;
          // 1) 다리 — 좌우 절반이 반대 위상으로 교차하며 걷는다 (뒤로 찼다가 앞으로 들며 전진)
          if (C.mode === 'quad' || C.mode === 'biped') {
            const sA = fwd * Math.sin(th), sB = -sA;
            dx += legW * (sideW * sA + (1 - sideW) * sB) * (C.legSwing || 0) * tLeg;
            dy -= legW * (sideW * Math.max(0, sA) + (1 - sideW) * Math.max(0, sB)) * (C.legLift || 0) * tLeg;
          } else if (C.mode === 'tread') {
            dx += legW * s1 * (C.legSwing || 2);     // 궤도 하부가 앞뒤로 구르는 느낌
          } else if (C.mode === 'hover') {
            dx += legW * s1 * (C.legSwing || 2) * 0.5;
            dy -= legW * Math.max(0, s1) * (C.legLift || 1) * 0.5;
          }
          // 2) 몸통 — 보행 리듬의 상하 바운스 + 좌우 기울임(lean) + 압축/신축
          const bodyW = 1 - legW * 0.85;
          dy += bodyW * (C.bob || 0) * Math.sin(th * 2 + 0.4);
          const relY = Math.max(-1.2, Math.min(1.2, (pivY - y) / (bh * 0.5)));
          dx += bodyW * (C.lean || 0) * s1 * relY;
          if (C.squash) dy += bodyW * (y - pivY) * C.squash * Math.sin(th * 2);
          // 3) 꼬리 / 후면 촉수 — 뒤쪽(+x)일수록 큰 물결
          if (C.tail) {
            const tailW = ss(cx + bw * 0.08, cx + bw * 0.34, x) * (1 - legW * 0.45);
            const wv = Math.sin(th * 2 - (x - cx) * 0.11);
            dy += tailW * C.tail * wv;
            dx += tailW * C.tail * 0.45 * Math.cos(th * 2 - (x - cx) * 0.11);
          }
          // 4) 머리 / 포탑 — 윗부분이 살짝 끄덕이며 흔들
          if (C.head) {
            const headW = ss(y0 + bh * 0.46, y0 + bh * 0.10, y);
            dx += headW * C.head * Math.sin(th * 2 + 0.9) * 0.6;
            dy += headW * C.head * 0.4 * Math.sin(th + 0.5);
          }
          // 5) 날개 퍼덕임 — 날개 뿌리(wingY) 기준 상하 스케일 + 좌우 쓸기
          if (C.wingAmp) {
            const wingW = ss(wingY + bh * 0.10, wingY - bh * 0.16, y);
            const wy = (y - wingY) / (bh * 0.5);
            dy += wingW * (y - wingY) * C.wingAmp * s1;
            dx += wingW * wy * C.wingAmp * 5.0 * Math.cos(th);
          }
          // 6) 에너지 생명체(아콘·케리건) — 맥동 + 소용돌이
          if (C.pulse) {
            dx += (x - cx) * C.pulse * s1;
            dy += (y - pivY) * C.pulse * Math.sin(th + 1.1);
          }
          // 역방향 샘플링 (bilinear, premultiplied opacity)
          const sx = x - dx, sy = y - dy;
          const ix = Math.floor(sx), iy = Math.floor(sy);
          const fx = sx - ix, fy = sy - iy;
          let r = 0, g = 0, b = 0, a = 0;
          for (let k = 0; k < 4; k++) {
            const xx = ix + (k & 1), yy = iy + (k >> 1);
            if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
            const wgt = (k & 1 ? fx : 1 - fx) * (k >> 1 ? fy : 1 - fy);
            const si = (yy * W + xx) * 4;
            const sa = sd[si + 3] * wgt;
            if (sa <= 0) continue;
            r += sd[si] * sa; g += sd[si + 1] * sa; b += sd[si + 2] * sa; a += sa;
          }
          if (a > 0.5) {
            const di = (y * W + x) * 4;
            od[di] = Math.round(r / a);
            od[di + 1] = Math.round(g / a);
            od[di + 2] = Math.round(b / a);
            od[di + 3] = Math.min(255, Math.round(a));
          }
        }
      }
      const fc = document.createElement('canvas'); fc.width = W; fc.height = H;
      fc.getContext('2d').putImageData(out, 0, 0);
      frames.push(fc);
    }
    ANIM[key] = frames;
    return frames;
  }

  /** 해당 유닛의 애니메이션 프레임 배열(없으면 즉시 생성 시도) */
  function animFrames(key) {
    if (!ANIM[key] && hasSprite(key) && !ANIM_SHEET[key]) buildAnimFrames(key);
    return ANIM[key] || null;
  }
  /** 시간·개체 시드에 맞는 애니메이션 프레임 인덱스 */
  function animIdx(key, time, seed) {
    const frs = ANIM[key];
    const n = (frs && frs.length) || ANIM_N;
    const fps = ANIM_FPS[key] || (ANIM_CFG[key] && ANIM_CFG[key].fps) || 8;
    return ((Math.floor(time * fps + (seed || 0)) % n) + n) % n;
  }
  function animFrame(key, idx) {
    const frs = ANIM[key];
    if (frs && frs.length) return frs[((idx % frs.length) + frs.length) % frs.length];
    return hasSprite(key) ? SPR[key] : null;
  }
  function animsReady() {
    // 실제 시트가 정의된 유닛은 시트 로드까지 기다린다(워프 폴백은 실패 시에만)
    return SPR_KEYS.every(k => !hasSprite(k) || (ANIM[k] && ANIM[k].length >= 4));
  }
  /** 실제 리마스터 프레임(시트)으로 재생 중인 유닛 키 목록 */
  function sheetKeys() { return Object.keys(ANIM_SHEET); }
  function sheetReady() { return sheetKeys().every(k => usesSheet(k)); }

  // ---------------------------------------------------------------- 색 유틸
  const _rgbCache = new Map();
  function rgb(hex) {
    let c = _rgbCache.get(hex);
    if (c) return c;
    if (hex[0] === '#') {
      if (hex.length === 4) c = [parseInt(hex[1] + hex[1], 16), parseInt(hex[2] + hex[2], 16), parseInt(hex[3] + hex[3], 16)];
      else c = [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];
    } else {
      const m = hex.match(/(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/);
      c = m ? [+m[1], +m[2], +m[3]] : [128, 128, 128];
    }
    _rgbCache.set(hex, c);
    return c;
  }
  function shade(hex, k) {
    const [r, g, b] = rgb(hex);
    const t = k < 0 ? 0 : 255, a = Math.min(1, Math.abs(k));
    const f = (v) => Math.round(v + (t - v) * a);
    return `rgb(${f(r)},${f(g)},${f(b)})`;
  }
  function rgba(hex, a) {
    const [r, g, b] = rgb(hex);
    return `rgba(${r},${g},${b},${a})`;
  }
  function mix(h1, h2, k) {
    const a = rgb(h1), b = rgb(h2);
    const f = (i) => Math.round(a[i] + (b[i] - a[i]) * k);
    return `rgb(${f(0)},${f(1)},${f(2)})`;
  }

  // ---------------------------------------------------------------- 캔버스/기본 도형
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
  /** 고해상도 벡터 스프라이트: 논리 좌표 (w×h) 로 그린 뒤 outW×outH × SS 픽셀 캔버스로 렌더 */
  function sprite(key, w, h, draw, outW, outH) {
    let s = cache.get(key);
    if (s) return s;
    const ow = Math.max(8, Math.round((outW || w) * SS));
    const oh = Math.max(8, Math.round((outH || h) * SS));
    const { c, g } = mk(ow, oh);
    g.scale(ow / w, oh / h);
    g.lineJoin = 'round'; g.lineCap = 'round';
    draw(g, w, h);
    c._pw = outW || w; c._ph = outH || h;
    cache.set(key, c);
    return c;
  }
  function poly(g, pts, fill, stroke, lw) {
    if (!pts || !pts.length) return;
    g.beginPath();
    g.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]);
    g.closePath();
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = lw || 0.8; g.stroke(); }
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
    const a0 = col.match(/[\d.]+\)$/);
    const mid = col.replace(/[\d.]+\)$/, '0.28)');
    g.fillStyle = rgrad(g, x, y, 0, r, [[0, col], [0.45, mid], [1, 'rgba(0,0,0,0)']]);
    g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
    g.restore();
  }
  function taperLine(g, x0, y0, cx, cy, x1, y1, w0, w1, col) {
    const N = 8;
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

  /** 3D 입체 구/타원체 — 좌상단 광원 방사형 그라데이션 + 스페큘러 + 우하단 림 라이트 */
  function orb(g, x, y, rx, ry, base, o) {
    o = o || {};
    const rot = o.rot || 0;
    g.save();
    g.translate(x, y); g.rotate(rot);
    const lx = -rx * (o.lx != null ? o.lx : 0.36), ly = -ry * (o.ly != null ? o.ly : 0.42);
    const gr = g.createRadialGradient(lx, ly, Math.min(rx, ry) * 0.06, 0, 0, Math.max(rx, ry) * 1.12);
    gr.addColorStop(0, o.hi || shade(base, 0.62));
    gr.addColorStop(0.4, o.mid || base);
    gr.addColorStop(0.8, o.lo || shade(base, -0.45));
    gr.addColorStop(1, o.edge || shade(base, -0.8));
    g.fillStyle = gr;
    g.beginPath(); g.ellipse(0, 0, rx, ry, 0, 0, TAU); g.fill();
    if (o.line !== false) { g.strokeStyle = o.line || OUT; g.lineWidth = o.lw || 0.62; g.stroke(); }
    if (o.rim) {
      g.strokeStyle = o.rim; g.lineWidth = Math.max(0.55, Math.min(rx, ry) * 0.16); g.lineCap = 'round';
      g.beginPath(); g.ellipse(0, 0, Math.max(0.5, rx * 0.86), Math.max(0.5, ry * 0.86), 0, 0.08 * Math.PI, 0.62 * Math.PI); g.stroke();
    }
    if (o.spec !== false) {
      g.fillStyle = o.spec || 'rgba(255,255,255,0.55)';
      g.beginPath(); g.ellipse(lx * 0.78, ly * 0.78, Math.max(0.3, rx * 0.26), Math.max(0.2, ry * 0.16), -0.55, 0, TAU); g.fill();
    }
    g.restore();
  }

  /** 3D 입체 금속/갑주 판 — 대각선 선형 그라데이션 + 어두운 외곽선 + 상단 하이라이트 */
  function plate(g, pts, base, o) {
    o = o || {};
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const p of pts) { if (p[0] < x0) x0 = p[0]; if (p[1] < y0) y0 = p[1]; if (p[0] > x1) x1 = p[0]; if (p[1] > y1) y1 = p[1]; }
    const gr = g.createLinearGradient(x0, y0, x1, y1);
    gr.addColorStop(0, o.hi || shade(base, 0.55));
    gr.addColorStop(0.45, o.mid || base);
    gr.addColorStop(1, o.lo || shade(base, -0.52));
    g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]);
    g.closePath();
    g.fillStyle = gr; g.fill();
    if (o.line !== false) { g.strokeStyle = o.line || OUT; g.lineWidth = o.lw || 0.7; g.stroke(); }
    if (o.hl) {
      g.strokeStyle = o.hl; g.lineWidth = o.hlw || 0.7; g.lineCap = 'round';
      g.beginPath(); g.moveTo(pts[0][0], pts[0][1]); g.lineTo(pts[1][0], pts[1][1]); g.stroke();
    }
  }

  /** 3D 원통/기둥 — 좌→우 하이라이트 밴드 + 어두운 가장자리 */
  function cyl(g, x, y, w, h, base, o) {
    o = o || {};
    const gr = g.createLinearGradient(x - w / 2, 0, x + w / 2, 0);
    gr.addColorStop(0, shade(base, -0.6));
    gr.addColorStop(0.28, o.hi || shade(base, 0.5));
    gr.addColorStop(0.55, base);
    gr.addColorStop(1, shade(base, -0.7));
    g.fillStyle = gr;
    g.beginPath();
    const r = Math.min(w / 2, o.round != null ? o.round : w / 4);
    g.moveTo(x - w / 2 + r, y); g.lineTo(x + w / 2 - r, y);
    g.quadraticCurveTo(x + w / 2, y, x + w / 2, y + r);
    g.lineTo(x + w / 2, y + h - r); g.quadraticCurveTo(x + w / 2, y + h, x + w / 2 - r, y + h);
    g.lineTo(x - w / 2 + r, y + h); g.quadraticCurveTo(x - w / 2, y + h, x - w / 2, y + h - r);
    g.lineTo(x - w / 2, y + r); g.quadraticCurveTo(x - w / 2, y, x - w / 2 + r, y);
    g.closePath(); g.fill();
    g.strokeStyle = OUT; g.lineWidth = o.lw || 0.65; g.stroke();
    // 윗면 캡
    if (o.cap !== false) {
      g.fillStyle = shade(base, 0.3);
      g.beginPath(); g.ellipse(x, y + 0.4, w / 2, Math.max(0.6, w * 0.14), 0, 0, TAU); g.fill();
      g.strokeStyle = OUT; g.lineWidth = 0.5; g.stroke();
    }
  }

  /** 3D 팔다리(근육/장갑) — 어두운 외곽 + 본체 + 하이라이트 */
  function limb(g, x0, y0, cx, cy, x1, y1, w0, w1, base, o) {
    o = o || {};
    g.lineCap = 'round';
    taperLine(g, x0, y0, cx, cy, x1, y1, w0 + 1.15, w1 + 1.15, OUT);
    taperLine(g, x0, y0, cx, cy, x1, y1, w0, w1, o.lo || shade(base, -0.3));
    taperLine(g, x0, y0, cx, cy, x1, y1, w0 * 0.66, w1 * 0.6, base);
    taperLine(g, x0 - 0.35, y0 - 0.45, cx - 0.35, cy - 0.45, x1 - 0.25, y1 - 0.3, w0 * 0.3, w1 * 0.26, o.hi || shade(base, 0.52));
  }

  /** 뼈/결정 칼날 (가시) — 곡선 테이퍼드 블레이드 */
  function blade(g, x0, y0, cx, cy, x1, y1, w, base, hiCol) {
    taperLine(g, x0, y0, cx, cy, x1, y1, w + 1.25, 1.1, OUT);
    taperLine(g, x0, y0, cx, cy, x1, y1, w, 0.7, shade(base, -0.3));
    taperLine(g, x0, y0, cx, cy, x1, y1, w * 0.66, 0.5, base);
    taperLine(g, x0 - 0.35, y0 - 0.5, cx - 0.35, cy - 0.5, x1, y1, w * 0.26, 0.4, hiCol || shade(base, 0.6));
  }

  /** 뾰족한 가시 (삼각뿔) */
  function spike(g, bx, by, tx, ty, w, base) {
    const dx = tx - bx, dy = ty - by, L = Math.hypot(dx, dy) || 1;
    const nx = -dy / L * w / 2, ny = dx / L * w / 2;
    plate(g, [[bx + nx, by + ny], [tx, ty], [bx - nx, by - ny]], base, { lw: 0.55 });
  }

  /** 발광 눈 */
  function eye(g, x, y, r, col) {
    glow(g, x, y, r * 2.6, rgba(col, 0.55));
    orb(g, x, y, r, r, col, { line: false, spec: false, hi: '#ffffff', mid: col, lo: shade(col, -0.2), edge: shade(col, -0.4) });
    g.fillStyle = '#ffffff';
    g.beginPath(); g.arc(x - r * 0.25, y - r * 0.25, r * 0.38, 0, TAU); g.fill();
  }

  /** 부드러운 바닥 그림자 — 캐시된 그림자 스프라이트를 늘려 그린다(수백 기 60fps) */
  const _shadowCache = new Map();
  function shadowSprite(rx, alpha) {
    const key = (Math.round(rx) | 0) * 100 + Math.round(alpha * 20);
    let cv = _shadowCache.get(key);
    if (cv) return cv;
    const R = Math.max(4, Math.round(rx));
    const S = R * 2;
    const c = document.createElement('canvas');
    c.width = S; c.height = S;
    const g = c.getContext('2d');
    const gr = g.createRadialGradient(R, R, R * 0.08, R, R, R);
    gr.addColorStop(0, `rgba(0,0,0,${alpha})`);
    gr.addColorStop(0.55, `rgba(0,0,0,${alpha * 0.55})`);
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr;
    g.beginPath(); g.arc(R, R, R, 0, TAU); g.fill();
    _shadowCache.set(key, c);
    return c;
  }
  function groundShadow(ctx, x, y, rx, ry, alpha) {
    if (rx < 3) return;
    const cv = shadowSprite(rx, alpha);
    ctx.drawImage(cv, x - rx, y - ry, rx * 2, ry * 2);
  }

  function blit(ctx, cv, x, y, w, h, flip) {
    ctx.save();
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    if (flip) { ctx.translate(x, y); ctx.scale(-1, 1); ctx.drawImage(cv, -w / 2, -h, w, h); }
    else ctx.drawImage(cv, x - w / 2, y - h, w, h);
    ctx.restore();
  }

  // =====================================================================
  // 지형 — 스타1 애쉬월드(Ashworld): 회색 자갈 바닥 + 회색 절벽 암벽
  //   발판·트랙·네온 구분 없음 — 벽이 아닌 모든 바닥이 하나의 단일 전장 타일셋이다.
  // =====================================================================
  let terrain = null, terrainMini = null, layoutKey = '';
  const SPAWN_TILE = MAP.SPAWN;
  const EXIT_TILE = MAP.EXIT;
  const TILE = 32;
  const GX = MAP.GX, GY = MAP.GY;

  function zoneAtCell(x, y) {
    for (const k in MAP.ZONES) {
      const r = MAP.ZONES[k];
      if (x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h) return k;
    }
    return null;
  }
  function layoutChar(lay, x, y) {
    if (y < 0 || y >= MAP.WGY || x < 0 || x >= MAP.WGX) return ' ';
    return (lay[y] || '')[x] || ' ';
  }
  function isFloorAt(lay, x, y) {
    const ch = layoutChar(lay, x, y);
    return ch === '.' || ch === 'S' || ch === 'E';
  }

  // =====================================================================
  // 5.0 3구역 지형 — 하나의 캔버스(104×70 타일)에 방어 전투 / 업그레이드 건물 / 유닛 선택 구역
  // =====================================================================
  function buildTerrain(layArg) {
    const lay = layArg || WORLD_LAYOUT;
    const T = MAP.TILE;
    const WZ = MAP.WZW, HZ = MAP.WZH;
    const { c, g } = mk(WZ, HZ);
    const R = rng(20261218);
    g.lineJoin = 'round'; g.lineCap = 'round';

    // ---- 우주 배경 ----
    const bg = g.createLinearGradient(0, 0, WZ * 0.7, HZ);
    bg.addColorStop(0, '#04060d'); bg.addColorStop(0.5, '#070b16'); bg.addColorStop(1, '#04060c');
    g.fillStyle = bg; g.fillRect(0, 0, WZ, HZ);
    for (let i = 0; i < 90; i++) {
      const x = R() * WZ, y = R() * HZ, r = 40 + R() * 120;
      const hue = R() > 0.5 ? '80,60,150' : '30,80,140';
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(${hue},${0.05 + R() * 0.07})`);
      gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
    }
    for (let i = 0; i < 2400; i++) {
      const x = R() * WZ, y = R() * HZ, v = R();
      g.fillStyle = v > 0.94 ? 'rgba(210,235,255,0.95)' : v > 0.7 ? 'rgba(150,180,220,0.6)' : 'rgba(110,140,180,0.35)';
      const s = v > 0.94 ? 2 : 1;
      g.fillRect(x | 0, y | 0, s, s);
    }

    // ---- 1) 구역별 바닥 ----
    for (let y = 0; y < MAP.WGY; y++) for (let x = 0; x < MAP.WGX; x++) {
      const zn = zoneAtCell(x, y);
      if (!zn || !isFloorAt(lay, x, y)) continue;
      const px = x * T, py = y * T;
      if (zn === 'battle') {
        // 회색 애쉬월드 바닥 (자갈·재·모래 질감)
            const hv = ((x * 61 + y * 113) % 97) / 97;
            const base = 128 + hv * 12;
            const gg = g.createLinearGradient(px, py, px + T, py + T);
            gg.addColorStop(0, `rgb(${(base + 8) | 0},${(base + 8) | 0},${(base + 6) | 0})`);
            gg.addColorStop(0.5, `rgb(${base | 0},${base | 0},${(base - 1) | 0})`);
            gg.addColorStop(1, `rgb(${(base - 10) | 0},${(base - 9) | 0},${(base - 11) | 0})`);
            g.fillStyle = gg; g.fillRect(px, py, T, T);
            // 모래·재 먼지 패치
            if (R() > 0.5) {
              const cx = px + 6 + R() * (T - 12), cy = py + 6 + R() * (T - 12);
              const rr = 5 + R() * 9;
              const rg = g.createRadialGradient(cx, cy, 0, cx, cy, rr);
              rg.addColorStop(0, R() > 0.5 ? 'rgba(210,210,203,0.20)' : 'rgba(62,64,66,0.18)');
              rg.addColorStop(1, 'rgba(0,0,0,0)');
              g.fillStyle = rg; g.beginPath(); g.arc(cx, cy, rr, 0, TAU); g.fill();
            }
            // 자갈·조약돌 알갱이 — 스크린샷의 자글자글한 애쉬월드 질감
            const nDot = 18 + ((R() * 12) | 0);
            for (let i = 0; i < nDot; i++) {
              const dx = px + 1.5 + R() * (T - 3), dy = py + 1.5 + R() * (T - 3);
              const rw = 0.7 + R() * 1.6, rh = rw * (0.55 + R() * 0.5);
              const dark = R() > 0.42;
              g.fillStyle = dark ? `rgba(50,53,56,${0.24 + R() * 0.34})` : `rgba(216,216,208,${0.20 + R() * 0.26})`;
              g.beginPath(); g.ellipse(dx, dy, rw, rh, R() * 3.14, 0, TAU); g.fill();
              if (dark && rw > 1.5) {
                g.fillStyle = 'rgba(226,226,219,0.24)';
                g.fillRect(dx - rw * 0.5, dy - rh * 0.85, rw * 0.85, 0.75);
              }
            }
            // 가끔 큰 자갈 / 균열
            if (R() > 0.86) {
              const rx = px + 8 + R() * 16, ry = py + 8 + R() * 16, rr2 = 2.2 + R() * 2.6;
              g.fillStyle = 'rgba(40,42,45,0.55)';
              g.beginPath(); g.ellipse(rx, ry, rr2, rr2 * 0.75, R() * 3, 0, TAU); g.fill();
              g.fillStyle = 'rgba(190,192,188,0.5)';
              g.beginPath(); g.ellipse(rx - rr2 * 0.25, ry - rr2 * 0.3, rr2 * 0.55, rr2 * 0.35, 0, 0, TAU); g.fill();
            }
            if (R() > 0.9) {
              g.strokeStyle = 'rgba(36,38,40,0.38)'; g.lineWidth = 0.8;
              let sx = px + 4 + R() * 20, sy = py + 4 + R() * 20;
              g.beginPath(); g.moveTo(sx, sy);
              for (let k = 0; k < 3; k++) { sx += (R() - 0.5) * 12; sy += (R() - 0.5) * 12; g.lineTo(sx, sy); }
              g.stroke();
            }
            // 아주 옅은 타일 이음매 — 이어진 하나의 전장처럼 보이게
            g.strokeStyle = 'rgba(24,26,28,0.065)'; g.lineWidth = 1;
            g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
      } else if (zn === 'select') {
        // 💠 유닛 선택 구역 — 푸른빛 도는 강철 격자 바닥 (테란/프로토스 발판 구역)
        const hv = ((x * 61 + y * 113) % 97) / 97;
        const baseR = 20 + hv * 6, baseG = 28 + hv * 7, baseB = 40 + hv * 9;
        const gg = g.createLinearGradient(px, py, px + T, py + T);
        gg.addColorStop(0, `rgb(${(baseR + 9) | 0},${(baseG + 11) | 0},${(baseB + 15) | 0})`);
        gg.addColorStop(0.5, `rgb(${baseR | 0},${baseG | 0},${baseB | 0})`);
        gg.addColorStop(1, `rgb(${(baseR - 5) | 0},${(baseG - 4) | 0},${(baseB - 2) | 0})`);
        g.fillStyle = gg; g.fillRect(px, py, T, T);
        g.strokeStyle = 'rgba(90,150,220,0.12)'; g.lineWidth = 1;
        g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
        g.fillStyle = 'rgba(130,200,255,0.07)';
        g.fillRect(px + 3, py + 3, T - 6, 1); g.fillRect(px + 3, py + 3, 1, T - 6);
      } else {
        // 🏛️ 업그레이드 건물 구역 — 어두운 공업용 강판 바닥 (스샷1 건물 구역 감성)
        const hv = ((x * 53 + y * 97) % 89) / 89;
        const baseR = 44 + hv * 8, baseG = 40 + hv * 7, baseB = 33 + hv * 6;
        const gg = g.createLinearGradient(px, py, px + T, py + T);
        gg.addColorStop(0, `rgb(${(baseR + 11) | 0},${(baseG + 10) | 0},${(baseB + 8) | 0})`);
        gg.addColorStop(1, `rgb(${(baseR - 8) | 0},${(baseG - 8) | 0},${(baseB - 7) | 0})`);
        g.fillStyle = gg; g.fillRect(px, py, T, T);
        g.strokeStyle = 'rgba(14,12,9,0.55)'; g.lineWidth = 1;
        g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
        g.fillStyle = 'rgba(130,118,98,0.5)';
        g.fillRect(px + 3, py + 3, 2, 2); g.fillRect(px + T - 5, py + 3, 2, 2);
        g.fillRect(px + 3, py + T - 5, 2, 2); g.fillRect(px + T - 5, py + T - 5, 2, 2);
      }
    }

    // ---- 2) 회색 절벽 암벽('#' 벽면) — 각 구역 안쪽 테두리 ----
    for (let y = 0; y < MAP.WGY; y++) for (let x = 0; x < MAP.WGX; x++) {
      const zn = zoneAtCell(x, y);
      if (!zn || isFloorAt(lay, x, y)) continue;
      const px = x * T, py = y * T;
      const hv = ((x * 73 + y * 157) % 97) / 97;
      // 암벽 바탕 (짙은 회색)
      const wg = g.createLinearGradient(px, py, px, py + T);
      wg.addColorStop(0, `rgb(${(44 + hv * 8) | 0},${(47 + hv * 8) | 0},${(52 + hv * 8) | 0})`);
      wg.addColorStop(1, `rgb(${(24 + hv * 6) | 0},${(26 + hv * 6) | 0},${(30 + hv * 6) | 0})`);
      g.fillStyle = wg; g.fillRect(px, py, T, T);
      // 수직 암주(절벽 리지) — 타일마다 반 칸씩 엇갈려 이어지는 회색 암벽 기둥
      const nCol = 4, cw = T / nCol;
      const xoff = ((x + y) % 2) * cw * 0.5;
      g.save();
      g.beginPath(); g.rect(px, py, T, T); g.clip();
      for (let i = -1; i <= nCol; i++) {
        const cx0 = px + i * cw + xoff;
        const v = R();
        const topC = 114 + v * 30, midC = 80 + v * 22, botC = 42 + v * 12;
        const pg = g.createLinearGradient(cx0, py, cx0 + cw, py + T);
        pg.addColorStop(0, `rgb(${topC | 0},${(topC + 4) | 0},${(topC + 9) | 0})`);
        pg.addColorStop(0.55, `rgb(${midC | 0},${(midC + 4) | 0},${(midC + 8) | 0})`);
        pg.addColorStop(1, `rgb(${botC | 0},${(botC + 3) | 0},${(botC + 6) | 0})`);
        g.beginPath();
        g.moveTo(cx0 + 1.0, py + T);
        g.lineTo(cx0 + 1.0, py + 5.0);
        g.quadraticCurveTo(cx0 + 1.2, py + 1.6, cx0 + cw * 0.5, py + 0.8);
        g.quadraticCurveTo(cx0 + cw - 1.2, py + 1.6, cx0 + cw - 1.0, py + 5.0);
        g.lineTo(cx0 + cw - 1.0, py + T);
        g.closePath();
        g.fillStyle = pg; g.fill();
        // 왼쪽 하이라이트 / 오른쪽 그늘 홈
        g.strokeStyle = 'rgba(204,210,216,0.36)'; g.lineWidth = 0.9;
        g.beginPath(); g.moveTo(cx0 + 1.8, py + T - 1); g.lineTo(cx0 + 1.8, py + 6); g.stroke();
        g.strokeStyle = 'rgba(6,8,10,0.85)'; g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(cx0 + cw - 0.6, py + 2); g.lineTo(cx0 + cw - 0.6, py + T); g.stroke();
        if (v > 0.55) {
          g.strokeStyle = 'rgba(10,12,14,0.5)'; g.lineWidth = 1;
          const cy2 = py + 8 + R() * (T - 14);
          g.beginPath(); g.moveTo(cx0 + 2, cy2); g.lineTo(cx0 + cw - 2, cy2 + (R() - 0.5) * 3); g.stroke();
        }
      }
      g.restore();
      // 위쪽이 바닥이면 밝은 능선 테두리
      if (isFloorAt(lay, x, y - 1)) {
        g.fillStyle = 'rgba(200,208,216,0.5)'; g.fillRect(px, py, T, 2);
        g.fillStyle = 'rgba(10,12,15,0.5)'; g.fillRect(px, py + 2, T, 1.5);
      }
      // 좌우 측면 음영
      if (isFloorAt(lay, x - 1, y)) { g.fillStyle = 'rgba(190,198,206,0.22)'; g.fillRect(px, py, 2, T); }
      if (isFloorAt(lay, x + 1, y)) { g.fillStyle = 'rgba(0,0,0,0.42)'; g.fillRect(px + T - 2.5, py, 2.5, T); }
      // 아래쪽이 바닥이면 절벽 밑단 + 바닥에 드리우는 짙은 그림자
      if (isFloorAt(lay, x, y + 1)) {
        const fg = g.createLinearGradient(0, py + T - 8, 0, py + T);
        fg.addColorStop(0, 'rgba(122,128,135,0.78)'); fg.addColorStop(1, 'rgba(22,25,29,0.95)');
        g.fillStyle = fg; g.fillRect(px, py + T - 8, T, 8);
        g.fillStyle = 'rgba(192,198,204,0.44)'; g.fillRect(px, py + T - 8, T, 1.5);
        const sg = g.createLinearGradient(0, py + T, 0, py + T + 16);
        sg.addColorStop(0, 'rgba(0,0,0,0.55)'); sg.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = sg; g.fillRect(px, py + T, T, 16);
      }
    }



    g.strokeStyle = 'rgba(170,180,190,0.32)'; g.lineWidth = 2;
    g.strokeRect(3, 3, MAP.ZW - 6, MAP.ZH - 6);
    g.strokeStyle = 'rgba(232,200,119,0.22)'; g.lineWidth = 1;
    g.strokeRect(6.5, 6.5, MAP.ZW - 13, MAP.ZH - 13);
    for (const k in MAP.ZONES) {
      if (k === 'battle') continue;
      const z = MAP.ZONES[k], zx = z.x * T, zy = z.y * T, zw = z.w * T, zh = z.h * T;
      g.strokeStyle = k === 'select' ? 'rgba(100,180,255,0.55)' : 'rgba(232,200,119,0.55)';
      g.lineWidth = 2.4;
      g.strokeRect(zx + 3, zy + 3, zw - 6, zh - 6);
      g.strokeStyle = 'rgba(8,12,18,0.8)'; g.lineWidth = 5;
      g.strokeRect(zx - 0.5, zy - 0.5, zw + 1, zh + 1);
      g.strokeStyle = k === 'select' ? 'rgba(100,180,255,0.55)' : 'rgba(232,200,119,0.55)';
      g.lineWidth = 2.4;
      g.strokeRect(zx + 3, zy + 3, zw - 6, zh - 6);
    }


    // ---- 3.5) 코너 정사각형 4섹터(1~4) — 어두운 올리브그린 10×10 패드 + 깔끔한 코너 테두리 + 1~4 번호 ----
    //   소용돌이 통로의 4개 코너에 10×10 정사각형 패드(5×5 유닛 슬롯)를 깔고, 큰 번호와 SECTOR N 을 스탬프처럼 그린다.
    (() => {
      const T = MAP.TILE;
      const secAt = (x, y) => (x >= 0 && y >= 0 && x < MAP.GX && y < MAP.GY) ? MAP_SECTOR[y][x] : 0;
      // 1) 섹터별 5×5 정사각형 영역 계산
      const boxes = {};
      for (let y = 0; y < MAP.GY; y++) for (let x = 0; x < MAP.GX; x++) {
        const s = secAt(x, y);
        if (s < 1 || s > 4) continue;
        const b = boxes[s] || (boxes[s] = { x0: x, x1: x, y0: y, y1: y });
        if (x < b.x0) b.x0 = x; if (x > b.x1) b.x1 = x;
        if (y < b.y0) b.y0 = y; if (y > b.y1) b.y1 = y;
      }
      g.save();
      for (const key of Object.keys(boxes)) {
        const b = boxes[key];
        const x0 = b.x0 * T, y0 = b.y0 * T, w = (b.x1 - b.x0 + 1) * T, h = (b.y1 - b.y0 + 1) * T;
        // 패드 바닥 — 어두운 녹회색/올리브그린 (사진 속 미니맵의 어두운 초록 네모)
        const pg = g.createLinearGradient(x0, y0, x0 + w, y0 + h);
        pg.addColorStop(0, '#3c4c2b'); pg.addColorStop(0.48, '#2f3d23'); pg.addColorStop(1, '#212b18');
        g.fillStyle = pg; g.fillRect(x0 + 1, y0 + 1, w - 2, h - 2);
        // 5×5 타일별 미세 음영·이음매 — 정사각형 칸이 또렷하게
        for (let ty = b.y0; ty <= b.y1; ty++) for (let tx = b.x0; tx <= b.x1; tx++) {
          const px = tx * T, py = ty * T;
          const shade = ((tx + ty) % 2 === 0) ? 'rgba(190,220,140,0.055)' : 'rgba(0,0,0,0.10)';
          g.fillStyle = shade; g.fillRect(px + 2, py + 2, T - 4, T - 4);
          g.strokeStyle = 'rgba(12,18,8,0.35)'; g.lineWidth = 1;
          g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
          // 잔디·이끼 질감 점
          const hv = ((tx * 37 + ty * 71) % 13) / 13;
          if (hv > 0.45) {
            g.fillStyle = 'rgba(150,190,105,0.16)';
            g.beginPath(); g.ellipse(px + 8 + hv * 15, py + 9 + (1 - hv) * 14, 4.5, 2.2, hv * 3, 0, Math.PI * 2); g.fill();
          }
        }
        // 2) 깔끔한 코너 테두리 — 어두운 홈 + 밝은 올리브 라인 + 코너 브래킷
        g.strokeStyle = 'rgba(8,12,6,0.88)'; g.lineWidth = 7;
        g.strokeRect(x0 + 3.5, y0 + 3.5, w - 7, h - 7);
        g.strokeStyle = '#9ccf6a'; g.lineWidth = 2.6;
        g.shadowColor = 'rgba(156,207,106,0.85)'; g.shadowBlur = 8;
        g.strokeRect(x0 + 3.5, y0 + 3.5, w - 7, h - 7);
        g.shadowBlur = 0;
        const bl = 22;
        g.strokeStyle = 'rgba(224,246,178,0.95)'; g.lineWidth = 3.2; g.lineCap = 'square';
        for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
          const cx = x0 + (dx > 0 ? 5 : w - 5), cy = y0 + (dy > 0 ? 5 : h - 5);
          g.beginPath(); g.moveTo(cx + dx * bl, cy); g.lineTo(cx, cy); g.lineTo(cx, cy + dy * bl); g.stroke();
        }
      }
      // 3) 큰 번호 1~4 + SECTOR N 표식 (스텐실 느낌: 진한 외곽선 + 밝은 연두 채움)
      for (const L of MAP_SECTOR_LABELS) {
        g.save();
        g.translate(L.x, L.y);
        if (L.rot) g.rotate(L.rot);
        g.textAlign = 'center'; g.textBaseline = 'middle';
        g.lineJoin = 'round';
        // 큰 번호 (10×10 패드에 맞춰 크게)
        g.font = "900 112px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        g.strokeStyle = 'rgba(8,12,6,0.92)'; g.lineWidth = 14;
        g.strokeText(L.num, 0, -14);
        g.fillStyle = 'rgba(220,242,176,0.96)';
        g.fillText(L.num, 0, -14);
        // 작은 SECTOR N 라벨
        g.font = "800 20px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        try { g.letterSpacing = '2px'; } catch (e) { }
        g.strokeStyle = 'rgba(8,12,6,0.88)'; g.lineWidth = 6;
        g.strokeText(L.text, 0, 66);
        g.fillStyle = 'rgba(206,232,160,0.92)';
        g.fillText(L.text, 0, 66);
        g.restore();
      }
      g.restore();
    })();


    // ---- 3.6) 💠 유닛 선택 구역 — 전체 맵 사진의 1|2 / 3|4 초록 패드 ----
    (() => {
      const S = MAP.ZONES.select;
      for (let sec = 1; sec <= 4; sec++) {
        const po = selectPadOrigin(sec);
        const x0 = po.x * T, y0 = po.y * T, w = 11 * T, h = 11 * T;
        const pg = g.createLinearGradient(x0, y0, x0 + w, y0 + h);
        pg.addColorStop(0, '#2c4a30'); pg.addColorStop(0.5, '#213a26'); pg.addColorStop(1, '#16281a');
        g.fillStyle = pg; g.fillRect(x0 + 1, y0 + 1, w - 2, h - 2);
        for (let ty = 0; ty < 11; ty++) for (let tx = 0; tx < 11; tx++) {
          const px = x0 + tx * T, py = y0 + ty * T;
          g.fillStyle = ((tx + ty) % 2 === 0) ? 'rgba(150,230,160,0.05)' : 'rgba(0,0,0,0.10)';
          g.fillRect(px + 2, py + 2, T - 4, T - 4);
          g.strokeStyle = 'rgba(8,16,8,0.35)'; g.lineWidth = 1;
          g.strokeRect(px + 0.5, py + 0.5, T - 1, T - 1);
        }
        g.strokeStyle = 'rgba(6,12,6,0.9)'; g.lineWidth = 7;
        g.strokeRect(x0 + 3.5, y0 + 3.5, w - 7, h - 7);
        g.strokeStyle = '#9ccf6a'; g.lineWidth = 2.6;
        g.shadowColor = 'rgba(156,207,106,0.85)'; g.shadowBlur = 8;
        g.strokeRect(x0 + 3.5, y0 + 3.5, w - 7, h - 7);
        g.shadowBlur = 0;
        const bl = 24;
        g.strokeStyle = 'rgba(224,246,178,0.95)'; g.lineWidth = 3.2; g.lineCap = 'square';
        for (const [dx, dy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
          const cx = x0 + (dx > 0 ? 5 : w - 5), cy = y0 + (dy > 0 ? 5 : h - 5);
          g.beginPath(); g.moveTo(cx + dx * bl, cy); g.lineTo(cx, cy); g.lineTo(cx, cy + dy * bl); g.stroke();
        }
        g.save();
        g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
        g.font = "900 128px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        g.strokeStyle = 'rgba(6,12,6,0.9)'; g.lineWidth = 14;
        g.strokeText(String(sec), x0 + w / 2, y0 + h / 2 - 6);
        g.fillStyle = 'rgba(168,214,118,0.30)';
        g.fillText(String(sec), x0 + w / 2, y0 + h / 2 - 6);
        g.font = "800 16px 'Malgun Gothic','Segoe UI',Arial,sans-serif";
        g.strokeStyle = 'rgba(6,12,6,0.88)'; g.lineWidth = 5;
        g.strokeText(sec + '구역', x0 + w / 2, y0 + h - 22);
        g.fillStyle = 'rgba(210,238,170,0.92)';
        g.fillText(sec + '구역', x0 + w / 2, y0 + h - 22);
        g.restore();
      }
    })();

    // ---- 3.7) 🏛️ 업그레이드 건물 구역 — 건물 발판 ----
    (() => {
      for (let i = 0; i < 4; i++) {
        const p = bldPos(i);
        g.save();
        g.strokeStyle = 'rgba(232,200,119,0.38)'; g.lineWidth = 2;
        g.setLineDash([8, 6]);
        g.beginPath(); g.ellipse(p.x, p.y + 30, 84, 36, 0, 0, TAU); g.stroke();
        g.restore();
      }
    })();

    // ---- 4) 왼쪽 위 끝 입구(스폰) / 중앙 안쪽 코어(생명 건물) 바닥 표시 ----
    const sx = (SPAWN_TILE[0] + 0.5) * T, sy = (SPAWN_TILE[1] + 0.5) * T;
    const rg = g.createRadialGradient(sx + 18, sy + 20, 2, sx + 18, sy + 20, 80);
    rg.addColorStop(0, 'rgba(210,60,40,0.34)'); rg.addColorStop(1, 'rgba(120,20,10,0)');
    g.fillStyle = rg; g.beginPath(); g.arc(sx + 18, sy + 20, 80, 0, TAU); g.fill();
    // 입구 해저드 바 (왼쪽 위 끝 모서리) — 경계 스트라이프
    for (let i = 0; i < 5; i++) {
      g.fillStyle = i % 2 ? 'rgba(235,80,50,0.78)' : 'rgba(24,14,10,0.88)';
      g.fillRect(1, sy + 18 + i * 6, 7, 6);
    }
    // 진행 방향 화살표 (입구 → 동쪽)
    g.strokeStyle = 'rgba(255,150,110,0.6)'; g.lineWidth = 2;
    for (let i = 0; i < 2; i++) {
      const ax = sx + 16 + i * 8;
      g.beginPath(); g.moveTo(ax, sy - 7); g.lineTo(ax + 5, sy); g.lineTo(ax, sy + 7); g.stroke();
    }
    const ex = (EXIT_TILE[0] + 0.5) * T, ey = (EXIT_TILE[1] + 0.5) * T;
    const eg = g.createRadialGradient(ex, ey, 4, ex, ey, 92);
    eg.addColorStop(0, 'rgba(60,170,255,0.34)'); eg.addColorStop(0.55, 'rgba(40,110,220,0.14)'); eg.addColorStop(1, 'rgba(20,60,140,0)');
    g.fillStyle = eg; g.beginPath(); g.arc(ex, ey, 92, 0, TAU); g.fill();
    for (let i = 1; i <= 3; i++) {
      g.strokeStyle = `rgba(110,210,255,${0.42 - i * 0.1})`; g.lineWidth = 2;
      g.beginPath(); g.arc(ex, ey, 12 * i, 0, TAU); g.stroke();
    }
    g.strokeStyle = 'rgba(150,230,255,0.5)'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(ex - 18, ey); g.lineTo(ex - 8, ey); g.moveTo(ex + 8, ey); g.lineTo(ex + 18, ey);
    g.moveTo(ex, ey - 18); g.lineTo(ex, ey - 8); g.moveTo(ex, ey + 8); g.lineTo(ex, ey + 18); g.stroke();


    terrain = c;

    // ---- 미니맵용 미니 캔버스 3장 (구역별) ----
    terrainMini = { battle: makeMini('battle'), upgrade: makeMini('upgrade'), select: makeMini('select') };
  }

  /** 구역별 미니맵 이미지 (미니맵 3패널에 사용) */
  function makeMini(zoneName) {
    const Z = MAP.ZONES[zoneName];
    const sc = 5;
    const mw = Z.w * sc, mh = Z.h * sc;
    const mm = mk(mw, mh);
    const gg = mm.g;
    gg.fillStyle = '#070b12'; gg.fillRect(0, 0, mw, mh);
    if (zoneName === 'battle') {
      for (let y = 0; y < Z.h; y++) for (let x = 0; x < Z.w; x++) {
        const ch = MAP_LAYOUT[y][x];
        const sec = MAP_SECTOR[y][x];
        if (ch === '#') gg.fillStyle = '#1c2126';
        else if (sec >= 1 && sec <= 4) gg.fillStyle = ((x * 61 + y * 113) % 7 === 0) ? '#24502c' : '#2e5c35';
        else gg.fillStyle = ((x * 61 + y * 113) % 7 === 0) ? '#84878a' : '#8f9294';
        gg.fillRect(x * sc, y * sc, sc, sc);
      }
      gg.strokeStyle = 'rgba(156,207,106,0.95)'; gg.lineWidth = 1.2;
      const secAt = (xx, yy) => (xx >= 0 && yy >= 0 && xx < Z.w && yy < Z.h) ? MAP_SECTOR[yy][xx] : 0;
      for (let y = 0; y < Z.h; y++) for (let x = 0; x < Z.w; x++) {
        const sec = MAP_SECTOR[y][x];
        if (sec < 1) continue;
        if (secAt(x - 1, y) !== sec) { gg.beginPath(); gg.moveTo(x * sc + 0.5, y * sc); gg.lineTo(x * sc + 0.5, (y + 1) * sc); gg.stroke(); }
        if (secAt(x + 1, y) !== sec) { gg.beginPath(); gg.moveTo((x + 1) * sc - 0.5, y * sc); gg.lineTo((x + 1) * sc - 0.5, (y + 1) * sc); gg.stroke(); }
        if (secAt(x, y - 1) !== sec) { gg.beginPath(); gg.moveTo(x * sc, y * sc + 0.5); gg.lineTo((x + 1) * sc, y * sc + 0.5); gg.stroke(); }
        if (secAt(x, y + 1) !== sec) { gg.beginPath(); gg.moveTo(x * sc, (y + 1) * sc - 0.5); gg.lineTo((x + 1) * sc, (y + 1) * sc - 0.5); gg.stroke(); }
      }
      gg.fillStyle = '#b06aff'; gg.fillRect(MAP.SPAWN[0] * sc - 1, MAP.SPAWN[1] * sc - 1, sc + 2, sc + 2);
      gg.fillStyle = '#5ae0ff'; gg.fillRect(MAP.EXIT[0] * sc, MAP.EXIT[1] * sc, sc, sc);
    } else if (zoneName === 'select') {
      for (let y = 0; y < Z.h; y++) for (let x = 0; x < Z.w; x++) {
        const border = (x === 0 || x === Z.w - 1 || y === 0 || y === Z.h - 1);
        gg.fillStyle = border ? '#1a2533' : '#233042';
        gg.fillRect(x * sc, y * sc, sc, sc);
      }
      for (let sec = 1; sec <= 4; sec++) {
        const po = SELECT_PADS[sec];
        gg.fillStyle = '#214a2a';
        gg.fillRect(po.x * sc, po.y * sc, 11 * sc, 11 * sc);
        gg.strokeStyle = 'rgba(156,207,106,0.95)'; gg.lineWidth = 1.4;
        gg.strokeRect(po.x * sc + 0.5, po.y * sc + 0.5, 11 * sc - 1, 11 * sc - 1);
        gg.fillStyle = 'rgba(210,238,170,0.9)';
        gg.font = "bold 11px monospace"; gg.textAlign = 'center'; gg.textBaseline = 'middle';
        gg.fillText(String(sec), (po.x + 5.5) * sc, (po.y + 5.5) * sc);
      }
    } else {
      for (let y = 0; y < Z.h; y++) for (let x = 0; x < Z.w; x++) {
        const border = (x === 0 || x === Z.w - 1 || y === 0 || y === Z.h - 1);
        gg.fillStyle = border ? '#1c1914' : '#332e26';
        gg.fillRect(x * sc, y * sc, sc, sc);
      }
      const cols = ['#d0764a', '#8fd06a', '#6fc8ff', '#ffe08a'];
      for (let i = 0; i < 4; i++) {
        const p = bldPos(i);
        gg.fillStyle = cols[i];
        gg.beginPath(); gg.arc((p.x / 32 - Z.x) * sc, (p.y / 32 - Z.y) * sc, 4.5, 0, Math.PI * 2); gg.fill();
      }
    }
    gg.strokeStyle = 'rgba(120,150,180,0.45)'; gg.lineWidth = 1;
    gg.strokeRect(0.5, 0.5, mw - 1, mh - 1);
    return mm.c;
  }

  /** 행군 방향 안내 — 회색 전장 위에 옅은 길 자국과 따뜻한 점선·화살표만 그린다 (붉은 트랙 없음) */
  function drawPath(ctx, path, time) {
    if (!path || path.length < 2) return;
    const P = path.map(p => [p[0] * TILE, p[1] * TILE]);
    ctx.save();
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    const trace = () => {
      ctx.beginPath(); ctx.moveTo(P[0][0], P[0][1]);
      for (let i = 1; i < P.length; i++) ctx.lineTo(P[i][0], P[i][1]);
    };
    // 1) 다져진 길 자국 (아주 옅은 먼지색 — 10칸 통로 폭에 맞춰 넓게)
    ctx.strokeStyle = 'rgba(52,54,56,0.16)'; ctx.lineWidth = 46; trace(); ctx.stroke();
    // 2) 행군 방향 안내 점선
    ctx.setLineDash([5, 13]);
    ctx.lineDashOffset = -((time * 30) % 18);
    ctx.strokeStyle = 'rgba(255,236,186,0.62)'; ctx.lineWidth = 2.2; ctx.lineCap = 'round';
    trace(); ctx.stroke();
    ctx.setLineDash([]);
    // 3) 방향 화살표
    for (let i = 3; i < P.length - 1; i += 7) {
      const [ax, ay] = P[i], [bx, by] = P[i + 1];
      const dx = bx - ax, dy = by - ay, L = Math.hypot(dx, dy) || 1;
      const ux = dx / L, uy = dy / L;
      const cx = ax + dx * 0.5, cy = ay + dy * 0.5;
      poly(ctx, [[cx + ux * 7, cy + uy * 7], [cx - uy * 5 - ux * 2, cy + ux * 5 - uy * 2],
        [cx + uy * 5 - ux * 2, cy - ux * 5 - uy * 2]], 'rgba(255,242,208,0.72)');
    }
    ctx.restore();
  }

  /** 입구 비콘 */
  function drawEntrance(ctx, x, y, time) {
    const pulse = 0.6 + Math.sin(time * 2.6) * 0.2;
    ctx.save();
    const gr = rgrad(ctx, x, y, 2, 34, [[0, `rgba(255,90,50,${0.35 * pulse})`], [1, 'rgba(120,20,10,0)']]);
    ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(x, y, 34, 0, TAU); ctx.fill();
    ell(ctx, x, y, 15, 9, 0, 'rgba(0,0,0,0.5)');
    orb(ctx, x, y, 13.5, 8, '#3a1c1c', { hi: '#7a3a2e', lo: '#1a0a0a' });
    ell(ctx, x, y, 10.5, 5.8, 0, '#120607');
    for (let i = 0; i < 3; i++) {
      const r = 4 + i * 3 + Math.sin(time * 2 + i) * 1.2;
      ctx.strokeStyle = `rgba(255,130,80,${0.6 - i * 0.14})`; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.ellipse(x, y, r, r * 0.62, time * 0.4 + i, 0, TAU); ctx.stroke();
    }
    glow(ctx, x, y, 14, 'rgba(255,110,60,0.45)');
    poly(ctx, [[x - 6, y - 2], [x + 8, y - 10], [x + 8, y - 2]], 'rgba(255,160,100,0.9)');
    ctx.restore();
  }

  // =====================================================================
  // 유닛 스프라이트
  // =====================================================================
  const AD_HOC = {
    kerrigan: { w: 36, h: 40, pw: 34, ph: 38, bar: 36, fly: 1, race: 'zerg', name: '케리건' },
    rayner: { w: 26, h: 34, pw: 20, ph: 26, bar: 22, fly: 0, race: 'terran', name: '짐 레이너' },
    tank: { w: 34, h: 38, pw: 34, ph: 30, bar: 30, fly: 0, race: 'terran', name: '시즈 탱크' },
    lurker: { w: 32, h: 26, pw: 32, ph: 24, bar: 28, fly: 0, race: 'zerg', name: '러커' },
  };
  function dimsOf(T) { return MSPR[T] || AD_HOC[T] || { w: 26, h: 21, pw: 16, ph: 13, bar: 18, fly: 0, race: 'zerg' }; }
  /** 원작 스프라이트 정사각 박스 크기(px) — 벡터 폴백 크기와 같은 시각 크기 */
  function sprBox(D) { return Math.max(D.pw, D.ph) * PIX * (D.sc || 1); }

  const ALLY_SPR = {
    // 저그
    zergling: { type: 'zergling' }, hydralisk: { type: 'hydralisk' }, mutalisk: { type: 'mutalisk' },
    guardian: { type: 'guardian' }, torrasque: { type: 'torrasque' }, kerrigan: { type: 'kerrigan' },
    lurker: { type: 'lurker' },
    // 테란
    marine: { type: 'marine' }, firebat: { type: 'firebat' }, vulture: { type: 'vulture' },
    goliath: { type: 'goliath' }, tank: { type: 'tank' }, ghost: { type: 'ghost' },
    rayner: { type: 'rayner' }, battlecruiser: { type: 'battlecruiser' },
    // 프로토스
    zealot: { type: 'zealot' }, dragoon: { type: 'dragoon' }, hightemplar: { type: 'hightemplar' },
    darktemplar: { type: 'darktemplar' }, archon: { type: 'archon' }, reaver: { type: 'reaver' },
  };

  function typeSprite(type, fr) {
    const sk = sprKey(type);
    if (hasSprite(sk)) return animFrame(sk, fr);        // 원작 스프라이트(멀티프레임 시트) 우선
    if (sk !== type && hasSprite(sk)) return animFrame(sk, fr);
    const D = dimsOf(type);
    const key = 'u_' + type + '_' + fr;
    let cv = cache.get(key);
    if (!cv) cv = sprite(key, D.w, D.h, (g, w, h) => drawUnitBody(g, sk, w, h, fr), D.pw, D.ph);
    return cv;
  }
  function allySprite(key, fr) {
    const A = ALLY_SPR[key] || ALLY_SPR.zergling;
    if (hasSprite(A.type)) return animFrame(A.type, fr);
    const ck = 'a_' + key + '_' + fr;
    let cv = cache.get(ck);
    if (!cv) {
      const D = dimsOf(A.type);
      cv = sprite('ab_' + key + '_' + fr, D.w, D.h, (g, w, h) => drawUnitBody(g, A.type, w, h, fr), D.pw, D.ph);
      cache.set(ck, cv);
    }
    return cv;
  }
  function unitSprite(ti, fr) { return typeSprite(MTYPES[ti], fr); }
  /** 몬스터 기본 스프라이트 박스(px, 배율 1 기준) — 화면 크기에 맞춘 축소 계산용 */
  function monsterBox(ti) {
    const M = MSPR[MTYPES[ti]] || { pw: 16, ph: 13 };
    return Math.max(M.pw, M.ph) * PIX * (M.sc || 1);
  }

  /** 아군 유닛 크기(px) — HUD 아이콘/와이어 스케일 계산용 */
  function allySize(key) {
    const A = ALLY_SPR[key] || ALLY_SPR.zergling;
    return sprBox(dimsOf(A.type));
  }

  /** 원작 스프라이트를 모션(기울기·바운스·반동·좌우반전)과 함께 그린다 (하단 중앙 기준) */
  function blitSprite(ctx, img, x, y, w, h, flip, rot, sc) {
    ctx.save();
    ctx.translate(x, y);
    if (rot && (rot > 0.013 || rot < -0.013)) ctx.rotate(rot);
    const k = sc || 1;
    if (flip) ctx.scale(-k, k); else ctx.scale(k, k);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(img, -w / 2, -h, w, h);
    ctx.restore();
  }

  function drawAlly(ctx, key, x, y, time, aim, recoil, vsc) {
    const A = ALLY_SPR[key] || ALLY_SPR.zergling;
    if (A.tower != null) {
      drawTower(ctx, A.tower, x, y, time, { aim: aim != null ? aim : -1.2, fa: -99 });
      return;
    }
    const D = dimsOf(A.type);
    const hover = D.fly || A.type === 'archon' || A.type === 'kerrigan' || A.type === 'hero_archon';
    const seed = x * 0.031 + y * 0.017;
    const fr = ((Math.floor(time * (hover ? 10 : 6) + seed) % NF) + NF) % NF;
    const useSpr = hasSprite(A.type);
    const aFr = useSpr ? animIdx(A.type, time, seed * 1.7) : fr;
    const spr = useSpr ? animFrame(A.type, aFr) : allySprite(key, fr);
    const vk = vsc || 1;                       // 시각 스케일 상한(작은 화면에서 대형 유닛 축소)
    const box = sprBox(D) * vk;
    const w = (useSpr ? box : D.pw * PIX * vk), h = (useSpr ? box : D.ph * PIX * vk);
    const rc = Math.max(0, recoil || 0);
    // 조준 벡터(aim)의 좌우와 원본 스프라이트의 기본 방향을 맞춰 정확히 반전한다
    const faceRight = aim == null ? true : Math.cos(aim) >= -0.05;
    const flip = useSpr ? flipFor(A.type, faceRight) : !faceRight;   // 벡터 폴백은 오른쪽이 기본
    const rearRight = !faceRight;                                    // 후미(엔진)가 오른쪽에 있는지
    const bob = hover ? Math.sin(time * 2.6 + x * 0.05) * 1.8 : Math.sin(time * 3.1 + seed) * 0.55;
    const tilt = hover ? Math.sin(time * 1.9 + seed * 2.3) * 0.045 : Math.sin(time * 3.1 + seed) * 0.022;
    // 공격 반동: 조준 반대쪽으로 살짝 밀림 + 몸이 팝
    const ox = rc ? -Math.cos(aim || 0) * 3.4 * rc : 0;
    const oy = rc ? -Math.sin(aim || 0) * 1.4 * rc : 0;
    const pop = 1 + rc * 0.07;
    const drawX = x + ox, drawY = y + bob + oy;
    groundShadow(ctx, x, y + 1 + (hover ? 6 : 0), (useSpr ? w * 0.34 : w * 0.42), (useSpr ? h * 0.1 : h * 0.16), hover ? 0.3 : 0.44);
    // 아군 발밑 링(따뜻한 모래색) — 유닛이 어느 바닥 위에 서 있는지 표시
    ctx.save();
    ctx.strokeStyle = 'rgba(255,226,160,0.55)'; ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.ellipse(x, y + 1, (useSpr ? w * 0.34 : w * 0.4), (useSpr ? h * 0.1 : h * 0.14), 0, 0, TAU); ctx.stroke();
    ctx.strokeStyle = 'rgba(150,115,50,0.22)'; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.ellipse(x, y + 1, (useSpr ? w * 0.34 : w * 0.4), (useSpr ? h * 0.1 : h * 0.14), 0, 0, TAU); ctx.stroke();
    ctx.restore();
    // 사이오닉/영웅 오라
    const auraCol = A.type === 'kerrigan' ? 'rgba(200,100,255,0.34)' : A.type === 'hero_archon' ? 'rgba(255,215,120,0.45)' : A.type === 'archon' ? 'rgba(120,200,255,0.42)' : null;
    if (auraCol) {
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const p = 0.85 + Math.sin(time * 4 + x * 0.1) * 0.15;
      ctx.fillStyle = rgrad(ctx, x, y - h * 0.52 + bob, 1, w * 0.62 * p, [[0, auraCol], [1, 'rgba(40,90,200,0)']]);
      ctx.beginPath(); ctx.arc(x, y - h * 0.52 + bob, w * 0.62 * p, 0, TAU); ctx.fill();
      ctx.restore();
    }
    if (useSpr) {
      // 호버 추진/부유 글로우
      if (hover && A.type !== 'battlecruiser' && !auraCol) {
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        const p = 0.7 + Math.sin(time * 5 + seed) * 0.3;
        ctx.fillStyle = rgrad(ctx, x, y - 2, 1, w * 0.22 * p, [[0, 'rgba(140,230,255,0.42)'], [1, 'rgba(40,110,220,0)']]);
        ctx.beginPath(); ctx.ellipse(x, y - 2, w * 0.22 * p, w * 0.08 * p, 0, 0, TAU); ctx.fill();
        ctx.restore();
      }
      blitSprite(ctx, spr, drawX, drawY, w, h, flip, tilt + (rc ? rc * 0.05 * (faceRight ? -1 : 1) : 0), pop);
      if (A.type === 'battlecruiser') engineGlow(ctx, drawX, drawY, w, h * 0.45, time, rearRight);
    } else {
      blit(ctx, spr, drawX, drawY, w, h, flip);
      if (A.type === 'battlecruiser') engineGlow(ctx, drawX, drawY, w, h, time, rearRight);
    }
  }

  // ------------------------------------------------------------ 유닛 몸체
  function drawUnitBody(g, T, w, h, fr) {
    const ph = (fr / NF) * TAU;
    switch (T) {
      case 'zergling': return uZergling(g, w, h, fr, ph);
      case 'marine': return uMarine(g, w, h, fr, ph);
      case 'rayner': return uMarine(g, w, h, fr, ph, true);
      case 'zealot': return uZealot(g, w, h, fr, ph);
      case 'firebat': return uFirebat(g, w, h, fr, ph);
      case 'reaver': return uReaver(g, w, h, fr, ph);
      case 'hydralisk': return uHydralisk(g, w, h, fr, ph);
      case 'dragoon': return uDragoon(g, w, h, fr, ph);
      case 'vulture': return uVulture(g, w, h, fr, ph);
      case 'scourge': return uScourge(g, w, h, fr, ph);
      case 'mutalisk': return uMutalisk(g, w, h, fr, ph);
      case 'ghost': return uGhost(g, w, h, fr, ph);
      case 'darktemplar': return uDarkTemplar(g, w, h, fr, ph);
      case 'goliath': return uGoliath(g, w, h, fr, ph);
      case 'siegetank': return uSiegeTank(g, w, h, fr, ph);
      case 'hightemplar': return uHighTemplar(g, w, h, fr, ph);
      case 'ultralisk': return uUltralisk(g, w, h, fr, ph, false);
      case 'torrasque': return uUltralisk(g, w, h, fr, ph, true);
      case 'archon': return uArchon(g, w, h, fr, ph, false);
      case 'hero_archon': return uArchon(g, w, h, fr, ph, true);
      case 'guardian': return uGuardian(g, w, h, fr, ph);
      case 'kerrigan': return uKerrigan(g, w, h, fr, ph);
      case 'battlecruiser': return uBattlecruiser(g, w, h, fr, ph);
    }
  }

  // ---- 저글링: 4족 갑각 소형 맹수 ----
  function uZergling(g, w, h, fr, ph) {
    const gy = h - 1.6, cx = 13.2, cy = 12.2;
    const stride = Math.sin(ph) * 2.1;
    // 꼬리
    const tw = Math.sin(ph + 1.1) * 1.6;
    limb(g, cx + 6.5, cy + 1.5, cx + 11.5, cy - 0.5 + tw * 0.4, cx + 11.2, cy - 6.2 + tw, 2.6, 0.8, '#5a2d52');
    blade(g, cx + 11, cy - 5.5 + tw, cx + 12.4, cy - 8.2 + tw, cx + 10.2, cy - 10.8 + tw, 2.2, '#a46a9c', '#f0d0ea');
    // 먼 쪽 다리 2개 (어둡게)
    const legsBack = [[9.2, 5.4, 1], [16.6, 5.2, -1]];
    legsBack.forEach(([lx, ly, s], i) => {
      const k = Math.sin(ph + i * Math.PI + 0.6) * 2.0;
      limb(g, lx, cy + 3.4, lx - 1.2 + k * 0.5, cy + 5.4, lx + k * 0.9 - 0.5, gy - 1.1, 2.0, 1.0, '#3a2036');
      line(g, lx + k * 0.9 - 0.5, gy - 1.2, lx + k * 0.9 - 1.6, gy, '#d9c7a8', 1.0);
    });
    // 몸통 (다층 갑각)
    orb(g, cx, cy, 7.6, 5.4, '#6c3a64', { rot: -0.08, hi: '#c084b8', lo: '#3a1c3a', rim: 'rgba(255,150,210,0.45)', spec: 'rgba(255,230,250,0.5)' });
    // 등판 갑각 조각 3겹
    plate(g, [[cx - 5.6, cy - 2.4], [cx - 2.2, cy - 5.8], [cx + 3.4, cy - 5.6], [cx + 6.8, cy - 2.6], [cx + 2.2, cy - 1.4], [cx - 3.2, cy - 1.2]], '#8a4c7e', { hi: '#d49ac8', lo: '#4c2550', hl: 'rgba(255,220,250,0.55)' });
    plate(g, [[cx - 2.8, cy - 3.6], [cx + 0.4, cy - 6.4], [cx + 4.8, cy - 5.2], [cx + 2.6, cy - 2.8]], '#a2609a', { hi: '#e6b6dc', lo: '#5a2c5e', line: 'rgba(20,8,24,0.5)' });
    // 배(밝은 살색)
    ell(g, cx - 0.6, cy + 2.6, 4.8, 2.3, 0.05, 'rgba(170,96,110,0.85)');
    // 등 가시
    for (let i = 0; i < 4; i++) {
      const sx = cx - 3.4 + i * 2.5, sy = cy - 6.2 + Math.abs(i - 1.5) * 0.5;
      spike(g, sx, sy + 1.2, sx - 0.6, sy - 3.4, 2.3, '#d9c7a8');
    }
    // 앞다리 2개 (교차 보행)
    const legsFront = [[9.6, 1], [17.4, -1]];
    legsFront.forEach(([lx, s], i) => {
      const k = Math.sin(ph + i * Math.PI) * 2.4;
      limb(g, lx, cy + 3.2, lx + s * 1.6 + k * 0.6, cy + 5.4, lx + k - s * 0.4, gy - 1.2, 2.3, 1.1, '#804a74');
      line(g, lx + k - s * 0.4, gy - 1.3, lx + k - s * 0.4 - 1.4, gy, '#f0e2c4', 1.1);
    });
    // 머리 (왼쪽) — 갑주 두개골 + 발광 눈 + 낫 발톱
    plate(g, [[cx - 4.4, cy - 1.6], [cx - 8.2, cy - 3.8], [cx - 12.4, cy - 1.4], [cx - 11.2, cy + 2.2], [cx - 6.4, cy + 3.0]], '#7c426e', { hi: '#d29ac4', lo: '#3d1e3a', hl: 'rgba(255,220,250,0.5)' });
    // 두개골 윗 능선
    plate(g, [[cx - 6.2, cy - 2.6], [cx - 9.6, cy - 4.6], [cx - 11.4, cy - 2.4], [cx - 8.2, cy - 1.2]], '#a4669c', { hi: '#eec0e4', lo: '#5c2e60', lw: 0.5 });
    // 턱 / 이빨
    blade(g, cx - 10.2, cy + 1.0, cx - 12.6, cy + 2.4, cx - 14.6, cy + 3.6, 1.8, '#e6d8b8', '#fff8e8');
    blade(g, cx - 9.4, cy + 2.2, cx - 12.0, cy + 3.6, cx - 13.4, cy + 5.4, 1.4, '#d6c6a2', '#fff8e8');
    eye(g, cx - 9.2, cy - 1.4, 1.15, '#ffb347');
    // 앞 낫 발톱 2개 (공격 자세로 살짝 흔들)
    const sw = Math.sin(ph + 0.8) * 1.2;
    blade(g, cx - 4.6, cy + 2.4, cx - 8.4, cy + 5.4 + sw, cx - 11.8, cy + 4.0 + sw, 2.2, '#e2d2b0', '#fffbe8');
    blade(g, cx - 2.6, cy + 3.0, cx - 5.6, cy + 6.4 - sw, cx - 8.8, cy + 5.8 - sw, 1.8, '#cdbc98', '#fffbe8');
  }

  // ---- 테란 보병 (마린 / 짐 레이너) ----
  function uMarine(g, w, h, fr, ph, hero) {
    const cx = w * 0.5, gy = h - 1.6;
    const bob = Math.sin(ph * 2) * 0.35;
    const stride = Math.sin(ph) * 2.2;
    const armor = hero ? '#b0562c' : '#3f6ea8';
    const armorHi = hero ? '#ffb46a' : '#9fd0ff';
    const armorLo = hero ? '#4a1e10' : '#16283f';
    // 다리 (원통형 장갑 + 무릎 패드 + 부츠)
    for (const s of [-1, 1]) {
      const k = s * stride;
      const lx = cx + s * 3.3;
      limb(g, lx, gy - 12.5, lx + s * 1.1 + k * 0.5, gy - 6.5, lx + k * 0.7, gy - 1.2, 4.6, 3.6, shade(armor, -0.12), { hi: armorHi });
      // 무릎 패드
      orb(g, lx + s * 0.9 + k * 0.5, gy - 7.0, 2.5, 2.1, shade(armor, 0.1), { hi: armorHi, lo: armorLo });
      // 부츠
      plate(g, [[lx + k * 0.7 - 3.0, gy - 3.4], [lx + k * 0.7 + 3.2, gy - 3.4], [lx + k * 0.7 + 3.8, gy - 0.4], [lx + k * 0.7 - 3.2, gy - 0.4]], '#26323e', { hi: '#6d7f92', lo: '#10161c' });
    }
    // 골반/허리
    plate(g, [[cx - 4.6, gy - 13.6], [cx + 4.6, gy - 13.6], [cx + 3.8, gy - 10.6], [cx - 3.8, gy - 10.6]], '#2b3f55', { hi: '#7598bc', lo: '#14202d' });
    // 등 뒤 추진 팩 (원통)
    cyl(g, cx - 5.2, gy - 22.6 + bob, 5.2, 9.4, '#4a5a6a', { hi: '#b6cade' });
    g.fillStyle = 'rgba(120,210,255,0.8)';
    g.fillRect(cx - 6.9, gy - 17.2 + bob, 1.3, 3.4); g.fillRect(cx - 5.0, gy - 17.2 + bob, 1.3, 3.4);
    glow(g, cx - 5.6, gy - 14.6 + bob, 4.5, 'rgba(110,200,255,0.5)');
    // 몸통 갑주 (가슴판)
    plate(g, [[cx - 5.2, gy - 13.8 + bob], [cx - 6.0, gy - 21.4 + bob], [cx - 3.8, gy - 24.4 + bob], [cx + 3.8, gy - 24.4 + bob], [cx + 6.0, gy - 21.4 + bob], [cx + 5.2, gy - 13.8 + bob]], armor, { hi: armorHi, lo: armorLo, hl: 'rgba(255,255,255,0.55)' });
    // 가슴 판 중앙 리브 + 발광 밸브
    plate(g, [[cx - 3.4, gy - 21.8 + bob], [cx, gy - 23.2 + bob], [cx + 3.4, gy - 21.8 + bob], [cx + 2.6, gy - 15.6 + bob], [cx - 2.6, gy - 15.6 + bob]], shade(armor, 0.16), { hi: armorHi, lo: armorLo, lw: 0.55 });
    orb(g, cx, gy - 18.8 + bob, 1.5, 1.5, hero ? '#ffd27a' : '#7fe6ff', { hi: '#ffffff', lo: shade(hero ? '#ffd27a' : '#7fe6ff', -0.3), line: false });
    glow(g, cx, gy - 18.8 + bob, 4.4, rgba(hero ? '#ffd27a' : '#7fe6ff', 0.55));
    // 어깨 패드 (구형)
    orb(g, cx - 6.6, gy - 22.6 + bob, 3.9, 3.5, shade(armor, 0.08), { hi: armorHi, lo: armorLo, rim: rgba(armorHi, 0.5) });
    orb(g, cx + 6.6, gy - 22.6 + bob, 3.9, 3.5, shade(armor, 0.08), { hi: armorHi, lo: armorLo, rim: rgba(armorHi, 0.5) });
    // 팔 + 라이플 (오른쪽으로 겨눔)
    limb(g, cx - 5.8, gy - 20.4 + bob, cx - 7.4, gy - 16.2 + bob, cx - 1.6, gy - 15.4 + bob, 3.2, 2.6, shade(armor, -0.08));
    limb(g, cx + 5.8, gy - 20.4 + bob, cx + 7.6, gy - 17.0 + bob, cx + 5.4, gy - 15.6 + bob, 3.2, 2.6, shade(armor, -0.08));
    // 라이플 본체
    plate(g, [[cx - 2.2, gy - 18.0 + bob], [cx + 10.6, gy - 18.4 + bob], [cx + 10.8, gy - 15.8 + bob], [cx - 2.0, gy - 15.4 + bob]], '#2a343e', { hi: '#93a6b8', lo: '#0f151b' });
    plate(g, [[cx + 2.4, gy - 19.2 + bob], [cx + 6.2, gy - 19.2 + bob], [cx + 6.2, gy - 16.6 + bob], [cx + 2.4, gy - 16.6 + bob]], '#4a5c6e', { hi: '#c2d6e8', lo: '#202b36', lw: 0.5 });
    // 총구 + 발광
    plate(g, [[cx + 10.4, gy - 18.2 + bob], [cx + 11.4, gy - 18.0 + bob], [cx + 11.4, gy - 16.2 + bob], [cx + 10.4, gy - 16.0 + bob]], '#10161c');
    if (fr === 2 || fr === 3 || fr === 6) glow(g, cx + 12.4, gy - 17.1 + bob, 4.2, 'rgba(150,225,255,0.85)');
    // 헬멧 (구형) + 바이저
    orb(g, cx, gy - 26.4 + bob, 4.1, 4.2, shade(armor, 0.06), { hi: armorHi, lo: armorLo, rim: rgba(armorHi, 0.5) });
    plate(g, [[cx - 2.9, gy - 27.0 + bob], [cx + 2.9, gy - 27.0 + bob], [cx + 2.2, gy - 24.8 + bob], [cx - 2.2, gy - 24.8 + bob]], hero ? '#ffb347' : '#5fd2ff', { hi: '#ffffff', lo: shade(hero ? '#ffb347' : '#5fd2ff', -0.3), line: 'rgba(4,10,16,0.6)', lw: 0.5 });
    glow(g, cx, gy - 26.0 + bob, 5.6, rgba(hero ? '#ffb347' : '#6fd8ff', 0.6));
    // 헬멧 크레스트
    plate(g, [[cx - 1.2, gy - 30.4 + bob], [cx + 1.4, gy - 30.8 + bob], [cx + 1.8, gy - 28.2 + bob], [cx - 1.4, gy - 28.2 + bob]], shade(armor, 0.2), { hi: armorHi, lo: armorLo, lw: 0.45 });
  }

  // ---- 질럿: 프로토스 황금 장갑 + 푸른 사이오닉 블레이드 ----
  function uZealot(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.6;
    const GOLD = '#d8ad4a', GOLD_HI = '#fff0b4', GOLD_LO = '#5c3d12';
    const stride = Math.sin(ph) * 2.3;
    // 다리 (황금 정강이 갑주)
    for (const s of [-1, 1]) {
      const k = s * stride;
      const lx = cx + s * 3.0;
      limb(g, lx, gy - 12.0, lx + s * 0.9 + k * 0.5, gy - 6.2, lx + k * 0.6, gy - 1.4, 4.2, 3.2, shade(GOLD, -0.12), { hi: GOLD_HI });
      orb(g, lx + s * 0.9 + k * 0.5, gy - 6.8, 2.4, 2.0, GOLD, { hi: GOLD_HI, lo: GOLD_LO });
      plate(g, [[lx + k * 0.6 - 2.8, gy - 3.6], [lx + k * 0.6 + 2.8, gy - 3.6], [lx + k * 0.6 + 3.4, gy - 0.5], [lx + k * 0.6 - 3.0, gy - 0.5]], '#3a2c1a', { hi: '#c9a55e', lo: '#160f08' });
    }
    // 붉은/푸른 허리 천
    plate(g, [[cx - 4.6, gy - 13.5], [cx + 4.6, gy - 13.5], [cx + 3.4, gy - 7.6], [cx, gy - 9.2], [cx - 3.4, gy - 7.6]], '#27426e', { hi: '#5a86c8', lo: '#101d34', lw: 0.5 });
    // 몸통(가슴 갑주)
    plate(g, [[cx - 5.4, gy - 13.6], [cx - 6.2, gy - 21.6], [cx - 3.6, gy - 24.0], [cx + 3.6, gy - 24.0], [cx + 6.2, gy - 21.6], [cx + 5.4, gy - 13.6]], GOLD, { hi: GOLD_HI, lo: GOLD_LO, hl: 'rgba(255,255,240,0.7)' });
    plate(g, [[cx - 3.6, gy - 22.4], [cx, gy - 23.8], [cx + 3.6, gy - 22.4], [cx + 2.8, gy - 16.0], [cx - 2.8, gy - 16.0]], shade(GOLD, 0.18), { hi: '#fffbe0', lo: shade(GOLD, -0.25), lw: 0.5 });
    // 가슴 사이오닉 코어
    orb(g, cx, gy - 19.4, 2.2, 2.4, '#6fd8ff', { hi: '#ffffff', lo: '#1f6bb0', line: 'rgba(10,30,60,0.5)' });
    glow(g, cx, gy - 19.4, 6.2, 'rgba(110,225,255,0.7)');
    // 어깨 갑주 (큰 황금 구체 + 금장 테두리)
    orb(g, cx - 6.8, gy - 22.2, 4.0, 3.7, GOLD, { hi: GOLD_HI, lo: GOLD_LO, rim: 'rgba(255,250,210,0.65)' });
    orb(g, cx + 6.8, gy - 22.2, 4.0, 3.7, GOLD, { hi: GOLD_HI, lo: GOLD_LO, rim: 'rgba(255,250,210,0.65)' });
    // 헬멧 + 투구 날 + 발광 눈
    orb(g, cx, gy - 26.6, 3.6, 3.8, shade(GOLD, 0.05), { hi: GOLD_HI, lo: GOLD_LO });
    plate(g, [[cx - 1.4, gy - 30.6], [cx + 0.4, gy - 32.6], [cx + 2.2, gy - 30.4], [cx + 0.4, gy - 29.2]], GOLD_HI, { hi: '#ffffff', lo: GOLD, lw: 0.45 });
    plate(g, [[cx - 2.6, gy - 27.0], [cx + 2.6, gy - 27.0], [cx + 2.0, gy - 24.9], [cx - 2.0, gy - 24.9]], '#5fd2ff', { hi: '#ffffff', lo: '#2476bd', lw: 0.45 });
    glow(g, cx, gy - 26.0, 5.8, 'rgba(110,225,255,0.65)');
    // 양팔 + 사이오닉 블레이드 (교차 휘두름)
    const sw = Math.sin(ph) * 2.2;
    // 왼팔(뒤)
    limb(g, cx - 5.6, gy - 20.4, cx - 8.2, gy - 16.0, cx - 9.0, gy - 12.4 + sw * 0.4, 3.0, 2.4, shade(GOLD, -0.1), { hi: GOLD_HI });
    blade(g, cx - 9.0, gy - 12.6 + sw * 0.4, cx - 12.0, gy - 16.0 + sw * 0.8, cx - 9.6, gy - 22.4 + sw, 2.6, '#8ff0ff', '#ffffff');
    glow(g, cx - 10.4, gy - 18.0 + sw * 0.7, 8.5, 'rgba(100,225,255,0.6)');
    // 오른팔(앞)
    limb(g, cx + 5.6, gy - 20.4, cx + 8.8, gy - 17.0, cx + 9.6, gy - 13.2 - sw * 0.4, 3.0, 2.4, shade(GOLD, -0.05), { hi: GOLD_HI });
    orb(g, cx + 9.6, gy - 13.2 - sw * 0.4, 1.8, 1.8, GOLD, { hi: GOLD_HI, lo: GOLD_LO });
    blade(g, cx + 9.4, gy - 13.2 - sw * 0.4, cx + 12.8, gy - 17.6 - sw * 0.8, cx + 10.4, gy - 24.2 - sw, 2.8, '#8ff0ff', '#ffffff');
    glow(g, cx + 11.2, gy - 19.6 - sw * 0.7, 9.5, 'rgba(100,225,255,0.65)');
  }

  // ---- 파이어뱃: 주황/적갈 화염 방사 병기 ----
  function uFirebat(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.6;
    const ARM = '#b4472a', HI = '#ffb066', LO = '#42160c';
    const bob = Math.sin(ph * 2) * 0.3, stride = Math.sin(ph) * 2.1;
    for (const s of [-1, 1]) {
      const k = s * stride, lx = cx + s * 3.4;
      limb(g, lx, gy - 12.4, lx + s * 1.1 + k * 0.5, gy - 6.5, lx + k * 0.7, gy - 1.2, 5.0, 3.8, shade(ARM, -0.15), { hi: HI });
      orb(g, lx + s * 0.9 + k * 0.5, gy - 7.0, 2.6, 2.2, shade(ARM, 0.08), { hi: HI, lo: LO });
      plate(g, [[lx + k * 0.7 - 3.1, gy - 3.4], [lx + k * 0.7 + 3.3, gy - 3.4], [lx + k * 0.7 + 3.9, gy - 0.4], [lx + k * 0.7 - 3.3, gy - 0.4]], '#2a2f33', { hi: '#8b979e', lo: '#101315' });
    }
    // 허리
    plate(g, [[cx - 5.0, gy - 13.8], [cx + 5.0, gy - 13.8], [cx + 4.2, gy - 10.6], [cx - 4.2, gy - 10.6]], '#3f2a20', { hi: '#b08a70', lo: '#1a100c' });
    // 등 연료 탱크 2통
    cyl(g, cx - 6.4, gy - 24.4 + bob, 4.4, 10.4, '#5b6a72', { hi: '#d4e4ec' });
    cyl(g, cx - 2.4, gy - 24.9 + bob, 3.6, 8.6, '#7a5230', { hi: '#ffd08a' });
    g.fillStyle = 'rgba(255,140,60,0.9)'; g.fillRect(cx - 8.4, gy - 20.0 + bob, 4.2, 1.1);
    // 몸통 (무거운 화염 갑주)
    plate(g, [[cx - 5.2, gy - 13.8 + bob], [cx - 6.2, gy - 21.4 + bob], [cx - 3.8, gy - 24.4 + bob], [cx + 3.8, gy - 24.4 + bob], [cx + 6.2, gy - 21.4 + bob], [cx + 5.2, gy - 13.8 + bob]], ARM, { hi: HI, lo: LO, hl: 'rgba(255,240,220,0.5)' });
    plate(g, [[cx - 3.4, gy - 22.0 + bob], [cx, gy - 23.2 + bob], [cx + 3.4, gy - 22.0 + bob], [cx + 2.6, gy - 15.8 + bob], [cx - 2.6, gy - 15.8 + bob]], shade(ARM, 0.18), { hi: HI, lo: LO, lw: 0.55 });
    orb(g, cx, gy - 19.0 + bob, 1.7, 1.7, '#ffb347', { hi: '#ffffff', lo: '#a04a10', line: false });
    glow(g, cx, gy - 19.0 + bob, 5.2, 'rgba(255,150,60,0.6)');
    // 어깨 패드
    orb(g, cx - 6.6, gy - 22.4 + bob, 4.2, 3.8, shade(ARM, 0.05), { hi: HI, lo: LO, rim: 'rgba(255,190,130,0.5)' });
    orb(g, cx + 6.6, gy - 22.4 + bob, 4.2, 3.8, shade(ARM, 0.05), { hi: HI, lo: LO, rim: 'rgba(255,190,130,0.5)' });
    // 화염방사기 x2 (오른쪽 겨눔)
    limb(g, cx + 5.4, gy - 20.2 + bob, cx + 8.0, gy - 17.0 + bob, cx + 8.0, gy - 15.4 + bob, 3.2, 2.6, shade(ARM, -0.1));
    plate(g, [[cx - 1.6, gy - 18.4 + bob], [cx + 11.8, gy - 19.0 + bob], [cx + 11.8, gy - 15.0 + bob], [cx - 1.2, gy - 15.4 + bob]], '#2c3338', { hi: '#9fb0b8', lo: '#0e1214' });
    cyl(g, cx + 10.6, gy - 19.6 + bob, 4.6, 5.0, '#8a4a22', { hi: '#ffd08a', cap: false });
    // 발사구 화염 글로우 (프레임 애니메이션)
    const fl = 0.6 + 0.4 * Math.sin(fr / NF * TAU * 2);
    glow(g, cx + 13.6, gy - 17.2 + bob, 5.5 + fl * 2, 'rgba(255,140,50,0.85)');
    poly(g, [[cx + 13.2, gy - 18.6 + bob], [cx + 16.4 + fl, gy - 17.2 + bob], [cx + 13.2, gy - 15.8 + bob]], 'rgba(255,220,140,0.9)');
    // 헬멧 + 주황 바이저
    orb(g, cx, gy - 26.6 + bob, 4.2, 4.2, shade(ARM, 0.08), { hi: HI, lo: LO });
    plate(g, [[cx - 3.0, gy - 27.2 + bob], [cx + 3.0, gy - 27.2 + bob], [cx + 2.2, gy - 25.0 + bob], [cx - 2.2, gy - 25.0 + bob]], '#ffb347', { hi: '#fff3d0', lo: '#b2551a', lw: 0.5 });
    glow(g, cx, gy - 26.1 + bob, 6.0, 'rgba(255,160,70,0.7)');
  }

  // ---- 리버: 프로토스 황금 포격 크랩 ----
  function uReaver(g, w, h, fr, ph) {
    const cx = 23, cy = 15.5, gy = h - 1.8;
    const GOLD = '#d8ad4a', HI = '#fff0b4', LO = '#5a3c12', GOLD_LO = LO;
    const stride = Math.sin(ph) * 2.0;
    // 4개 황금 다리 (교차 보행)
    for (let i = 0; i < 4; i++) {
      const s = i < 2 ? -1 : 1;
      const bx = cx + (i % 2 ? 8.5 : 3.5) * s;
      const k = Math.sin(ph + i * Math.PI / 2) * 2.4;
      const fx = bx + s * 4.4 + k;
      limb(g, bx, cy + 7.0, bx + s * 5.6, cy + 8.4, fx, gy - 1.0, 3.0, 1.2, shade(GOLD, -0.14), { hi: HI });
      orb(g, bx + s * 5.4, cy + 8.6, 1.9, 1.7, GOLD, { hi: HI, lo: LO });
      line(g, fx, gy - 1.3, fx + s * 1.8, gy, '#3a2a12', 1.2);
    }
    // 몸체 (거대한 황금 갑주 — 다층 셸)
    orb(g, cx, cy, 15.2, 10.2, shade(GOLD, -0.22), { hi: shade(GOLD, 0.25), lo: LO, rim: 'rgba(255,240,190,0.55)' });
    orb(g, cx - 0.5, cy - 1.4, 14.0, 9.0, GOLD, { hi: HI, lo: GOLD_LO, rim: 'rgba(255,250,220,0.7)', spec: 'rgba(255,255,240,0.75)' });
    orb(g, cx - 1.2, cy - 3.2, 10.4, 6.2, shade(GOLD, 0.16), { hi: '#fffbe6', lo: GOLD, line: 'rgba(90,60,20,0.45)' });
    // 갑주 마디 골 (방사형 리브)
    for (let i = -2; i <= 2; i++) {
      curve(g, [[cx - 8 + i * 3.4, cy - 5.4], [cx - 8.8 + i * 4.2, cy], [cx - 7.6 + i * 4.0, cy + 5.4]], 'rgba(96,64,22,0.5)', 1.1);
      curve(g, [[cx - 8.3 + i * 3.4, cy - 5.6], [cx - 9.1 + i * 4.2, cy], [cx - 7.9 + i * 4.0, cy + 5.2]], 'rgba(255,245,200,0.4)', 0.7);
    }
    // 꼭대기 문장판
    plate(g, [[cx - 5.4, cy - 8.0], [cx + 0.2, cy - 10.8], [cx + 6.2, cy - 7.8], [cx + 3.0, cy - 5.6], [cx - 2.4, cy - 5.6]], '#e8c264', { hi: '#fffbe8', lo: '#8a6420', lw: 0.55 });
    orb(g, cx + 0.4, cy - 8.2, 2.0, 1.6, '#6fd8ff', { hi: '#ffffff', lo: '#1f6bb0', line: 'rgba(10,30,60,0.5)' });
    glow(g, cx + 0.4, cy - 8.2, 6.0, 'rgba(110,225,255,0.6)');
    // 앞 스카라브 발사구 (왼쪽) — 황금 프롱 + 푸른 발광
    orb(g, cx - 13.6, cy + 1.2, 3.8, 4.6, '#3a2a12', { hi: '#b08a40', lo: '#120c04' });
    const chg = 0.7 + 0.3 * Math.sin(fr / NF * TAU);
    orb(g, cx - 13.8, cy + 1.2, 2.6, 3.0, '#6fd8ff', { hi: '#ffffff', lo: '#1f6bb0', line: 'rgba(8,24,48,0.5)' });
    glow(g, cx - 14.4, cy + 1.2, 7.5 * chg, 'rgba(120,220,255,0.75)');
    for (const s of [-1, 1]) {
      blade(g, cx - 11.8, cy + 1.0 + s * 3.4, cx - 16.4, cy + 0.6 + s * 4.6, cx - 18.4, cy + s * 4.6, 2.4, '#e8c264', '#fff8dc');
    }
    // 뒤쪽 추진 노즐 발광
    glow(g, cx + 14.6, cy + 1.6, 5.6, 'rgba(120,220,255,0.6)');
    orb(g, cx + 14.2, cy + 1.6, 1.9, 2.4, '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', line: false });
  }

  // ---- 히드라리스크: S자 갑각 몸 + 후드 갈기 + 낫 팔 ----
  function uHydralisk(g, w, h, fr, ph) {
    const bx = 18, by = h - 3.0;
    const CARA = '#6b4636', CARA_HI = '#c08a66', CARA_LO = '#2c1a14';
    const PURP = '#5e2f56', PURP_HI = '#b474a8';
    // 꼬리 (오른쪽으로 감겨 올라감 — 마디)
    const tw = Math.sin(ph) * 1.2;
    for (let i = 0; i < 5; i++) {
      const t = i / 4;
      const tx = bx + 3.5 + Math.sin(t * 2.2) * 8.6, ty = by - t * 19 + tw * t * 2.4 - Math.sin(t * 4.2) * 1.8;
      const r = 3.6 * (1 - t * 0.62);
      orb(g, tx, ty, r, r * 0.95, i % 2 ? CARA : PURP, { hi: CARA_HI, lo: CARA_LO, lw: 0.55 });
    }
    blade(g, bx + 7.4, by - 19 + tw * 2.4, bx + 8.4, by - 23 + tw * 2.4, bx + 6.2, by - 26 + tw * 2.6, 2.4, '#c9b696', '#fff3dc');
    // 다리 (3쌍/보행)
    for (let i = 0; i < 3; i++) {
      const lx = bx - 4.2 + i * 4.0, k = Math.sin(ph + i * 1.7) * 2.0;
      limb(g, lx, by - 5.0, lx - 1.4 + k * 0.5, by - 1.8, lx + k * 0.8 - 1.2, by - 0.4, 2.4, 1.1, shade(PURP, -0.14), { hi: PURP_HI });
      line(g, lx + k * 0.8 - 1.2, by - 0.6, lx + k * 0.8 - 2.4, by + 0.4, '#e0d0b0', 1.0);
    }
    // 몸통 (아래→위 마디 오브)
    const segs = [[0, -8, 6.0, 5.2], [-0.6, -12.4, 5.2, 4.6], [-1.0, -16.2, 4.4, 4.0], [-1.2, -19.6, 3.8, 3.4]];
    segs.forEach(([dx, dy, rx, ry], i) => {
      orb(g, bx + dx, by + dy, rx, ry, i % 2 ? CARA : PURP, { hi: i % 2 ? CARA_HI : PURP_HI, lo: CARA_LO, rim: 'rgba(255,170,220,0.35)' });
      // 배 갑판 줄무늬
      curve(g, [[bx + dx - rx * 0.6, by + dy + ry * 0.3], [bx + dx, by + dy + ry * 0.62], [bx + dx + rx * 0.6, by + dy + ry * 0.3]], 'rgba(20,10,16,0.45)', 0.9);
    });
    // 후드 갈기 (머리 뒤 부채꼴 블레이드)
    for (let i = 0; i < 6; i++) {
      const a = -1.15 + i * 0.42 + Math.sin(ph * 0.5 + i) * 0.04;
      const ex = bx - 1 + Math.cos(a) * 13.5, ey = by - 21 + Math.sin(a) * 12.5;
      blade(g, bx - 2.6, by - 20.4, bx - 0.4 + Math.cos(a) * 6.5, by - 21.4 + Math.sin(a) * 6.0, ex, ey, 2.6, i % 2 ? '#c9a04e' : '#8a6a3a', '#fff0c8');
    }
    // 등 가시
    for (let i = 0; i < 4; i++) spike(g, bx + 0.4 + i * 0.3, by - 12 - i * 2.6, bx + 3.4 + i * 0.4, by - 17 - i * 2.4, 2.2, '#d9c7a8');
    // 머리 (왼쪽) — 뾰족한 두개골 + 턱
    plate(g, [[bx - 1.0, by - 23.4], [bx - 7.4, by - 25.0], [bx - 13.6, by - 22.6], [bx - 12.0, by - 19.0], [bx - 5.4, by - 18.2], [bx - 1.2, by - 19.8]], CARA, { hi: CARA_HI, lo: CARA_LO, hl: 'rgba(255,225,200,0.55)' });
    plate(g, [[bx - 3.0, by - 23.6], [bx - 8.0, by - 24.6], [bx - 11.6, by - 22.4], [bx - 6.6, by - 20.4]], '#8a6148', { hi: '#e6b890', lo: CARA_LO, lw: 0.5 });
    // 턱 / 송곳니
    blade(g, bx - 10.4, by - 19.6, bx - 13.6, by - 18.6, bx - 16.2, by - 19.0, 1.9, '#e6d8b8', '#fffbea');
    blade(g, bx - 10.0, by - 20.8, bx - 13.4, by - 21.6, bx - 15.8, by - 21.0, 1.5, '#d6c6a2', '#fffbea');
    // 눈 (발광 주황/적)
    eye(g, bx - 8.4, by - 22.0, 1.2, '#ff6a3c');
    // 독액 발광 (입가 녹색)
    glow(g, bx - 14.6, by - 19.4, 4.6, 'rgba(150,255,110,0.55)');
    // 낫 팔 2개 (공격 자세 스윙)
    const sw = Math.sin(ph + 0.4) * 1.8;
    blade(g, bx - 3.0, by - 15.4, bx - 9.6, by - 12.8 + sw, bx - 15.4, by - 15.6 + sw, 3.0, '#e0d2b0', '#fffbe8');
    blade(g, bx - 2.0, by - 11.6, bx - 8.2, by - 9.0 - sw, bx - 14.0, by - 11.2 - sw, 2.6, '#cbbd9a', '#fffbe8');
  }

  // ---- 드라군: 프로토스 황금 4족 워커 + 푸른 플라즈마 코어/포 ----
  function uDragoon(g, w, h, fr, ph) {
    const cx = 18.5, cy = 14.0, gy = h - 1.8;
    const GOLD = '#d8ad4a', HI = '#fff0b4', LO = '#5a3c12', GOLD_LO = LO;
    // 4개 다리 (황금 관절)
    for (let i = 0; i < 4; i++) {
      const s = i < 2 ? -1 : 1;
      const bx = cx + (i % 2 ? 7.4 : 2.8) * s;
      const k = Math.sin(ph + i * Math.PI / 2) * 2.2;
      limb(g, bx, cy + 5.2, bx + s * 5.6, cy + 6.6 + k * 0.3, bx + s * 3.8 + k, gy - 1.0, 2.8, 1.0, shade(GOLD, -0.18), { hi: HI });
      orb(g, bx + s * 5.5, cy + 6.6, 1.8, 1.6, GOLD, { hi: HI, lo: LO });
      line(g, bx + s * 3.8 + k, gy - 1.2, bx + s * 3.8 + k + s * 1.8, gy, '#3a2a12', 1.2);
    }
    // 몸체 (황금 갑주 돔)
    orb(g, cx, cy, 12.6, 8.6, shade(GOLD, -0.25), { hi: shade(GOLD, 0.25), lo: LO, rim: 'rgba(255,240,190,0.55)' });
    orb(g, cx - 0.4, cy - 1.0, 11.6, 7.6, GOLD, { hi: HI, lo: GOLD_LO, rim: 'rgba(255,250,220,0.7)' });
    orb(g, cx - 0.8, cy - 2.8, 8.4, 5.0, shade(GOLD, 0.18), { hi: '#fffbe6', lo: GOLD, line: 'rgba(90,60,20,0.45)' });
    // 상단 장갑판
    plate(g, [[cx - 3.4, cy - 7.6], [cx + 0.8, cy - 10.0], [cx + 5.4, cy - 7.4], [cx + 2.4, cy - 5.2], [cx - 1.6, cy - 5.2]], '#e8c264', { hi: '#fffbe8', lo: '#8a6420', lw: 0.55 });
    // 중앙 플라즈마 코어 (맥동)
    const pulse = 0.8 + 0.2 * Math.sin(fr / NF * TAU);
    orb(g, cx - 0.6, cy - 1.2, 3.6, 3.8, '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', line: 'rgba(8,24,48,0.55)' });
    glow(g, cx - 0.6, cy - 1.2, 9.5 * pulse, 'rgba(110,220,255,0.75)');
    // 황금 코어 케이지 프롱
    for (const s of [-1, 1]) {
      blade(g, cx - 0.6 + s * 4.0, cy - 3.2, cx - 0.6 + s * 4.4, cy - 0.6, cx - 0.6 + s * 3.0, cy + 3.0, 1.9, '#e8c264', '#fffbe8');
    }
    // 포신 (왼쪽으로)
    limb(g, cx - 10.0, cy + 0.8, cx - 14.0, cy + 0.4, cx - 17.6, cy + 0.6, 4.2, 3.0, '#8a7a5a', { hi: '#f0e0b0' });
    cyl(g, cx - 17.6, cy - 1.8, 4.8, 4.8, '#c9a94e', { hi: HI });
    orb(g, cx - 19.6, cy + 0.6, 1.9, 2.1, '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', line: false });
    glow(g, cx - 20.4, cy + 0.6, 5.6, 'rgba(110,220,255,0.65)');
    // 후방 추진 발광
    glow(g, cx + 11.8, cy + 1.2, 4.8, 'rgba(110,210,255,0.45)');
  }

  // ---- 벌쳐: 테란 호버 바이크 ----
  function uVulture(g, w, h, fr, ph) {
    const cx = 18, cy = 14.5;
    const MET = '#587182', HI = '#c8e0ee', LO = '#1c2a34';
    const bob = Math.sin(ph * 2) * 0.4;
    // 호버 추진 글로우 (아래 2기)
    for (const ex of [10.5, 25.5]) {
      glow(g, ex, cy + 8.4, 7.6, 'rgba(100,205,255,0.72)');
      poly(g, [[ex - 3.6, cy + 6.6], [ex, cy + 11.4], [ex + 3.6, cy + 6.6]], 'rgba(150,230,255,0.88)');
      orb(g, ex, cy + 6.8, 3.4, 1.8, '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', line: 'rgba(8,24,48,0.5)' });
    }
    // 차체 (쐐기형)
    plate(g, [[cx - 12.5, cy + 2.8 + bob], [cx - 10.0, cy - 2.6 + bob], [cx + 1.6, cy - 4.4 + bob], [cx + 12.0, cy - 1.4 + bob], [cx + 13.0, cy + 1.8 + bob], [cx + 8.0, cy + 4.4 + bob], [cx - 8.4, cy + 4.6 + bob]], MET, { hi: HI, lo: LO, hl: 'rgba(240,252,255,0.65)' });
    plate(g, [[cx - 8.6, cy - 1.6 + bob], [cx + 0.8, cy - 4.0 + bob], [cx + 9.4, cy - 1.4 + bob], [cx + 5.4, cy + 1.0 + bob], [cx - 4.6, cy + 1.0 + bob]], shade(MET, 0.22), { hi: '#eaf7ff', lo: MET, lw: 0.55 });
    // 사이드 스트라이프 (주황)
    plate(g, [[cx - 6.4, cy + 2.4 + bob], [cx + 5.6, cy + 1.8 + bob], [cx + 4.4, cy + 3.2 + bob], [cx - 5.4, cy + 3.8 + bob]], '#e8772e', { hi: '#ffc07a', lo: '#7a3008', lw: 0.4 });
    // 라이더 (작은 파일럿 + 바이저)
    limb(g, cx - 3.4, cy - 1.2 + bob, cx - 3.0, cy - 5.0 + bob, cx - 0.8, cy - 6.4 + bob, 3.6, 3.0, '#3d5670', { hi: '#a8ccee' });
    limb(g, cx - 0.6, cy - 6.0 + bob, cx + 2.6, cy - 5.4 + bob, cx + 5.2, cy - 4.0 + bob, 2.2, 1.8, '#2c4258');
    orb(g, cx - 0.6, cy - 7.6 + bob, 2.8, 2.9, '#e8c24a', { hi: '#fff0b0', lo: '#6a4a10' });
    plate(g, [[cx - 2.6, cy - 7.8 + bob], [cx + 1.4, cy - 7.8 + bob], [cx + 1.0, cy - 6.4 + bob], [cx - 2.2, cy - 6.4 + bob]], '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', lw: 0.4 });
    // 전면 기관포
    limb(g, cx + 10.6, cy - 0.4 + bob, cx + 14.6, cy - 1.4 + bob, cx + 17.4, cy - 1.2 + bob, 2.4, 1.6, '#2a363e', { hi: '#a8bac8' });
    glow(g, cx + 17.8, cy - 1.2 + bob, 3.4, 'rgba(140,220,255,0.6)');
    // 후면 핀
    plate(g, [[cx - 12.0, cy - 1.4 + bob], [cx - 13.8, cy - 5.4 + bob], [cx - 10.4, cy - 3.0 + bob]], '#3a4e5c', { hi: '#9ab4c6', lo: LO, lw: 0.5 });
  }

  // ---- 스커지: 저그 자폭 비행체 ----
  function uScourge(g, w, h, fr, ph) {
    const cx = 12, cy = 11.5;
    const PURP = '#5e2f6e', HI = '#c684d8', LO = '#24102c';
    const flap = Math.sin(ph);
    // 날개 (막질)
    for (const s of [-1, 1]) {
      const tipx = cx + s * (11.6 - Math.abs(flap) * 1.2), tipy = cy - 4.2 - flap * 4.6;
      plate(g, [[cx + s * 2.0, cy - 1.4], [cx + s * 6.4, cy - 3.0 - flap * 1.6], [tipx, tipy], [cx + s * 8.6, cy + 1.8 - flap * 1.8], [cx + s * 2.6, cy + 2.2]], '#6a3f7e', { hi: HI, lo: LO, lw: 0.5 });
      g.globalAlpha = 0.42;
      plate(g, [[cx + s * 2.4, cy - 0.6], [cx + s * 6.8, cy - 2.0 - flap * 1.2], [cx + s * 9.8, cy - 1.6 - flap * 2.6], [cx + s * 4.0, cy + 1.4]], '#b47ac8', { hi: '#e8c0f4', lo: '#6a3f7e', line: false });
      g.globalAlpha = 1;
      for (let i = 0; i < 2; i++) line(g, cx + s * 2.2, cy - 0.8, cx + s * (7.0 - i * 2.4), cy - 3.2 - flap * 2.4 + i * 1.2, 'rgba(40,18,50,0.7)', 0.9);
    }
    // 촉수 4개 (하늘거림)
    for (let i = 0; i < 4; i++) {
      const a = 0.45 + i * 0.72, sw = Math.sin(ph + i * 1.5) * 1.6;
      limb(g, cx + Math.cos(a) * 3.0, cy + Math.sin(a) * 2.6, cx + Math.cos(a) * 6.4 + sw * 0.4, cy + Math.sin(a) * 5.4,
        cx + Math.cos(a) * 8.4 + sw, cy + Math.sin(a) * 8.4, 1.8, 0.7, '#4e2a60');
    }
    // 몸통 (발광 독낭)
    orb(g, cx, cy, 6.0, 5.4, PURP, { hi: HI, lo: LO, rim: 'rgba(230,170,250,0.5)' });
    orb(g, cx + 2.4, cy + 0.8, 2.8, 2.6, '#9bff5a', { hi: '#ffffff', lo: '#3f8a1a', line: 'rgba(10,40,10,0.4)' });
    glow(g, cx + 2.4, cy + 0.8, 7.4, 'rgba(150,255,100,0.7)');
    // 작은 눈
    eye(g, cx - 3.2, cy - 1.0, 1.0, '#ffcf4a');
    // 갑각 등판
    plate(g, [[cx - 3.6, cy - 3.4], [cx + 0.6, cy - 5.6], [cx + 3.8, cy - 3.0], [cx + 0.4, cy - 2.0]], '#8a4f9a', { hi: '#e0b0ec', lo: '#3a1b46', lw: 0.45 });
  }

  // ---- 뮤탈리스크: 저그 비행 맹수 ----
  function uMutalisk(g, w, h, fr, ph) {
    const cx = 21, cy = 14.0;
    const PURP = '#5e3278', HI = '#c084d8', LO = '#20102c';
    const flap = Math.sin(ph);
    // 큰 날개 2쌍 (위쪽 큰 막 + 아래 보조막)
    for (const s of [-1, 1]) {
      const tipx = cx + s * (19.0 - Math.abs(flap) * 2.4), tipy = cy - 7.6 - flap * 7.0;
      plate(g, [[cx + s * 2.4, cy - 2.2], [cx + s * 9.4, cy - 5.4 - flap * 2.4], [tipx, tipy], [cx + s * 15.4, cy + 1.6 - flap * 3.4], [cx + s * 4.2, cy + 2.6]], '#6b3f86', { hi: HI, lo: LO, lw: 0.55 });
      g.globalAlpha = 0.45;
      plate(g, [[cx + s * 3.2, cy - 1.0], [cx + s * 9.6, cy - 4.0 - flap * 2.0], [cx + s * 16.4, cy - 4.8 - flap * 4.6], [cx + s * 6.0, cy + 1.6]], '#b67ad0', { hi: '#ecc8f6', lo: '#6b3f86', line: false });
      g.globalAlpha = 1;
      // 날개 뼈대 + 막 질감
      for (let i = 0; i < 3; i++) {
        line(g, cx + s * 2.8, cy - 1.6, cx + s * (17.0 - i * 3.4), cy - 2.4 - flap * 3.0 - i * 1.4 + i * 1.6, 'rgba(36,16,48,0.72)', 1.0);
      }
      line(g, cx + s * 2.6, cy - 2.0, tipx, tipy, 'rgba(255,210,250,0.35)', 0.7);
      // 작은 뒷날개
      plate(g, [[cx + s * 2.4, cy + 1.4], [cx + s * 10.4, cy + 4.4 - flap * 2.2], [cx + s * 7.4, cy + 8.4 - flap * 2.8], [cx + s * 2.0, cy + 4.6]], '#54306e', { hi: '#a870c0', lo: LO, lw: 0.5 });
    }
    // 몸통
    orb(g, cx, cy, 7.8, 5.4, PURP, { hi: HI, lo: LO, rim: 'rgba(230,170,250,0.45)' });
    plate(g, [[cx - 4.6, cy - 2.6], [cx - 0.4, cy - 5.4], [cx + 4.8, cy - 2.8], [cx + 2.0, cy - 0.8], [cx - 2.4, cy - 0.8]], '#7c4a96', { hi: '#dcb0ec', lo: '#3a1e48', lw: 0.5 });
    // 머리 (왼쪽) + 뿔 + 눈
    plate(g, [[cx - 4.2, cy - 3.4], [cx - 8.4, cy - 4.8], [cx - 11.6, cy - 2.4], [cx - 9.4, cy + 0.8], [cx - 4.6, cy + 1.2]], '#6f4188', { hi: '#d09ae4', lo: LO, hl: 'rgba(255,225,250,0.5)' });
    blade(g, cx - 7.4, cy - 4.2, cx - 8.8, cy - 7.0, cx - 6.8, cy - 9.2, 1.9, '#d9c7a8', '#fff6e0');
    blade(g, cx - 9.0, cy - 3.0, cx - 11.6, cy - 5.2, cx - 10.2, cy - 7.4, 1.7, '#cdbb9c', '#fff6e0');
    eye(g, cx - 7.4, cy - 1.8, 1.15, '#ffe36a');
    // 꼬리 (오른쪽으로 길게 + 발광 침)
    limb(g, cx + 6.8, cy + 1.4, cx + 13.4, cy + 3.4, cx + 19.4, cy + 1.0, 2.6, 0.8, '#54306e', { hi: '#b47acc' });
    blade(g, cx + 18.8, cy + 1.0, cx + 21.8, cy + 0.2, cx + 24.4, cy - 2.2, 2.2, '#e0b0f0', '#fff0ff');
    glow(g, cx + 23.8, cy - 2.0, 4.6, 'rgba(230,150,255,0.65)');
    // 접힌 다리
    limb(g, cx - 1.2, cy + 4.2, cx - 2.6, cy + 7.4, cx - 5.0, cy + 8.2, 1.9, 0.9, '#3e2252');
    limb(g, cx + 3.4, cy + 4.0, cx + 5.2, cy + 7.2, cx + 8.0, cy + 7.8, 1.9, 0.9, '#3e2252');
  }

  // ---- 고스트: 테란 잠복 저격수 ----
  function uGhost(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.6;
    const SUIT = '#2e3e4c', HI = '#8fb4cc', LO = '#0e161e';
    const stride = Math.sin(ph) * 2.0;
    for (const s of [-1, 1]) {
      const k = s * stride, lx = cx + s * 3.0;
      limb(g, lx, gy - 12.4, lx + s * 0.9 + k * 0.4, gy - 6.4, lx + k * 0.6, gy - 1.2, 3.8, 2.8, shade(SUIT, -0.1), { hi: HI });
      plate(g, [[lx + k * 0.6 - 2.6, gy - 3.2], [lx + k * 0.6 + 2.6, gy - 3.2], [lx + k * 0.6 + 3.0, gy - 0.4], [lx + k * 0.6 - 2.8, gy - 0.4]], '#1a242e', { hi: '#6c8498', lo: '#080c10' });
    }
    // 허리/벨트
    plate(g, [[cx - 4.2, gy - 13.8], [cx + 4.2, gy - 13.8], [cx + 3.4, gy - 11.0], [cx - 3.4, gy - 11.0]], '#22303c', { hi: '#6f92ac', lo: LO });
    // 몸통 슈트
    plate(g, [[cx - 4.8, gy - 13.8], [cx - 5.8, gy - 21.0], [cx - 3.4, gy - 24.0], [cx + 3.4, gy - 24.0], [cx + 5.8, gy - 21.0], [cx + 4.8, gy - 13.8]], SUIT, { hi: HI, lo: LO, hl: 'rgba(220,245,255,0.45)' });
    plate(g, [[cx - 3.0, gy - 21.4], [cx, gy - 22.8], [cx + 3.0, gy - 21.4], [cx + 2.2, gy - 16.0], [cx - 2.2, gy - 16.0]], shade(SUIT, 0.16), { hi: '#b6d6e8', lo: SUIT, lw: 0.5 });
    // 가슴 계기 (초록)
    orb(g, cx, gy - 19.0, 1.3, 1.3, '#7affc0', { hi: '#ffffff', lo: '#1f8a58', line: false });
    glow(g, cx, gy - 19.0, 4.0, 'rgba(110,255,190,0.55)');
    // 어깨 패드
    orb(g, cx - 5.9, gy - 22.0, 3.4, 3.0, shade(SUIT, 0.08), { hi: HI, lo: LO, rim: 'rgba(140,220,240,0.4)' });
    orb(g, cx + 5.9, gy - 22.0, 3.4, 3.0, shade(SUIT, 0.08), { hi: HI, lo: LO, rim: 'rgba(140,220,240,0.4)' });
    // 헬멧 + 초록 바이저
    orb(g, cx, gy - 26.4, 3.7, 3.9, shade(SUIT, 0.06), { hi: HI, lo: LO });
    plate(g, [[cx - 2.6, gy - 27.0], [cx + 2.6, gy - 27.0], [cx + 1.9, gy - 24.9], [cx - 1.9, gy - 24.9]], '#7affc0', { hi: '#ffffff', lo: '#1f8a58', lw: 0.45 });
    glow(g, cx, gy - 26.0, 5.6, 'rgba(110,255,190,0.65)');
    // 저격총 (오른쪽으로 길게)
    limb(g, cx + 4.6, gy - 20.6, cx + 8.0, gy - 18.6, cx + 8.4, gy - 17.6, 2.8, 2.4, shade(SUIT, -0.1));
    plate(g, [[cx - 2.4, gy - 19.2], [cx + 11.8, gy - 20.2], [cx + 11.8, gy - 17.0], [cx - 2.0, gy - 16.6]], '#1c242c', { hi: '#7e94a8', lo: '#080c10' });
    // 스코프
    cyl(g, cx + 4.0, gy - 21.6, 6.6, 3.0, '#2a3642', { hi: '#a8c4da', cap: false });
    orb(g, cx + 8.0, gy - 20.2, 1.4, 1.4, '#7affc0', { hi: '#ffffff', lo: '#1f8a58', line: false });
    glow(g, cx + 8.0, gy - 20.2, 3.8, 'rgba(110,255,190,0.6)');
    // 위장망(클로킹) 잔영
    g.globalAlpha = 0.26;
    plate(g, [[cx - 5.4, gy - 22.6], [cx - 8.6, gy - 8.0], [cx - 1.4, gy - 10.4], [cx - 2.2, gy - 20.0]], '#6fe8cc', { line: false });
    g.globalAlpha = 1;
  }

  // ---- 다크 템플러: 프로토스 암살자 ----
  function uDarkTemplar(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.6;
    const ARM = '#2c3b54', HI = '#7fa8d8', LO = '#0c1420';
    const GOLD = '#d8ad4a', GOLD_HI = '#fff0b4';
    const stride = Math.sin(ph) * 2.0;
    // 다리 (암갑주 + 금장 무릎)
    for (const s of [-1, 1]) {
      const k = s * stride, lx = cx + s * 3.1;
      limb(g, lx, gy - 12.4, lx + s * 0.9 + k * 0.4, gy - 6.4, lx + k * 0.6, gy - 1.2, 3.8, 2.8, shade(ARM, -0.1), { hi: HI });
      orb(g, lx + s * 0.9 + k * 0.4, gy - 6.8, 2.1, 1.8, GOLD, { hi: GOLD_HI, lo: '#5a3c12' });
      plate(g, [[lx + k * 0.6 - 2.7, gy - 3.2], [lx + k * 0.6 + 2.7, gy - 3.2], [lx + k * 0.6 + 3.1, gy - 0.4], [lx + k * 0.6 - 2.9, gy - 0.4]], '#1c2838', { hi: '#7c9cc0', lo: LO });
    }
    // 로브/망토 (어두운 천 + 금장 테두리)
    plate(g, [[cx - 5.6, gy - 12.6], [cx - 6.4, gy - 21.0], [cx - 3.4, gy - 11.4], [cx - 4.4, gy - 4.4], [cx - 6.8, gy - 2.6], [cx - 2.8, gy - 5.0]], '#202e42', { hi: '#54749c', lo: '#0a1018', lw: 0.55 });
    // 몸통 갑주
    plate(g, [[cx - 4.6, gy - 13.6], [cx - 5.6, gy - 21.2], [cx - 3.4, gy - 24.0], [cx + 3.4, gy - 24.0], [cx + 5.6, gy - 21.2], [cx + 4.6, gy - 13.6]], ARM, { hi: HI, lo: LO, hl: 'rgba(200,230,255,0.45)' });
    plate(g, [[cx - 3.0, gy - 21.6], [cx, gy - 23.0], [cx + 3.0, gy - 21.6], [cx + 2.2, gy - 16.0], [cx - 2.2, gy - 16.0]], shade(ARM, 0.18), { hi: '#a8ccee', lo: ARM, lw: 0.5 });
    // 금장 흉갑 장식
    plate(g, [[cx - 3.4, gy - 22.2], [cx, gy - 24.0], [cx + 3.4, gy - 22.2], [cx + 1.4, gy - 20.0], [cx - 1.4, gy - 20.0]], GOLD, { hi: GOLD_HI, lo: '#6a4a12', lw: 0.45 });
    orb(g, cx, gy - 18.6, 1.6, 1.7, '#7affd0', { hi: '#ffffff', lo: '#1f9a6a', line: false });
    glow(g, cx, gy - 18.6, 4.8, 'rgba(110,255,200,0.65)');
    // 어깨 패드 (암갑주 + 금테)
    orb(g, cx - 5.8, gy - 22.2, 3.4, 3.1, shade(ARM, 0.08), { hi: HI, lo: LO, rim: 'rgba(120,255,210,0.4)' });
    orb(g, cx + 5.8, gy - 22.2, 3.4, 3.1, shade(ARM, 0.08), { hi: HI, lo: LO, rim: 'rgba(120,255,210,0.4)' });
    // 후드 + 발광 눈
    plate(g, [[cx - 3.8, gy - 24.6], [cx - 3.0, gy - 30.4], [cx, gy - 32.4], [cx + 3.0, gy - 30.4], [cx + 3.8, gy - 24.6]], '#1c2838', { hi: '#6284ac', lo: LO, hl: 'rgba(160,210,255,0.4)' });
    orb(g, cx, gy - 27.0, 2.4, 2.2, '#0c1218', { line: false, spec: false });
    eye(g, cx - 1.1, gy - 27.2, 0.78, '#7affd0');
    eye(g, cx + 1.1, gy - 27.2, 0.78, '#7affd0');
    // 워프 블레이드 (오른팔, 초록-청록 곡선)
    const sw = Math.sin(ph) * 1.7;
    limb(g, cx + 5.4, gy - 20.6, cx + 8.2, gy - 16.0, cx + 9.0, gy - 12.4, 3.0, 2.4, shade(ARM, -0.05), { hi: HI });
    blade(g, cx + 9.0, gy - 12.6, cx + 13.4, gy - 17.2 + sw, cx + 10.6, gy - 23.4 + sw, 2.8, '#7affd0', '#ffffff');
    glow(g, cx + 11.4, gy - 18.4 + sw * 0.6, 9.0, 'rgba(100,255,200,0.68)');
    // 왼팔 (뒤로, 팔꿈치 검)
    limb(g, cx - 5.4, gy - 20.4, cx - 8.0, gy - 15.8, cx - 7.4, gy - 12.0, 2.8, 2.2, shade(ARM, -0.14));
    blade(g, cx - 7.4, gy - 12.2, cx - 10.6, gy - 14.6, cx - 12.2, gy - 19.4 - sw * 0.5, 2.2, '#63e8c0', '#e8fff8');
    glow(g, cx - 10.4, gy - 16.4, 6.6, 'rgba(90,240,190,0.5)');
  }

  // ---- 골리앗: 테란 2족 메카 ----
  function uGoliath(g, w, h, fr, ph) {
    const cx = 17, gy = h - 1.4;
    const MET = '#5f788e', HI = '#c8e0f0', LO = '#1a2632';
    const stride = Math.sin(ph) * 2.0;
    // 역관절 기계 다리 2개
    for (const s of [-1, 1]) {
      const k = s * stride;
      const hx = cx + s * 5.2, kx = cx + s * 9.0 + k * 0.4, ky = gy - 12.0, fx = cx + s * 5.0 + k;
      limb(g, hx, gy - 20.0, kx, ky, fx, gy - 2.2, 5.0, 3.2, shade(MET, -0.16), { hi: HI });
      orb(g, kx, ky, 2.9, 2.7, MET, { hi: HI, lo: LO });
      plate(g, [[fx - 3.6, gy - 3.2], [fx + 3.8, gy - 3.2], [fx + 4.6, gy - 0.2], [fx - 4.4, gy - 0.2]], '#2a3642', { hi: '#8a9eb0', lo: '#0c1218' });
      // 유압 실린더
      line(g, hx - s * 1.4, gy - 12.0, kx + s * 0.4, ky - 0.4, 'rgba(190,225,250,0.75)', 1.1);
      line(g, kx, ky + 1.6, fx, gy - 5.0, 'rgba(150,185,215,0.6)', 1.0);
    }
    // 골반 블록
    plate(g, [[cx - 6.2, gy - 20.6], [cx + 6.2, gy - 20.6], [cx + 5.0, gy - 16.6], [cx - 5.0, gy - 16.6]], '#33485a', { hi: '#8eb0c8', lo: '#0e1820' });
    // 몸통(장갑 박스)
    plate(g, [[cx - 8.6, gy - 21.4], [cx - 9.6, gy - 30.0], [cx - 6.6, gy - 33.6], [cx + 6.6, gy - 33.6], [cx + 9.6, gy - 30.0], [cx + 8.6, gy - 21.4]], MET, { hi: HI, lo: LO, hl: 'rgba(240,252,255,0.65)' });
    plate(g, [[cx - 5.4, gy - 29.6], [cx, gy - 32.2], [cx + 5.4, gy - 29.6], [cx + 4.8, gy - 22.6], [cx - 4.8, gy - 22.6]], shade(MET, 0.2), { hi: '#e8f6ff', lo: MET, lw: 0.55 });
    // 해치 / 배기 그릴
    for (let i = 0; i < 3; i++) line(g, cx - 3.4 + i * 1.5, gy - 27.6, cx - 3.4 + i * 1.5, gy - 23.8, 'rgba(16,26,34,0.6)', 0.9);
    // 어깨 미사일 포드 (양쪽)
    for (const s of [-1, 1]) {
      plate(g, [[cx + s * 7.4, gy - 31.2], [cx + s * 12.8, gy - 33.4], [cx + s * 13.8, gy - 26.4], [cx + s * 8.4, gy - 24.8]], '#3a4e60', { hi: '#9cb8cc', lo: '#101a22', lw: 0.55 });
      for (let i = 0; i < 3; i++) {
        orb(g, cx + s * 11.6, gy - 31.6 + i * 2.1, 1.1, 1.1, '#ff9a4d', { hi: '#fff0c0', lo: '#8a3a10', line: 'rgba(10,10,10,0.5)', lw: 0.35 });
      }
    }
    // 조종석 (푸른 유리 캐노피)
    plate(g, [[cx - 3.4, gy - 33.4], [cx - 2.2, gy - 37.2], [cx + 2.4, gy - 37.2], [cx + 3.6, gy - 33.4]], '#243648', { hi: '#7fa8cc', lo: '#0c1620' });
    plate(g, [[cx - 2.2, gy - 33.8], [cx - 1.4, gy - 36.4], [cx + 1.8, gy - 36.4], [cx + 2.4, gy - 33.8]], '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', lw: 0.45 });
    glow(g, cx, gy - 35.0, 5.6, 'rgba(110,210,255,0.65)');
    line(g, cx - 1.2, gy - 36.2, cx + 0.2, gy - 34.2, 'rgba(255,255,255,0.8)', 0.8);
    // 양팔 기관포 (오른쪽 겨눔)
    limb(g, cx + 8.6, gy - 25.4, cx + 12.6, gy - 24.6, cx + 14.6, gy - 23.8, 3.8, 3.2, shade(MET, -0.05), { hi: HI });
    limb(g, cx + 11.4, gy - 23.8, cx + 15.6, gy - 23.4, cx + 18.8, gy - 23.2, 3.2, 2.2, '#2c3a46', { hi: '#b6ccde' });
    limb(g, cx + 11.4, gy - 22.2, cx + 15.4, gy - 21.6, cx + 18.4, gy - 21.0, 2.6, 1.8, '#2c3a46', { hi: '#b6ccde' });
    // 왼팔 (반대편, 어둡게)
    limb(g, cx - 8.6, gy - 25.4, cx - 12.4, gy - 24.6, cx - 14.2, gy - 23.8, 3.6, 3.0, shade(MET, -0.2));
    // 등 추진 노즐
    glow(g, cx - 8.8, gy - 22.8, 4.8, 'rgba(110,205,255,0.6)');
    if (fr === 1 || fr === 5) glow(g, cx + 20.4, gy - 22.2, 4.8, 'rgba(150,225,255,0.85)');
  }

  // ---- 시즈 탱크 (적 유닛): 전개형 중장갑 포탑 전차 ----
  function uSiegeTank(g, w, h, fr, ph) {
    const cx = 17, gy = h - 2.0;
    const MET = '#5c6f7e', HI = '#c4d8e6', LO = '#18222c';
    const vib = (fr % 2) ? 0.25 : 0;
    // 궤도/차대
    plate(g, [[cx - 14.0, gy - 12.0], [cx - 15.4, gy - 16.0], [cx + 14.4, gy - 16.0], [cx + 15.6, gy - 12.0], [cx + 13.0, gy - 8.4], [cx - 12.6, gy - 8.4]], '#2c3a44', { hi: '#8ea4b4', lo: '#0a1014' });
    for (let i = 0; i < 6; i++) {
      orb(g, cx - 11.4 + i * 4.6, gy - 9.0, 2.0, 2.0, '#435664', { hi: '#9cb4c4', lo: '#101820', line: 'rgba(4,8,12,0.6)', lw: 0.45 });
    }
    // 상부 차체 (장갑 경사면)
    plate(g, [[cx - 12.2, gy - 15.4], [cx - 10.4, gy - 21.0 + vib], [cx + 10.2, gy - 21.0 + vib], [cx + 12.4, gy - 15.4]], MET, { hi: HI, lo: LO, hl: 'rgba(240,252,255,0.6)' });
    plate(g, [[cx - 7.4, gy - 19.6 + vib], [cx, gy - 22.2 + vib], [cx + 7.6, gy - 19.6 + vib], [cx + 6.2, gy - 16.2], [cx - 6.0, gy - 16.2]], shade(MET, 0.2), { hi: '#e8f6ff', lo: MET, lw: 0.55 });
    // 전개 앵커 4개
    for (const s of [-1, 1]) {
      for (const ox of [-10.4, 10.4]) {
        limb(g, cx + ox, gy - 11.4, cx + ox + s * 3.4, gy - 7.4, cx + ox + s * 5.6, gy - 2.6, 2.6, 1.4, '#3a4c5a', { hi: '#9cb4c6' });
        plate(g, [[cx + ox + s * 4.6, gy - 3.0], [cx + ox + s * 7.8, gy - 3.0], [cx + ox + s * 7.4, gy - 0.4], [cx + ox + s * 4.4, gy - 0.4]], '#222e38', { hi: '#8a9eb0', lo: '#0a1014' });
      }
    }
    // 포탑 (큰 각진 돔)
    orb(g, cx - 1.0, gy - 25.4 + vib, 8.6, 6.4, MET, { hi: HI, lo: LO, rim: 'rgba(220,240,255,0.5)' });
    plate(g, [[cx - 7.6, gy - 26.0 + vib], [cx - 1.6, gy - 31.6 + vib], [cx + 5.8, gy - 27.4 + vib], [cx + 2.4, gy - 23.4 + vib], [cx - 4.4, gy - 23.4 + vib]], shade(MET, 0.16), { hi: '#e8f6ff', lo: MET, lw: 0.55 });
    // 주포 (오른쪽으로 길게) + 포구 제동기
    plate(g, [[cx + 4.0, gy - 27.8 + vib], [cx + 16.6, gy - 27.0 + vib], [cx + 16.6, gy - 24.6 + vib], [cx + 4.0, gy - 24.4 + vib]], '#3e505e', { hi: '#b8ccd8', lo: '#121c24' });
    plate(g, [[cx + 15.2, gy - 28.8 + vib], [cx + 17.8, gy - 28.6 + vib], [cx + 17.8, gy - 23.2 + vib], [cx + 15.2, gy - 23.0 + vib]], '#2a3844', { hi: '#9cb2c2', lo: '#0c141a' });
    glow(g, cx + 18.6, gy - 25.6 + vib, 3.8, 'rgba(255,170,80,0.55)');
    // 후면 엔진 배기 발광
    glow(g, cx - 12.6, gy - 18.4, 4.8, 'rgba(255,140,60,0.6)');
    orb(g, cx - 11.8, gy - 18.4, 1.8, 1.8, '#ffb060', { hi: '#fff0c0', lo: '#a04a10', line: false });
  }

  // ---- 하이 템플러: 프로토스 고위 기사 (사이오닉 폭풍) ----
  function uHighTemplar(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.6;
    const GOLD = '#d8ad4a', GOLD_HI = '#fff0b4', GOLD_LO = '#5a3c12';
    const ROBE = '#e8e2d0', ROBE_LO = '#6f7f9e';
    const stride = Math.sin(ph) * 1.8;
    // 다리 (금장 정강이 + 로브)
    for (const s of [-1, 1]) {
      const k = s * stride, lx = cx + s * 3.0;
      limb(g, lx, gy - 12.0, lx + s * 0.8 + k * 0.4, gy - 6.2, lx + k * 0.5, gy - 1.3, 3.8, 2.8, shade(GOLD, -0.14), { hi: GOLD_HI });
      plate(g, [[lx + k * 0.5 - 2.7, gy - 3.4], [lx + k * 0.5 + 2.7, gy - 3.4], [lx + k * 0.5 + 3.1, gy - 0.5], [lx + k * 0.5 - 2.9, gy - 0.5]], '#3a2c1a', { hi: '#c9a55e', lo: '#160f08' });
    }
    // 로브 (흰/금 테두리 옷자락)
    plate(g, [[cx - 4.8, gy - 13.4], [cx + 4.8, gy - 13.4], [cx + 5.8, gy - 4.6], [cx + 1.4, gy - 6.2], [cx - 1.6, gy - 5.0], [cx - 5.8, gy - 4.6]], ROBE, { hi: '#ffffff', lo: ROBE_LO, hl: 'rgba(255,255,255,0.8)' });
    plate(g, [[cx - 1.6, gy - 13.2], [cx + 1.6, gy - 13.2], [cx + 1.8, gy - 5.6], [cx - 1.8, gy - 5.6]], GOLD, { hi: GOLD_HI, lo: '#6a4a12', lw: 0.45 });
    // 몸통 갑주
    plate(g, [[cx - 4.8, gy - 13.6], [cx - 5.8, gy - 21.2], [cx - 3.6, gy - 24.0], [cx + 3.6, gy - 24.0], [cx + 5.8, gy - 21.2], [cx + 4.8, gy - 13.6]], GOLD, { hi: GOLD_HI, lo: GOLD_LO, hl: 'rgba(255,255,240,0.7)' });
    plate(g, [[cx - 3.2, gy - 21.6], [cx, gy - 23.0], [cx + 3.2, gy - 21.6], [cx + 2.4, gy - 16.0], [cx - 2.4, gy - 16.0]], shade(GOLD, 0.2), { hi: '#fffbe0', lo: shade(GOLD, -0.25), lw: 0.5 });
    // 어깨 갑주 (금)
    orb(g, cx - 6.2, gy - 22.2, 3.7, 3.4, GOLD, { hi: GOLD_HI, lo: GOLD_LO, rim: 'rgba(255,250,210,0.6)' });
    orb(g, cx + 6.2, gy - 22.2, 3.7, 3.4, GOLD, { hi: GOLD_HI, lo: GOLD_LO, rim: 'rgba(255,250,210,0.6)' });
    // 헬멧 + 높은 크레스트 + 발광 눈
    orb(g, cx, gy - 26.4, 3.4, 3.6, shade(GOLD, 0.06), { hi: GOLD_HI, lo: GOLD_LO });
    plate(g, [[cx - 1.0, gy - 30.4], [cx + 0.4, gy - 34.6], [cx + 2.0, gy - 30.2], [cx + 0.4, gy - 29.4]], GOLD_HI, { hi: '#ffffff', lo: GOLD, lw: 0.45 });
    plate(g, [[cx - 2.4, gy - 27.0], [cx + 2.4, gy - 27.0], [cx + 1.8, gy - 25.0], [cx - 1.8, gy - 25.0]], '#bff4ff', { hi: '#ffffff', lo: '#3f9ce0', lw: 0.45 });
    glow(g, cx, gy - 26.0, 5.6, 'rgba(140,225,255,0.7)');
    // 양손 사이 사이오닉 스톰 오브 (맥동)
    const p = 0.8 + 0.2 * Math.sin(fr / NF * TAU);
    limb(g, cx - 5.6, gy - 20.8, cx - 6.4, gy - 16.4, cx - 3.4, gy - 15.0, 2.8, 2.2, shade(GOLD, -0.08), { hi: GOLD_HI });
    limb(g, cx + 5.6, gy - 20.8, cx + 6.4, gy - 16.4, cx + 3.4, gy - 15.0, 2.8, 2.2, shade(GOLD, -0.08), { hi: GOLD_HI });
    glow(g, cx, gy - 15.6, 9.0 * p, 'rgba(120,220,255,0.85)');
    orb(g, cx, gy - 15.6, 3.2 * p, 3.4 * p, '#8fe6ff', { hi: '#ffffff', lo: '#2a7ac8', line: 'rgba(20,60,110,0.4)' });
    // 번개 호 2개
    for (let i = 0; i < 2; i++) {
      const a = fr / NF * TAU + i * Math.PI;
      const sx = cx + Math.cos(a) * 4.4, sy = gy - 15.6 + Math.sin(a) * 4.6;
      line(g, cx + Math.cos(a) * 2.0, gy - 15.6 + Math.sin(a) * 2.0, sx, sy, 'rgba(220,248,255,0.9)', 1.0);
    }
  }

  // ---- 울트라리스크 / 토라스크: 거대 저그 맹수 ----
  function uUltralisk(g, w, h, fr, ph, torra) {
    const cx = 35, cy = 22, gy = h - 1.8;
    const CARA = torra ? '#3e2848' : '#5c3f4a';
    const CARA_HI = torra ? '#9a6a86' : '#b98a78';
    const CARA_LO = torra ? '#160c1c' : '#221418';
    const PLATE = torra ? '#4c2c3a' : '#7a4e54';
    const PLATE_HI = torra ? '#d08a6a' : '#d8a890';
    const BONE = torra ? '#e8d2b0' : '#f2e8ce';
    const stride = Math.sin(ph) * 2.2;
    // 4개 두꺼운 다리 (뒤쪽 먼저)
    for (let i = 0; i < 4; i++) {
      const s = i < 2 ? -1 : 1;
      const bx = cx + (i % 2 ? 11.5 : 4.0) * s;
      const k = Math.sin(ph + i * Math.PI / 2 + 0.5) * 2.6;
      limb(g, bx, cy + 8.5, bx + s * 5.8 + k * 0.4, cy + 12.0, bx + s * 4.6 + k, gy - 1.6, 6.4, 3.8, shade(CARA, -0.14), { hi: CARA_HI });
      orb(g, bx + s * 5.4 + k * 0.3, cy + 11.8, 3.0, 2.7, CARA, { hi: CARA_HI, lo: CARA_LO });
      // 발톱
      for (const o of [-1.4, 1.4]) line(g, bx + s * 4.6 + k + o, gy - 2.0, bx + s * 4.6 + k + o * 1.5, gy, '#efe2c4', 1.5);
    }
    // 몸통 (거대한 갑각 덩어리 — 다층)
    orb(g, cx, cy, 20.5, 13.4, CARA, { hi: CARA_HI, lo: CARA_LO, rim: 'rgba(255,170,150,0.4)' });
    orb(g, cx - 1.0, cy - 3.0, 17.6, 10.4, PLATE, { hi: PLATE_HI, lo: CARA_LO, line: 'rgba(10,8,12,0.5)' });
    // 등 갑각 판 2열
    for (let r = 0; r < 2; r++) {
      for (let i = -2; i <= 2; i++) {
        const px = cx + i * 6.8 + r * 2.8 - 1.0, py = cy - 10.4 - r * 3.4;
        const pw = 4.4 - r * 0.4;
        plate(g, [[px - pw, py + 2.6], [px, py - 4.6 - Math.abs(i) * 0.5], [px + pw, py + 2.6], [px + pw * 0.5, py + 3.8], [px - pw * 0.5, py + 3.8]], r ? shade(PLATE, 0.18) : shade(PLATE, -0.1), { hi: r ? '#f0c4a8' : PLATE_HI, lo: CARA_LO, lw: 0.55 });
        // 가시
        spike(g, px, py - 2.4, px - 0.4, py - 8.0, 2.8, BONE);
      }
    }
    // 토라스크: 갑각 균열 사이로 타오르는 발광 핏줄
    if (torra) {
      g.save();
      for (let i = 0; i < 5; i++) {
        const lx = cx - 12 + i * 6.0;
        curve(g, [[lx, cy - 6], [lx + 2.4, cy - 1], [lx - 1.4, cy + 5]], `rgba(255,130,60,${0.55 + 0.25 * Math.sin(fr / NF * TAU + i)})`, 1.4);
      }
      glow(g, cx, cy - 2, 22, 'rgba(255,120,50,0.3)');
      g.restore();
    }
    // 머리 (왼쪽)
    plate(g, [[cx - 17.6, cy - 5.6], [cx - 23.6, cy - 7.6], [cx - 28.0, cy - 3.4], [cx - 26.0, cy + 2.6], [cx - 19.0, cy + 4.0], [cx - 16.4, cy + 0.4]], CARA, { hi: CARA_HI, lo: CARA_LO, hl: 'rgba(255,225,210,0.5)' });
    plate(g, [[cx - 19.6, cy - 5.2], [cx - 23.4, cy - 6.4], [cx - 26.0, cy - 3.2], [cx - 22.0, cy - 1.0]], PLATE, { hi: PLATE_HI, lo: CARA_LO, lw: 0.5 });
    // 눈 (발광)
    eye(g, cx - 23.0, cy - 2.6, 1.5, torra ? '#ff5a3c' : '#ff9a4a');
    // 턱 / 아래턱 가시
    blade(g, cx - 25.6, cy + 1.6, cx - 28.8, cy + 4.0, cx - 30.4, cy + 7.6, 2.4, BONE, '#fffbe8');
    blade(g, cx - 23.0, cy + 3.4, cx - 25.6, cy + 6.0, cx - 26.0, cy + 9.2, 2.0, shade(BONE, -0.1), '#fffbe8');
    // 카이저 블레이드 (거대 상아, 교차 스윙)
    const sw = Math.sin(ph) * 2.4;
    // 아래쪽 블레이드
    blade(g, cx - 18.4, cy + 6.0, cx - 27.6, cy + 15.6 + sw * 0.4, cx - 38.6, cy + 9.0 - sw, 6.6, torra ? '#d8c4a4' : '#e2d6ba', '#fffdf0');
    // 위쪽 블레이드 (더 큼)
    blade(g, cx - 17.4, cy - 4.0, cx - 26.4, cy - 22.0 - sw * 0.5, cx - 39.4, cy - 27.0 + sw, 7.6, BONE, '#fffef2');
    blade(g, cx - 22.4, cy - 13.4, cx - 28.4, cy - 22.0 - sw * 0.3, cx - 35.4, cy - 24.4 + sw * 0.6, 2.4, shade(BONE, -0.18), '#fffbe8');
    // 꼬리
    limb(g, cx + 19.0, cy + 1.4, cx + 25.6, cy + 3.8, cx + 26.6, cy + 8.6, 4.2, 1.6, shade(CARA, -0.1), { hi: CARA_HI });
    // 몸통 앞 갑각 띠
    for (let i = 0; i < 3; i++) curve(g, [[cx - 12 + i * 4.2, cy - 6.0], [cx - 12.6 + i * 4.4, cy], [cx - 11.4 + i * 4.2, cy + 5.8]], 'rgba(12,8,10,0.4)', 1.2);
  }

  // ---- 아콘 / 영웅 아콘: 순수 사이오닉 에너지 생명체 ----
  function uArchon(g, w, h, fr, ph, hero) {
    const cx = w * 0.5, cy = h * 0.52;
    const CORE = hero ? '#fff6d0' : '#e8fbff';
    const MID = hero ? '#ffd27a' : '#7fd8ff';
    const OUTER = hero ? '#ff9a4a' : '#2f7ae0';
    const pulse = 0.86 + 0.14 * Math.sin(fr / NF * TAU);
    // 외곽 오라
    glow(g, cx, cy, 16 * pulse, rgba(MID, hero ? 0.75 : 0.6));
    glow(g, cx, cy - 2, 11.5 * pulse, rgba(CORE, 0.6));
    // 몸 실루엣 (에너지로 빚어진 상체: 머리 + 어깨 + 하체 소용돌이)
    orb(g, cx, cy - 9.6, 4.2, 4.2, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.1), line: false, rim: 'rgba(255,255,255,0.5)' });
    orb(g, cx - 6.6, cy - 2.0, 4.6, 5.0, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.1), line: false, rim: 'rgba(255,255,255,0.45)' });
    orb(g, cx + 6.6, cy - 2.0, 4.6, 5.0, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.1), line: false, rim: 'rgba(255,255,255,0.45)' });
    // 몸통 코어 (회오리)
    orb(g, cx, cy + 1.2, 8.2, 9.6, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.15), line: false });
    orb(g, cx - 0.6, cy + 0.4, 5.2, 6.0, CORE, { hi: '#ffffff', mid: CORE, lo: MID, edge: rgba(MID, 0.2), line: false, spec: 'rgba(255,255,255,0.95)' });
    // 하체 소용돌이 꼬리
    orb(g, cx, cy + 9.4, 5.6, 4.2, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.1), line: false });
    orb(g, cx + 1.2, cy + 12.6, 3.2, 2.6, MID, { hi: CORE, mid: MID, lo: OUTER, edge: rgba(OUTER, 0.05), line: false, spec: false });
    // 번개 호 (회전)
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * TAU + (fr / NF) * TAU * 0.5 + 0.3;
      const r0 = 5.4, r1 = 10.6 + (i % 2) * 2.4;
      const mx = cx + Math.cos(a + 0.28) * (r1 * 0.74), my = cy + Math.sin(a + 0.28) * (r1 * 0.74);
      g.beginPath();
      g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
      g.lineTo(mx, my);
      g.lineTo(cx + Math.cos(a - 0.12) * r1, cy + Math.sin(a - 0.12) * r1);
      g.strokeStyle = hero ? 'rgba(255,245,210,0.92)' : 'rgba(210,245,255,0.9)';
      g.lineWidth = 1.35; g.lineCap = 'round'; g.stroke();
    }
    if (hero) {
      // 황금 갑주 파편 링 (영웅 아콘)
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * TAU + (fr / NF) * TAU * 0.25;
        const px = cx + Math.cos(a) * 12.4, py = cy + Math.sin(a) * 12.8 - 1.0;
        plate(g, [[px - 2.2, py], [px, py - 2.6], [px + 2.2, py], [px, py + 2.4]], '#d8ad4a', { hi: '#fff0b4', lo: '#5a3c12', lw: 0.45 });
      }
      glow(g, cx, cy - 1, 18 * pulse, 'rgba(255,230,160,0.45)');
    }
  }

  // ---- 가디언: 저그 중포격 비행체 ----
  function uGuardian(g, w, h, fr, ph) {
    const cx = 24, cy = 19.5;
    const PURP = '#56366e', HI = '#c08ad8', LO = '#1c1028';
    const flap = Math.sin(ph);
    // 처진 큰 날개 (막질)
    for (const s of [-1, 1]) {
      const tipx = cx + s * (22.0 - Math.abs(flap) * 2.6), tipy = cy - 8.4 - flap * 7.2;
      plate(g, [[cx + s * 3.0, cy - 4.6], [cx + s * 11.4, cy - 8.6 - flap * 2.6], [tipx, tipy], [cx + s * 20.4, cy + 5.4 - flap * 3.4], [cx + s * 10.4, cy + 9.4 - flap * 2.4], [cx + s * 4.0, cy + 3.0]], PURP, { hi: HI, lo: LO, lw: 0.55 });
      g.globalAlpha = 0.42;
      plate(g, [[cx + s * 4.2, cy - 3.4], [cx + s * 11.4, cy - 6.8 - flap * 2.0], [cx + s * 19.4, cy - 2.4 - flap * 3.8], [cx + s * 12.4, cy + 5.4 - flap * 2.6], [cx + s * 5.2, cy + 1.4]], '#a878c4', { hi: '#e8c8f4', lo: '#6a4280', line: false });
      g.globalAlpha = 1;
      for (let i = 0; i < 3; i++) {
        line(g, cx + s * 3.4, cy - 3.6, cx + s * (20.0 - i * 4.0), cy - 2.0 - flap * 3.2 - i * 2.6 + i * 3.4, 'rgba(30,14,40,0.72)', 1.0);
      }
      line(g, cx + s * 3.2, cy - 4.0, tipx, tipy, 'rgba(255,210,250,0.32)', 0.7);
    }
    // 몸통 (부풀은 산성 낭)
    orb(g, cx, cy, 12.2, 9.6, PURP, { hi: HI, lo: LO, rim: 'rgba(230,170,250,0.45)' });
    orb(g, cx - 1.0, cy - 2.2, 8.6, 6.4, shade(PURP, 0.16), { hi: '#e0b4f0', lo: PURP, line: 'rgba(20,10,28,0.4)' });
    // 배 산성 낭 (녹색 발광)
    glow(g, cx - 1.0, cy + 5.2, 10.5, 'rgba(150,235,110,0.55)');
    orb(g, cx - 1.0, cy + 5.2, 5.4, 3.6, '#a8e86a', { hi: '#f4ffd8', lo: '#3f8a1a', line: 'rgba(10,40,10,0.45)' });
    orb(g, cx + 2.4, cy + 5.8, 2.8, 2.2, '#c8f88a', { hi: '#ffffff', lo: '#63b02a', line: false });
    // 머리 (왼쪽) + 뿔 + 눈
    plate(g, [[cx - 9.4, cy - 5.4], [cx - 14.4, cy - 7.2], [cx - 18.6, cy - 3.6], [cx - 16.0, cy + 1.6], [cx - 10.2, cy + 1.2]], '#6b4284', { hi: '#d29ae8', lo: LO, hl: 'rgba(255,225,250,0.5)' });
    blade(g, cx - 13.0, cy - 6.6, cx - 15.0, cy - 10.4, cx - 12.2, cy - 12.8, 2.4, '#d9c7a8', '#fff6e0');
    blade(g, cx - 15.4, cy - 5.2, cx - 18.8, cy - 8.0, cx - 16.8, cy - 10.6, 2.0, '#cdbb9c', '#fff6e0');
    eye(g, cx - 13.0, cy - 3.6, 1.4, '#ffe36a');
    // 촉수 다리 4개 (하늘거림)
    for (let i = 0; i < 4; i++) {
      const lx = cx - 6.0 + i * 4.2, sw = Math.sin(ph + i * 1.4) * 1.8;
      limb(g, lx, cy + 7.8, lx + sw * 0.4, cy + 11.4, lx + sw, cy + 14.6, 2.4, 0.8, '#3d2a52', { hi: '#8a6aa8' });
    }
  }

  // ---- 케리건: 저그 여왕 (아군 영웅) ----
  function uKerrigan(g, w, h, fr, ph) {
    const cx = w * 0.5, gy = h - 1.8;
    const PURP = '#5a2f6e', HI = '#c888e0', LO = '#1e0f2a';
    const BONE = '#e6d6b8';
    const stride = Math.sin(ph) * 2.0;
    // 뼈 날개 2장
    for (const s of [-1, 1]) {
      plate(g, [[cx + s * 4.2, gy - 24.0], [cx + s * 15.6, gy - 36.6], [cx + s * 13.6, gy - 23.0], [cx + s * 15.0, gy - 10.8], [cx + s * 7.2, gy - 16.6]], '#4e2c44', { hi: '#a8709a', lo: '#1c0c1c', lw: 0.55 });
      g.globalAlpha = 0.5;
      plate(g, [[cx + s * 5.2, gy - 24.4], [cx + s * 13.8, gy - 34.0], [cx + s * 12.2, gy - 23.4], [cx + s * 13.0, gy - 14.4], [cx + s * 7.4, gy - 18.2]], '#7a4a72', { hi: '#d0a0c4', lo: '#4e2c44', line: false });
      g.globalAlpha = 1;
      for (let i = 0; i < 3; i++) line(g, cx + s * 5.4, gy - 23.4, cx + s * (13.4 - i * 1.4), gy - (32.4 - i * 5.4), 'rgba(232,205,220,0.6)', 0.9);
    }
    // 다리
    for (const s of [-1, 1]) {
      const k = s * stride, lx = cx + s * 3.4;
      limb(g, lx, gy - 13.0, lx + s * 1.0 + k * 0.4, gy - 6.8, lx + k * 0.6, gy - 1.2, 4.0, 2.8, shade(PURP, -0.12), { hi: HI });
      plate(g, [[lx + k * 0.6 - 2.9, gy - 3.4], [lx + k * 0.6 + 2.9, gy - 3.4], [lx + k * 0.6 + 3.4, gy - 0.5], [lx + k * 0.6 - 3.1, gy - 0.5]], '#2a1840', { hi: '#a070c0', lo: '#0e0818' });
    }
    // 몸통 (보라 갑주 + 뼈 흉갑)
    plate(g, [[cx - 4.8, gy - 13.8], [cx - 5.8, gy - 21.4], [cx - 3.2, gy - 24.4], [cx + 3.2, gy - 24.4], [cx + 5.8, gy - 21.4], [cx + 4.8, gy - 13.8]], PURP, { hi: HI, lo: LO, hl: 'rgba(255,215,250,0.5)' });
    plate(g, [[cx - 3.0, gy - 22.2], [cx, gy - 24.0], [cx + 3.0, gy - 22.2], [cx + 1.6, gy - 18.0], [cx - 1.6, gy - 18.0]], BONE, { hi: '#ffffff', lo: '#8a7a5c', lw: 0.5 });
    orb(g, cx, gy - 16.2, 1.8, 2.0, '#c070ff', { hi: '#ffffff', lo: '#5a1a9a', line: false });
    glow(g, cx, gy - 16.2, 5.6, 'rgba(200,110,255,0.7)');
    // 어깨 뼈 가시
    for (const s of [-1, 1]) {
      orb(g, cx + s * 6.2, gy - 22.4, 3.4, 3.2, shade(PURP, 0.08), { hi: HI, lo: LO, rim: 'rgba(230,160,255,0.5)' });
      spike(g, cx + s * 7.4, gy - 24.0, cx + s * 10.6, gy - 30.6, 2.8, BONE);
    }
    // 머리 + 붉은 머리카락 촉수
    orb(g, cx, gy - 27.4, 3.4, 3.6, '#d09aa8', { hi: '#ffe8f0', lo: '#7a4a54', line: 'rgba(30,12,20,0.6)' });
    plate(g, [[cx - 3.6, gy - 29.4], [cx - 6.4, gy - 36.8], [cx - 1.6, gy - 31.0]], '#b0461e', { hi: '#ff9a5a', lo: '#5a1c08', lw: 0.5 });
    plate(g, [[cx + 3.6, gy - 29.4], [cx + 6.4, gy - 36.8], [cx + 1.6, gy - 31.0]], '#b0461e', { hi: '#ff9a5a', lo: '#5a1c08', lw: 0.5 });
    for (let i = -2; i <= 2; i++) curve(g, [[cx + i * 1.3, gy - 30.4], [cx + i * 2.6, gy - 35.0], [cx + i * 4.2, gy - 38.4]], '#8f3c1e', 1.6);
    // 눈
    eye(g, cx - 1.4, gy - 27.6, 0.8, '#ffe6f4');
    eye(g, cx + 1.4, gy - 27.6, 0.8, '#ffe6f4');
    // 사이오닉 블레이드 (양팔)
    const sw = Math.sin(ph) * 1.8;
    for (const s of [-1, 1]) {
      limb(g, cx + s * 5.8, gy - 20.6, cx + s * 8.8, gy - 16.4, cx + s * 9.6, gy - 13.4, 2.8, 2.2, shade(PURP, -0.06), { hi: HI });
      blade(g, cx + s * 9.6, gy - 13.6, cx + s * 13.4, gy - 18.4 + s * sw, cx + s * 13.4, gy - 25.0 + s * sw, 2.6, '#d08aff', '#ffffff');
      glow(g, cx + s * 12.6, gy - 20.0 + s * sw * 0.6, 8.4, 'rgba(200,110,255,0.65)');
    }
  }

  // ---- 배틀크루저: 테란 제독함 ----
  function uBattlecruiser(g, w, h, fr, ph) {
    const cx = w * 0.5, cy = 18.0;
    const MET = '#667c92', HI = '#d0e4f4', LO = '#1a2836';
    const bob = Math.sin(ph * 2) * 0.4;
    const N = -31.0, NOSE = 38.0;   // 선체 좌/우 끝 (우측이 함수)
    // 뒤쪽 엔진 3기 (왼쪽) — 푸른 화염
    for (const ey of [-7.0, 0.0, 7.0]) {
      const ex = N + 1.4;
      glow(g, ex - 1.6, cy + ey + bob, 9.0, 'rgba(100,205,255,0.75)');
      poly(g, [[ex, cy + ey - 3.0 + bob], [ex - 8.6, cy + ey + bob], [ex, cy + ey + 3.0 + bob]], 'rgba(150,230,255,0.9)');
      orb(g, ex + 0.6, cy + ey + bob, 3.4, 3.4, '#5fc8ff', { hi: '#ffffff', lo: '#1a5fa8', line: 'rgba(6,20,40,0.6)' });
    }
    // 주 선체 (하부)
    plate(g, [[N + 6, cy + 6.6 + bob], [N + 2, cy - 1.0 + bob], [N + 10, cy - 7.4 + bob], [N + 26, cy - 9.4 + bob], [NOSE - 14, cy - 7.6 + bob], [NOSE - 2, cy - 2.6 + bob], [NOSE, cy + 1.6 + bob], [NOSE - 10, cy + 5.4 + bob], [N + 24, cy + 8.4 + bob]], MET, { hi: HI, lo: LO, hl: 'rgba(240,252,255,0.7)' });
    // 상부 갑판 (밝은 장갑)
    plate(g, [[N + 12, cy - 6.6 + bob], [N + 18, cy - 12.4 + bob], [N + 38, cy - 12.6 + bob], [NOSE - 10, cy - 8.4 + bob], [NOSE - 12, cy - 4.4 + bob], [N + 30, cy - 4.2 + bob]], shade(MET, 0.16), { hi: '#eefaff', lo: MET, hl: 'rgba(255,255,255,0.75)' });
    // 함수(오른쪽) — 망치머리 장갑
    plate(g, [[NOSE - 12, cy - 6.4 + bob], [NOSE - 1.4, cy - 6.0 + bob], [NOSE + 0.6, cy - 1.8 + bob], [NOSE - 2.0, cy + 3.0 + bob], [NOSE - 12, cy + 4.0 + bob]], shade(MET, 0.3), { hi: '#f2fbff', lo: MET, hl: 'rgba(255,255,255,0.8)' });
    // 함교 타워 (뒤쪽 상부)
    plate(g, [[N + 22, cy - 12.0 + bob], [N + 24, cy - 17.6 + bob], [N + 31, cy - 18.6 + bob], [N + 35, cy - 13.0 + bob]], shade(MET, 0.1), { hi: '#e8f6ff', lo: MET, lw: 0.55 });
    // 함교 창문 (노란 불빛)
    for (let i = 0; i < 4; i++) {
      g.fillStyle = i % 2 ? '#ffe08a' : '#ffe9a8';
      g.fillRect(N + 25.6 + i * 2.4, cy - 16.6 + bob, 1.5, 1.5);
    }
    glow(g, N + 29.0, cy - 15.8 + bob, 5.0, 'rgba(255,220,130,0.5)');
    // 선체 창문 / 러닝라이트
    for (let i = 0; i < 7; i++) {
      g.fillStyle = i % 3 === 0 ? '#ffe08a' : '#bfe8ff';
      g.fillRect(N + 16 + i * 6.0, cy - 5.4 + bob, 2.4, 1.4);
    }
    // 측면 장갑 밴드 + 패널 이음매
    plate(g, [[N + 6, cy + 1.6 + bob], [N + 22, cy + 2.6 + bob], [NOSE - 12, cy + 2.0 + bob], [NOSE - 4, cy + 1.4 + bob], [NOSE - 10, cy + 4.8 + bob], [N + 22, cy + 7.4 + bob], [N + 6, cy + 6.2 + bob]], shade(MET, -0.16), { hi: shade(MET, 0.2), lo: LO, lw: 0.55 });
    for (let i = 0; i < 8; i++) line(g, N + 12 + i * 7.4, cy - 6.2 + bob, N + 11 + i * 7.4, cy + 5.6 + bob, 'rgba(10,20,30,0.45)', 0.8);
    // 포탑 3기 (아래 현측)
    for (const px of [N + 16, N + 2, N + 28]) {
      orb(g, px, cy + 8.4 + bob, 3.2, 2.6, '#3a4c5c', { hi: '#a8c0d2', lo: '#101a22' });
      limb(g, px, cy + 8.4 + bob, px + 3.0, cy + 10.2 + bob, px + 5.6, cy + 10.6 + bob, 1.7, 1.1, '#2a3642', { hi: '#9ab0c2' });
      glow(g, px + 6.2, cy + 10.6 + bob, 3.0, 'rgba(140,220,255,0.6)');
    }
    // 함수 발광 등
    glow(g, NOSE - 0.6, cy - 1.6 + bob, 5.6, 'rgba(140,225,255,0.7)');
    orb(g, NOSE - 1.0, cy - 1.6 + bob, 1.5, 1.5, '#a8f0ff', { hi: '#ffffff', lo: '#3f9ce0', line: false });
  }

  function engineGlow(ctx, x, y, w, h, time, flip) {
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const p = 0.8 + Math.sin(time * 8 + x * 0.1) * 0.2;
    const ex = flip ? x + w * 0.41 : x - w * 0.41;
    ctx.fillStyle = rgrad(ctx, ex, y - h * 0.52, 1, w * 0.2 * p,
      [[0, 'rgba(160,235,255,0.65)'], [0.5, 'rgba(70,170,255,0.3)'], [1, 'rgba(20,60,160,0)']]);
    ctx.beginPath(); ctx.arc(ex, y - h * 0.52, w * 0.2 * p, 0, TAU); ctx.fill();
    ctx.restore();
  }

  // ------------------------------------------------------------ 몬스터 렌더
  function drawMonster(ctx, ti, x, y, time, phase, hpRatio, scale = 1, dirX = 1, atk = false) {
    const T = MTYPES[ti], M = MSPR[T];
    const sk = sprKey(T);
    const hover = M.fly || T === 'archon' || T === 'hero_archon' || T === 'kerrigan' || T === 'twilight_archon' || T === 'infested_kerrigan';
    // 공격 자세(생명 건물 앞): 제자리 런지 + 빠른 위상
    const lunge = atk ? Math.sin(time * 10 + x * 0.3) * 1.6 : 0;
    if (atk) { x += (14.5 * 32 - x) * 0.012 * (0.5 + Math.sin(time * 10 + x * 0.3)); y += (12.5 * 32 - y) * 0.012 * (0.5 + Math.sin(time * 10 + x * 0.3)); }
    const fr = hover
      ? (((Math.floor(time * 10 + phase * 1.7) % NF) + NF) % NF)
      : (((Math.floor(phase * 2.4 + (atk ? time * 12 : 0)) % NF) + NF) % NF);
    const useSpr = hasSprite(sk);
    // 걷기·날갯짓 프레임 — 이동 중에는 걸음 위상이 시간에 따라 흘러가고, 공격 중엔 빨라진다
    const aFr = useSpr ? animIdx(sk, time, phase * 1.7 + (atk ? time * 5.0 : 0)) : fr;
    const spr = useSpr ? animFrame(sk, aFr) : unitSprite(ti, fr);
    const faceRight = dirX >= 0;
    const flip = useSpr ? flipFor(sk, faceRight) : !faceRight;   // 벡터 폴백은 오른쪽이 기본
    const sm = (M.sc || 1) * scale;
    const box = Math.max(M.pw, M.ph) * PIX * sm;
    const w = useSpr ? box : M.pw * PIX * sm, h = useSpr ? box : M.ph * PIX * sm;
    // 보행 바운스·기울기 (지상) / 부유 흔들림 (공중)
    const step = Math.sin(time * 8.5 + phase * 2.7);
    const bob = hover ? Math.sin(time * 3.0 + phase * 2.0) * 2.2 : lunge * 0.8 + Math.abs(step) * 0.9;
    const tilt = hover ? Math.sin(time * 2.1 + phase * 1.3) * 0.05 : step * 0.035;
    const shOff = hover ? 8 : 0;
    // 부드러운 바닥 그림자
    groundShadow(ctx, x + 1.2, y + 1 + shOff, (useSpr ? w * 0.36 : w * 0.46), (useSpr ? h * 0.11 : h * 0.17), hover ? 0.26 : 0.44);
    // 몬스터 종족 발광 오라(은은한 적대감)
    if (T === 'archon' || T === 'hero_archon' || T === 'twilight_archon') {
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const p = 0.86 + Math.sin(time * 4.4 + phase) * 0.14;
      ctx.fillStyle = rgrad(ctx, x, y - h * 0.52 + bob, 1, w * 0.62 * p,
        [[0, T === 'hero_archon' ? 'rgba(255,220,150,0.4)' : T === 'twilight_archon' ? 'rgba(190,170,255,0.42)' : 'rgba(110,200,255,0.4)'], [1, 'rgba(40,90,200,0)']]);
      ctx.beginPath(); ctx.arc(x, y - h * 0.52 + bob, w * 0.62 * p, 0, TAU); ctx.fill();
      ctx.restore();
    }
    if (useSpr) {
      blitSprite(ctx, spr, x, y + bob, w, h, flip, tilt * (dirX < 0 ? -1 : 1), 1);
    } else {
      blit(ctx, spr, x, y + bob, w, h, flip);
    }
    // 연속(실시간) 엔진 맥동 — 프레임 사이를 부드럽게
    if (T === 'battlecruiser') engineGlow(ctx, x, y + bob, w, h * (useSpr ? 0.45 : 1), time, dirX < 0);
    // 생명 건물 공격 중: 붉은 타격 섬광
    if (atk) {
      const fl = 0.5 + 0.5 * Math.sin(time * 14 + phase * 3);
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = rgrad(ctx, x + dirX * w * 0.25, y - h * 0.4, 1, 9 + fl * 5,
        [[0, `rgba(255,120,90,${0.45 + fl * 0.4})`], [1, 'rgba(200,40,20,0)']]);
      ctx.beginPath(); ctx.arc(x + dirX * w * 0.25, y - h * 0.4, 9 + fl * 5, 0, TAU); ctx.fill();
      ctx.restore();
    }
    // 체력바
    if (hpRatio < 0.999) {
      const bw = Math.max(15, M.bar * scale * 0.92);
      const bx = x - bw / 2, by = y - h - 5 + bob;
      ctx.fillStyle = 'rgba(0,0,0,0.78)'; ctx.fillRect(bx - 1, by - 1, bw + 2, 5);
      const r = Math.max(0, Math.min(1, hpRatio));
      ctx.fillStyle = r > 0.6 ? '#59e07b' : r > 0.3 ? '#ffd24a' : '#ff6a58';
      ctx.fillRect(bx, by, bw * r, 3);
      ctx.strokeStyle = 'rgba(170,230,255,0.3)'; ctx.lineWidth = 1;
      ctx.strokeRect(bx - 0.5, by - 0.5, bw + 1, 4);
    }
  }

  // =====================================================================
  // 타워 (성큰 3단계 · 포토 캐논 · 시즈 탱크 · 러커 · 탐지탑)
  // =====================================================================
  const TOWER_W = 62, TOWER_H = 64;
  const TOWER_PW = 46, TOWER_PH = 48;

  function creepPatch(g, cx, cy, rx, ry, seed) {
    const R = rng(seed);
    g.save();
    g.fillStyle = rgrad(g, cx, cy, rx * 0.2, rx * 1.15,
      [[0, 'rgba(128,56,126,0.88)'], [0.55, 'rgba(84,32,90,0.64)'], [1, 'rgba(48,18,52,0)']]);
    g.beginPath();
    const N = 20;
    for (let i = 0; i <= N; i++) {
      const a = i / N * TAU;
      const r = 0.72 + R() * 0.4;
      const px = cx + Math.cos(a) * rx * r, py = cy + Math.sin(a) * ry * r;
      i ? g.lineTo(px, py) : g.moveTo(px, py);
    }
    g.closePath(); g.fill();
    // 점막 융기 하이라이트
    g.strokeStyle = 'rgba(230,150,235,0.28)'; g.lineWidth = 0.9;
    g.beginPath(); g.ellipse(cx - rx * 0.1, cy - ry * 0.2, rx * 0.66, ry * 0.55, 0, Math.PI * 1.05, Math.PI * 1.8); g.stroke();
    // 점막 혈관
    for (let i = 0; i < 10; i++) {
      const a = R() * TAU;
      g.strokeStyle = `rgba(196,102,204,${0.16 + R() * 0.22})`; g.lineWidth = 1;
      g.beginPath();
      g.moveTo(cx, cy);
      g.quadraticCurveTo(cx + Math.cos(a + 0.4) * rx * 0.5, cy + Math.sin(a + 0.4) * ry * 0.5,
        cx + Math.cos(a) * rx * 0.85, cy + Math.sin(a) * ry * 0.85);
      g.stroke();
    }
    // 발광 포자
    for (let i = 0; i < 12; i++) {
      const a = R() * TAU, r = R() * 0.85;
      g.fillStyle = R() > 0.5 ? 'rgba(232,150,245,0.6)' : 'rgba(150,240,190,0.32)';
      g.beginPath(); g.arc(cx + Math.cos(a) * rx * r, cy + Math.sin(a) * ry * r, 0.6 + R() * 0.8, 0, TAU); g.fill();
    }
    g.restore();
  }

  /** 성큰 계열 육질 몸체 (3D 입체) */
  function sunkenBody(g, cx, cy, big, type) {
    const FLESH = type === 2 ? '#6a2f46' : type === 1 ? '#632f3c' : '#5c3038';
    const FLESH_HI = type === 2 ? '#e090b0' : type === 1 ? '#d08a86' : '#c47e78';
    const FLESH_LO = '#1c0a12';
    // 점막 패치
    creepPatch(g, cx, cy + 10, 30 * big, 16 * big, 9001 + type);
    // 받침 살덩이 (다층)
    orb(g, cx, cy + 7.4, 20.5 * big, 8.6 * big, shade(FLESH, -0.5), { hi: shade(FLESH, -0.1), lo: '#0e0408', rim: 'rgba(255,150,200,0.25)' });
    orb(g, cx, cy + 4.4, 18.6 * big, 8.0 * big, shade(FLESH, -0.2), { hi: FLESH, lo: FLESH_LO });
    // 주름진 육질 기둥
    orb(g, cx, cy + 0.6, 14.6 * big, 10.4 * big, FLESH, { hi: FLESH_HI, lo: FLESH_LO, rim: 'rgba(255,170,200,0.45)', spec: 'rgba(255,235,240,0.5)' });
    orb(g, cx - 1.2 * big, cy - 2.8 * big, 9.6 * big, 6.6 * big, shade(FLESH, 0.14), { hi: '#f0b4a8', lo: shade(FLESH, -0.25), line: 'rgba(20,8,12,0.4)' });
    // 주름 (곡선 요철)
    for (let i = -2; i <= 2; i++) {
      if (!i) continue;
      curve(g, [[cx + i * 4.2 * big, cy - 9.4 * big], [cx + i * 5.0 * big, cy - 3.0 * big], [cx + i * 4.0 * big, cy + 4.0 * big]], 'rgba(40,16,22,0.5)', 1.3);
      curve(g, [[cx + i * 4.2 * big + 0.5, cy - 9.3 * big], [cx + i * 5.0 * big + 0.5, cy - 3.0 * big], [cx + i * 4.0 * big + 0.5, cy + 3.8 * big]], 'rgba(255,190,200,0.28)', 0.7);
    }
    // 갑각 가시 테두리 (원뿔형 뿔)
    const n = type === 2 ? 11 : type === 1 ? 9 : 8;
    for (let i = 0; i < n; i++) {
      const a = -Math.PI * 0.95 + i * (Math.PI * 1.9 / (n - 1));
      const bx = cx + Math.cos(a) * 14.2 * big, by = cy - 4.4 * big + Math.sin(a) * 6.8 * big;
      const ex = cx + Math.cos(a) * 22.0 * big, ey = cy - 9.4 * big + Math.sin(a) * 12.4 * big;
      const c1 = type === 2 ? '#f2d488' : '#e2d2b0';
      spike(g, bx, by, ex, ey, 4.4 * big, i % 2 ? c1 : shade(c1, -0.18));
      line(g, bx + 0.6, by - 0.4, ex - 0.4, ey + 0.6, 'rgba(255,250,235,0.55)', 0.7);
    }
    // 중앙 아가리 (3D 구멍 + 발광 육질)
    const my = cy - 8.0 * big, mr = type === 2 ? 7.6 : type === 1 ? 6.6 : 5.8;
    orb(g, cx, my, mr * 1.3 * big * 0.9, mr * 0.72 * big * 0.9, '#2a0a24', { hi: '#7a2a66', lo: '#0c020a', line: 'rgba(12,4,10,0.8)' });
    orb(g, cx, my, mr * 1.02, mr * 0.54, type === 2 ? '#8a1f7a' : '#6a1a62', { hi: '#ff8ae8', lo: '#2c0726', line: false });
    orb(g, cx, my, mr * 0.62, mr * 0.32, type === 2 ? '#ff7ae0' : type === 1 ? '#e464cc' : '#c04cb4', { hi: '#fff0ff', lo: '#7a1a70', line: false });
    orb(g, cx - mr * 0.12, my - mr * 0.06, mr * 0.26, mr * 0.14, '#ffe0ff', { line: false, spec: 'rgba(255,255,255,0.9)' });
    glow(g, cx, my, mr * 2.6, type === 2 ? 'rgba(255,140,240,0.5)' : 'rgba(220,110,220,0.4)');
    // 이빨 고리
    for (let i = 0; i < 10; i++) {
      const a = i / 10 * TAU;
      const px = cx + Math.cos(a) * mr * 0.98, py = my + Math.sin(a) * mr * 0.54;
      const tx = cx + Math.cos(a) * mr * 0.7, ty = my + Math.sin(a) * mr * 0.38;
      spike(g, px, py, tx, ty, 2.2, '#f4ead0');
    }
    // 킹 성큰: 황금 왕관 뿔
    if (type === 2) {
      for (let i = -3; i <= 3; i++) {
        const bx = cx + i * 5.2, top = cy - 27.4 + Math.abs(i) * 1.6;
        spike(g, bx, cy - 15.4, bx, top, 4.2, '#e8c96a');
        line(g, bx - 0.6, cy - 16.4, bx, top + 1.8, 'rgba(255,250,220,0.8)', 0.8);
        orb(g, bx, top - 0.6, 1.4, 1.4, '#fff0b0', { hi: '#ffffff', lo: '#c08a20', line: 'rgba(40,26,6,0.5)', lw: 0.4 });
      }
    }
  }

  function photonCannonSprite(g, cx, cy) {
    const GOLD = '#d8ad4a', HI = '#fff0b4', LO = '#5a3c12', GOLD_LO = LO;
    // 3각 황금 받침
    for (let i = 0; i < 3; i++) {
      const a = -Math.PI / 2 + i * TAU / 3;
      const bx = cx + Math.cos(a) * 15.0, by = cy + 10.4 + Math.sin(a) * 7.0;
      limb(g, cx + Math.cos(a) * 4.6, cy + 6.4, cx + Math.cos(a) * 10.4, cy + 8.6 + Math.sin(a) * 4.0, bx, by, 4.6, 2.6, shade(GOLD, -0.16), { hi: HI });
      orb(g, bx, by, 2.6, 2.0, GOLD, { hi: HI, lo: LO });
    }
    // 받침 링 (다층 원반)
    orb(g, cx, cy + 8.6, 15.4, 6.6, shade(GOLD, -0.35), { hi: shade(GOLD, 0.1), lo: LO });
    orb(g, cx, cy + 7.0, 14.2, 5.8, GOLD, { hi: HI, lo: GOLD_LO, rim: 'rgba(255,250,220,0.6)' });
    orb(g, cx, cy + 5.6, 11.6, 4.6, '#f0d47a', { hi: '#fffbe8', lo: GOLD });
    orb(g, cx, cy + 4.8, 8.6, 3.4, '#8a6d24', { hi: '#d8b860', lo: '#3a2a0a' });
    // 황금 기둥 (원통형)
    cyl(g, cx, cy - 8.8, 8.6, 14.6, GOLD, { hi: '#fff6cc' });
    cyl(g, cx, cy - 7.6, 4.2, 13.0, '#f0d47a', { hi: '#ffffff', cap: false });
    // 상단 링 + 프롱 (플라즈마 구체를 감쌈)
    orb(g, cx, cy - 8.8, 10.6, 4.8, shade(GOLD, -0.3), { hi: GOLD, lo: LO });
    orb(g, cx, cy - 10.0, 9.8, 4.4, GOLD, { hi: HI, lo: GOLD_LO, rim: 'rgba(255,250,220,0.6)' });
    orb(g, cx, cy - 10.0, 6.8, 3.0, '#5c4a18', { hi: '#c8a850', lo: '#2a1e08' });
    for (const s of [-1, 1]) {
      blade(g, cx + s * 6.6, cy - 11.0, cx + s * 11.4, cy - 16.0, cx + s * 9.0, cy - 8.6, 3.2, '#e8c96a', '#fffbe8');
      blade(g, cx + s * 3.4, cy - 12.6, cx + s * 6.0, cy - 18.6, cx + s * 6.6, cy - 11.4, 2.4, '#f0d47a', '#fffbe8');
    }
  }

  function siegeHullSprite(g, cx, cy) {
    const MET = '#5c6f7e', HI = '#c4d8e6', LO = '#18222c';
    // 전개 앵커 4개
    for (const s of [-1, 1]) {
      for (const off of [-11, 11]) {
        const bx = cx + off, by = cy + 6.0;
        limb(g, bx, by, bx + s * 8.4, by + 4.4, bx + s * 11.6, by + 9.6, 3.8, 2.0, '#3b4c5a', { hi: '#9cb4c6' });
        plate(g, [[bx + s * 9.6, by + 9.0], [bx + s * 15.0, by + 9.0], [bx + s * 14.0, by + 12.0], [bx + s * 9.0, by + 12.0]], '#222e38', { hi: '#8a9eb0', lo: '#0a1014' });
      }
    }
    // 궤도/하부 차체
    plate(g, [[cx - 17.0, cy + 1.0], [cx - 18.4, cy + 5.0], [cx - 15.0, cy + 9.6], [cx + 15.0, cy + 9.6], [cx + 18.4, cy + 5.0], [cx + 17.0, cy + 1.0]], '#2c3a44', { hi: '#8ea4b4', lo: '#0a1014' });
    for (let i = 0; i < 6; i++) {
      orb(g, cx - 12.4 + i * 5.0, cy + 6.8, 2.4, 2.4, '#435664', { hi: '#9cb4c4', lo: '#101820', line: 'rgba(4,8,12,0.6)', lw: 0.5 });
    }
    // 상부 차체
    plate(g, [[cx - 16.2, cy + 1.6], [cx - 13.4, cy - 5.8], [cx - 8.0, cy - 9.0], [cx + 8.0, cy - 9.0], [cx + 13.4, cy - 5.8], [cx + 16.2, cy + 1.6], [cx + 11.6, cy + 3.4], [cx - 11.6, cy + 3.4]], MET, { hi: HI, lo: LO, hl: 'rgba(240,252,255,0.7)' });
    plate(g, [[cx - 9.8, cy - 2.6], [cx - 7.0, cy - 7.6], [cx + 7.0, cy - 7.6], [cx + 9.8, cy - 2.6], [cx + 6.0, cy - 0.6], [cx - 6.0, cy - 0.6]], shade(MET, 0.22), { hi: '#eefaff', lo: MET, lw: 0.55 });
    // 장갑 판 이음매 + 해치
    for (let i = -1; i <= 1; i++) line(g, cx + i * 5.6, cy - 7.2, cx + i * 5.6, cy + 2.6, 'rgba(16,26,34,0.55)', 0.9);
    orb(g, cx - 11.6, cy + 2.6, 3.6, 2.0, '#1d262d', { hi: '#5a6e7e', lo: '#080c10' });
    orb(g, cx + 11.6, cy + 2.6, 3.6, 2.0, '#1d262d', { hi: '#5a6e7e', lo: '#080c10' });
    // 후면 배기구 발광 (완쪽 왼쪽)
    glow(g, cx - 17.6, cy - 2.6, 5.2, 'rgba(255,140,60,0.55)');
    orb(g, cx - 16.4, cy - 2.6, 2.0, 2.4, '#ffb060', { hi: '#fff0c0', lo: '#a04a10', line: false });
  }

  function lurkerBodySprite(g, cx, cy) {
    creepPatch(g, cx, cy + 8.4, 27 * 1.0, 14.4, 9007);
    // 받침
    orb(g, cx, cy + 6.2, 18.4, 8.4, '#2a1a34', { hi: '#5c3e6c', lo: '#0e0814' });
    orb(g, cx, cy + 3.4, 16.4, 7.6, '#42304e', { hi: '#7a5e8c', lo: '#1a1024' });
    // 둥근 등껍질 (다층 판)
    orb(g, cx, cy - 1.6, 14.6, 8.8, '#56396a', { hi: '#b08cc8', lo: '#1c1028', rim: 'rgba(230,180,255,0.45)' });
    orb(g, cx - 0.8, cy - 3.4, 11.6, 6.6, '#6e4c84', { hi: '#c8a4e0', lo: '#32203e', line: 'rgba(16,8,24,0.5)' });
    // 갑각 판 겹침
    for (let i = -2; i <= 2; i++) {
      curve(g, [[cx + i * 5.2, cy - 8.6], [cx + i * 5.8, cy - 2.0], [cx + i * 5.0, cy + 4.0]], 'rgba(20,10,28,0.55)', 1.1);
      curve(g, [[cx + i * 5.2 - 0.5, cy - 8.2], [cx + i * 5.8 - 0.5, cy - 2.0], [cx + i * 5.0 - 0.5, cy + 3.6]], 'rgba(240,210,255,0.3)', 0.7);
    }
    // 등 가시 다발
    for (let i = -4; i <= 4; i++) {
      const bx = cx + i * 3.2;
      spike(g, bx, cy - 2.4, bx - 0.2, cy - 13.6 - Math.abs(i) * 0.7, 3.0, i % 2 ? '#d8c0ec' : '#a284b8');
      line(g, bx - 0.3, cy - 3.4, bx - 0.2, cy - 12.0, 'rgba(255,250,255,0.5)', 0.6);
    }
    // 다리
    for (let i = -2; i <= 2; i++) limb(g, cx + i * 5.2, cy + 4.4, cx + i * 7.4, cy + 8.2, cx + i * 8.6, cy + 11.0, 2.2, 1.0, '#2a1e33', { hi: '#6c5280' });
    // 배 밑 발광
    glow(g, cx, cy + 4.0, 10.5, 'rgba(200,150,240,0.45)');
    orb(g, cx, cy + 4.0, 4.6, 2.0, '#d0a8e8', { hi: '#ffffff', lo: '#6a3a8a', line: false });
  }

  function detectorSprite(g, cx, cy) {
    const MET = '#4f6a86', HI = '#bcd8f0', LO = '#122030';
    // 3각 강철 받침
    for (let i = 0; i < 3; i++) {
      const a = -Math.PI / 2 + i * TAU / 3;
      limb(g, cx + Math.cos(a) * 3.6, cy + 6.0, cx + Math.cos(a) * 10.4, cy + 9.6 + Math.sin(a) * 4.4,
        cx + Math.cos(a) * 16.0, cy + 11.6 + Math.sin(a) * 6.2, 4.4, 2.4, shade(MET, -0.16), { hi: HI });
      orb(g, cx + Math.cos(a) * 16.0, cy + 11.6 + Math.sin(a) * 6.2, 2.4, 1.9, MET, { hi: HI, lo: LO });
    }
    orb(g, cx, cy + 9.6, 15.2, 6.0, shade(MET, -0.35), { hi: shade(MET, 0.1), lo: LO });
    orb(g, cx, cy + 8.0, 13.6, 5.4, MET, { hi: HI, lo: LO, rim: 'rgba(200,235,255,0.5)' });
    // 기둥 (원통)
    cyl(g, cx, cy - 3.4, 7.8, 11.6, MET, { hi: HI });
    cyl(g, cx, cy - 2.6, 3.6, 10.0, '#7c9cba', { hi: '#eaf6ff', cap: false });
    // 레이더 돔 (구형)
    orb(g, cx, cy - 10.4, 13.6, 8.8, '#35577a', { hi: '#9cd4f8', lo: '#101e30', rim: 'rgba(180,235,255,0.55)', spec: 'rgba(255,255,255,0.65)' });
    orb(g, cx - 1.0, cy - 11.4, 10.2, 6.0, '#5c8fbc', { hi: '#e0f6ff', lo: '#2a4c70', line: 'rgba(10,24,40,0.45)' });
    orb(g, cx - 2.0, cy - 12.4, 5.6, 3.0, '#9fd3f2', { hi: '#ffffff', lo: '#4580b0', line: false });
    // 측면 스캐너 그릴
    for (const s of [-1, 1]) {
      plate(g, [[cx + s * 10.6, cy - 2.0], [cx + s * 16.6, cy - 5.4], [cx + s * 16.6, cy + 2.4], [cx + s * 10.6, cy + 4.0]], '#31455a', { hi: '#8fb4d4', lo: '#0e1a26', lw: 0.55 });
      for (let i = 0; i < 3; i++) line(g, cx + s * 12.2, cy - 1.4 + i * 1.5, cx + s * 15.6, cy - 2.2 + i * 1.5, 'rgba(120,200,255,0.5)', 0.8);
    }
    // 안테나 + 홍색 비콘
    line(g, cx, cy - 18.4, cx, cy - 28.6, '#c8e0f0', 1.8);
    line(g, cx - 1.0, cy - 17.4, cx, cy - 28.6, 'rgba(255,255,255,0.5)', 0.6);
    orb(g, cx, cy - 29.4, 2.4, 2.4, '#ff5a4a', { hi: '#ffd0c0', lo: '#a01810', line: 'rgba(30,6,4,0.6)' });
    glow(g, cx, cy - 29.4, 8.0, 'rgba(255,90,60,0.85)');
    glow(g, cx, cy - 10.4, 16.0, 'rgba(110,200,255,0.4)');
  }

  function towerSprite(type) {
    const key = 'tw' + type;
    return sprite(key, TOWER_W, TOWER_H, (g, w, h) => {
      const cx = w / 2, cy = h * 0.62;
      if (type <= 2) {
        const big = type === 2 ? 1.18 : type === 1 ? 1.08 : 1;
        sunkenBody(g, cx, cy, big, type);
      } else if (type === 3) {
        photonCannonSprite(g, cx, cy);
      } else if (type === 4) {
        siegeHullSprite(g, cx, cy);
      } else if (type === 5) {
        lurkerBodySprite(g, cx, cy);
      } else if (type === 6) {
        detectorSprite(g, cx, cy);
      }
    }, TOWER_PW, TOWER_PH);
  }

  function drawTower(ctx, type, x, y, time, st) {
    const spr = towerSprite(type);
    const fireAge = st && st.fa != null ? time - st.fa : 99;
    const aim = st && st.aim != null ? st.aim : -Math.PI / 2;
    const dw = TOWER_PW * 1.28, dh = TOWER_PH * 1.28;
    // 성큰·러커: 점막 발광 + 촉수/가시를 몸체 아래(뒤)에 먼저
    if (type <= 2) {
      const big = type === 2 ? 1.2 : type === 1 ? 1.1 : 1;
      // 크립 바닥 (타워보다 넓게, 부드러운 발광)
      ctx.save();
      const cp = 0.7 + Math.sin(time * 2.0 + x * 0.05) * 0.3;
      const gcol = type === 2 ? '255,120,230' : '190,90,200';
      ctx.fillStyle = rgrad(ctx, x, y + 6, 2, 30 * big, [[0, `rgba(${gcol},${0.3 * cp + 0.12})`], [0.6, 'rgba(90,36,100,0.24)'], [1, 'rgba(40,16,46,0)']]);
      ctx.beginPath(); ctx.ellipse(x, y + 6, 30 * big, 16 * big, 0, 0, TAU); ctx.fill();
      ctx.restore();
      drawTentacles(ctx, x, y, time, type, aim, fireAge);
    }
    if (type === 5) drawLurkerSpines(ctx, x, y, time, aim, fireAge);
    if (type === 3) {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const gg = rgrad(ctx, x, y - 8, 1, 24, [[0, 'rgba(120,220,255,0.26)'], [1, 'rgba(40,120,220,0)']]);
      ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(x, y - 8, 24, 0, TAU); ctx.fill();
      ctx.restore();
    }
    if (type === 6) {
      // 탐지탑: 회전하는 스캔 링
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const a0 = (time * 1.4) % TAU;
      for (let i = 0; i < 2; i++) {
        const a = a0 + i * Math.PI;
        const sweep = rgrad(ctx, x + Math.cos(a) * 10, y - 10 + Math.sin(a) * 6, 1, 28,
          [[0, 'rgba(120,220,255,0.32)'], [1, 'rgba(40,120,220,0)']]);
        ctx.fillStyle = sweep; ctx.beginPath(); ctx.arc(x, y - 10, 28, 0, TAU); ctx.fill();
      }
      ctx.strokeStyle = 'rgba(110,210,255,0.5)'; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(x, y - 8, 15 + Math.sin(time * 2.4) * 1.5, 0, TAU); ctx.stroke();
      ctx.restore();
    }
    // 부드러운 바닥 그림자
    groundShadow(ctx, x + 2, y + 9, dw * 0.42, dh * 0.17, 0.46);
    // 몸체 스프라이트
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(spr, x - dw / 2, y - dh * 0.66, dw, dh);
    // 성큰 아가리 발광 맥동 (실시간 연속)
    if (type <= 2) {
      const big = type === 2 ? 1.2 : type === 1 ? 1.1 : 1;
      const p = 0.55 + Math.sin(time * 3.2 + x) * 0.25;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = rgrad(ctx, x, y - 8 * big, 1, 13 * big,
        [[0, type === 2 ? `rgba(255,150,245,${0.4 * p + 0.2})` : `rgba(230,110,225,${0.34 * p + 0.16})`], [1, 'rgba(120,30,130,0)']]);
      ctx.beginPath(); ctx.arc(x, y - 8 * big, 13 * big, 0, TAU); ctx.fill();
      ctx.restore();
    }
    if (type === 3) drawCannonHead(ctx, x, y, time, aim, fireAge);
    else if (type === 4) drawTankHead(ctx, x, y, time, aim, fireAge);
  }

  /** 성큰 촉수 — 3D 입체 가시 촉수(공격 시 목표 방향으로 채찍질) */
  function drawTentacles(ctx, x, y, time, type, aim, fireAge) {
    const n = type === 2 ? 9 : type === 1 ? 8 : 7;
    const big = type === 2 ? 1.2 : type === 1 ? 1.1 : 1;
    const glowCol = type === 2 ? '#ffd0ff' : type === 1 ? '#e8b4ff' : '#d09cf4';
    const mid = type === 2 ? '#9a4aaa' : '#7a4088';
    const dark = type === 2 ? '#4a1f50' : '#3a1c40';
    const hi = type === 2 ? '#f0b4f8' : '#c890d8';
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
      let w0 = 4.8 * big, w1 = 1.3;
      let striking = false;
      if (fireAge < 0.42) {
        const t = fireAge / 0.42;
        const near = Math.abs(((base - aim + Math.PI * 3) % TAU) - Math.PI);
        if (near < 1.35) {
          const k = t < 0.28 ? t / 0.28 : t < 0.6 ? 1 : 1 - (t - 0.6) / 0.4;
          ang = ang + (aim - ang) * 0.9;
          len = len + (34 * big - len) * k;
          curveAmt *= 0.2;
          w0 = 6.8 * big; w1 = 1.8;
          striking = true;
        }
      }
      const bx = x + Math.cos(base) * 9 * big;
      const by = y + 2 + Math.sin(base) * 5.6 * big;
      const mx = bx + Math.cos(ang) * len * 0.55 - Math.sin(ang) * curveAmt;
      const my = by + Math.sin(ang) * len * 0.55 + Math.cos(ang) * curveAmt;
      const ex = bx + Math.cos(ang) * len, ey = by + Math.sin(ang) * len;
      // 바닥 그림자
      ctx.globalAlpha = 0.4;
      taperLine(ctx, bx, by + 2.2, mx, my + 2.6, ex, ey + 2.2, w0 * 1.15, w1, '#0a040c');
      ctx.globalAlpha = 1;
      // 입체 3패스 (외곽 → 몸통 → 하이라이트)
      taperLine(ctx, bx, by, mx, my, ex, ey, w0 + 1.2, w1 + 0.8, 'rgba(10,4,12,0.85)');
      taperLine(ctx, bx, by, mx, my, ex, ey, w0, w1, dark);
      taperLine(ctx, bx, by - 0.4, mx, my - 0.6, ex, ey - 0.2, w0 * 0.68, w1 * 0.85, mid);
      taperLine(ctx, bx - 0.5, by - 0.9, mx - 0.6, my - 1.1, ex - 0.4, ey - 0.6, w0 * 0.26, w1 * 0.3, hi);
      // 가시 끝 (발광)
      poly(ctx, [[ex + Math.cos(ang) * 4.6, ey + Math.sin(ang) * 4.6],
        [ex + Math.cos(ang + 2.2) * 2.4, ey + Math.sin(ang + 2.2) * 2.4],
        [ex + Math.cos(ang - 2.2) * 2.4, ey + Math.sin(ang - 2.2) * 2.4]], striking ? '#ffe6ff' : '#e0b4f4', 'rgba(16,6,20,0.6)', 0.5);
      ctx.fillStyle = striking ? '#fff4ff' : glowCol;
      ctx.beginPath(); ctx.arc(ex, ey, striking ? 2.4 : 1.4, 0, TAU); ctx.fill();
      if (striking) glow(ctx, ex, ey, 6.5, 'rgba(255,170,255,0.75)');
    }
    // 공격 임팩트
    if (fireAge < 0.32) {
      const a = 1 - fireAge / 0.32;
      const hx = x + Math.cos(aim) * 38, hy = y + 2 + Math.sin(aim) * 38;
      ctx.save();
      ctx.globalAlpha = a * 0.95;
      ctx.fillStyle = rgrad(ctx, hx, hy, 0, 4 + (1 - a) * 10, [[0, '#fff4ff'], [0.45, 'rgba(240,150,255,0.8)'], [1, 'rgba(180,60,220,0)']]);
      ctx.beginPath(); ctx.arc(hx, hy, 4 + (1 - a) * 10, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(255,210,255,0.8)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(hx, hy, 8 + (1 - a) * 14, 0, TAU); ctx.stroke();
      ctx.restore();
    }
  }

  function drawCannonHead(ctx, x, y, time, aim, fireAge) {
    ctx.save();
    ctx.translate(x, y - 12);
    // 부유하는 플라즈마 구체 (맥동)
    const chg = Math.min(1, Math.max(0, 1 - fireAge / 0.42));
    const p = 0.88 + Math.sin(time * 4.2) * 0.12;
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const gg = rgrad(ctx, 0, 0, 1, (15 + chg * 5) * p, [[0, 'rgba(210,248,255,0.98)'], [0.35, 'rgba(100,200,255,0.65)'], [1, 'rgba(40,110,220,0)']]);
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(0, 0, (15 + chg * 5) * p, 0, TAU); ctx.fill();
    ctx.restore();
    orb(ctx, 0, 0, 4.8, 4.8, '#8fe6ff', { hi: '#ffffff', lo: '#2a7ac8', line: 'rgba(12,40,80,0.45)' });
    orb(ctx, -1.1, -1.2, 2.4, 2.4, '#ffffff', { line: false, spec: false });
    // 회전하는 황금 프롱 링
    ctx.strokeStyle = 'rgba(200,250,255,0.9)'; ctx.lineWidth = 1.7;
    ctx.beginPath(); ctx.ellipse(0, 0, 8.2, 3.4, Math.sin(time * 1.4) * 0.5, 0, TAU); ctx.stroke();
    ctx.strokeStyle = 'rgba(130,210,255,0.75)'; ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.ellipse(0, 0, 3.4, 8.2, Math.cos(time * 1.1) * 0.5, 0, TAU); ctx.stroke();
    // 충전 스파크
    if (chg > 0.05) {
      for (let i = 0; i < 3; i++) {
        const a = time * 7 + i * 2.1;
        line(ctx, Math.cos(a) * (6 + chg * 3), Math.sin(a) * (6 + chg * 3), Math.cos(a + 0.3) * (10 + chg * 3), Math.sin(a + 0.3) * (10 + chg * 3), 'rgba(230,250,255,0.8)', 1.0);
      }
    }
    ctx.restore();
    if (fireAge < 0.16) {
      const a = 1 - fireAge / 0.16;
      ctx.save();
      ctx.globalAlpha = a;
      ctx.globalCompositeOperation = 'lighter';
      // 빔
      const bx0 = x + Math.cos(aim) * 8, by0 = y - 12 + Math.sin(aim) * 8;
      const bx1 = x + Math.cos(aim) * 34, by1 = y - 12 + Math.sin(aim) * 34;
      ctx.strokeStyle = 'rgba(150,235,255,0.5)'; ctx.lineWidth = 8; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(bx0, by0); ctx.lineTo(bx1, by1); ctx.stroke();
      ctx.strokeStyle = '#dff8ff'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(bx0, by0); ctx.lineTo(bx1, by1); ctx.stroke();
      ctx.restore();
    }
  }

  function drawTankHead(ctx, x, y, time, aim, fireAge) {
    const recoil = fireAge < 0.3 ? (1 - fireAge / 0.3) * 7 : 0;
    ctx.save();
    ctx.translate(x, y - 8);
    // 부드러운 포탑 그림자
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    ctx.beginPath(); ctx.ellipse(1.5, 1.5, 9.5, 8.0, 0, 0, TAU); ctx.fill();
    ctx.rotate(aim);
    // 포탑 (3D 돔)
    orb(ctx, 0, 0, 8.6, 7.6, '#4e6274', { hi: '#cfe2f2', lo: '#16222c', rim: 'rgba(200,230,255,0.5)' });
    orb(ctx, -0.8, -1.2, 6.6, 5.4, '#6c8296', { hi: '#eaf6ff', lo: '#40566a', line: 'rgba(10,18,26,0.5)' });
    // 포방패
    plate(ctx, [[2.2, -3.6], [10.6, -4.4], [10.6, 4.4], [2.2, 3.6]], '#485a6a', { hi: '#bcd2e2', lo: '#141e28' });
    // 포신 (원통형 + 하이라이트)
    plate(ctx, [[5.0 - recoil, -2.7], [24.6 - recoil, -2.0], [24.6 - recoil, 2.0], [5.0 - recoil, 2.7]], '#5e7284', { hi: '#cfe2f0', lo: '#1a2630' });
    ctx.fillStyle = 'rgba(255,255,255,0.5)';
    ctx.fillRect(7 - recoil, -1.8, 16.4, 1.1);
    // 포구 제동기
    plate(ctx, [[22.2 - recoil, -3.7], [27.6 - recoil, -3.2], [27.6 - recoil, 3.2], [22.2 - recoil, 3.7]], '#3e4e5c', { hi: '#a8bccc', lo: '#101820' });
    orb(ctx, -3.4, -0.4, 1.8, 1.6, '#6fd8ff', { hi: '#ffffff', lo: '#1a5fa8', line: false });
    glow(ctx, -3.4, -0.4, 4.6, 'rgba(110,210,255,0.55)');
    ctx.restore();
    if (fireAge < 0.18) {
      const a = 1 - fireAge / 0.18;
      ctx.save();
      ctx.globalAlpha = a;
      const bx = x + Math.cos(aim) * 28, by = y - 8 + Math.sin(aim) * 28;
      ctx.globalCompositeOperation = 'lighter';
      const r = 10 + (1 - a) * 16;
      ctx.fillStyle = rgrad(ctx, bx, by, 0, r, [[0, '#fff8dc'], [0.3, '#ffc060'], [0.65, 'rgba(255,130,40,0.55)'], [1, 'rgba(255,90,20,0)']]);
      ctx.beginPath(); ctx.arc(bx, by, r, 0, TAU); ctx.fill();
      // 연기 링
      ctx.strokeStyle = 'rgba(210,200,190,0.40)'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.arc(bx, by, 8 + (1 - a) * 18, 0, TAU); ctx.stroke();
      ctx.restore();
    }
  }

  function drawLurkerSpines(ctx, x, y, time, aim, fireAge) {
    const k = fireAge < 0.34 ? (1 - fireAge / 0.34) : 0;
    ctx.save();
    ctx.translate(x, y - 2);
    // 가시 다발 7개 (3D 입체)
    for (let i = -3; i <= 3; i++) {
      const a = aim + i * 0.09;
      const len = 11 + k * 22;
      const ex = Math.cos(a) * len, ey = Math.sin(a) * len;
      const cx2 = Math.cos(a) * len * 0.5 + Math.cos(a + 1.57) * i * 1.2, cy2 = Math.sin(a) * len * 0.5 + Math.sin(a + 1.57) * i * 1.2;
      taperLine(ctx, 0, 0, cx2, cy2 + 1.4, ex, ey + 1.4, 3.4, 1.0, 'rgba(10,6,14,0.65)');
      taperLine(ctx, 0, 0, cx2, cy2, ex, ey, 2.8, 0.8, '#7a5894');
      taperLine(ctx, -0.3, -0.3, cx2 - 0.2, cy2 - 0.4, ex, ey, 1.4, 0.5, k > 0.4 ? '#f4e0ff' : '#c0a2dc');
      poly(ctx, [[ex + Math.cos(a) * 4.4, ey + Math.sin(a) * 4.4],
        [ex + Math.cos(a + 0.26) * 2.0, ey + Math.sin(a + 0.26) * 2.0],
        [ex + Math.cos(a - 0.26) * 2.0, ey + Math.sin(a - 0.26) * 2.0]], k > 0.4 ? '#fff4ff' : '#d8c0ec', 'rgba(20,10,28,0.55)', 0.45);
      if (k > 0.4) glow(ctx, ex, ey, 5.0, 'rgba(240,190,255,0.65)');
    }
    // 지면 균열/먼지 링
    if (k > 0) {
      ctx.strokeStyle = `rgba(210,170,240,${0.45 * k})`; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.ellipse(0, 2, 15 + (1 - k) * 16, 6 + (1 - k) * 7, 0, 0, TAU); ctx.stroke();
    }
    ctx.restore();
  }

  // =====================================================================
  // 출구 기지(넥서스 수정탑) + 크립 맥동
  // =====================================================================
  function drawBase(ctx, x, y, time, ratio) {
    ctx.save();
    const pulse = 0.55 + Math.sin(time * 2.2) * 0.12;
    // 위험 반경 표시(생명 건물 요새 바닥)
    const grd = rgrad(ctx, x, y + 8, 2, 50,
      [[0, `rgba(255,120,90,${0.22 * pulse + 0.10})`], [0.55, 'rgba(150,60,150,0.18)'], [1, 'rgba(40,16,44,0)']]);
    ctx.fillStyle = grd; ctx.beginPath(); ctx.arc(x, y + 8, 50, 0, TAU); ctx.fill();
    // 요새 외곽 방어벽 (8각 황금·강철 성벽)
    groundShadow(ctx, x + 1, y + 15, 36, 15, 0.55);
    for (let i = 0; i < 8; i++) {
      const a = i / 8 * TAU + 0.39;
      const px = x + Math.cos(a) * 28, py = y + 8 + Math.sin(a) * 12;
      orb(ctx, px, py, 5.2, 4.2, i % 2 ? '#6a8aa8' : '#c9a24a', { hi: '#f0f6ff', lo: '#1a2632', rim: 'rgba(255,240,200,0.55)' });
      if (i % 2 === 0) { spike(ctx, px, py - 2.4, px, py - 9.0, 4.0, '#e8d8b0'); }
    }
    // 넥서스 받침 (황금 링 다층)
    orb(ctx, x, y + 13.4, 25, 10.4, '#22182a', { hi: '#5a4064', lo: '#0c0810' });
    orb(ctx, x, y + 11.8, 23, 9.4, '#4c3254', { hi: '#9a7ba6', lo: '#1a1020' });
    orb(ctx, x, y + 10.6, 20, 8.0, '#8a6f2a', { hi: '#f0d47a', lo: '#3a2a0a' });
    orb(ctx, x, y + 9.8, 17, 6.8, '#d8b45c', { hi: '#fff6cc', lo: '#7a5c1e', rim: 'rgba(255,250,220,0.6)' });
    orb(ctx, x, y + 9.2, 13, 5.0, '#6e5518', { hi: '#b89440', lo: '#2a1e08' });
    // 생명 건물 보호막(남은 HP 비례)
    if (ratio < 0.999) {
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      ctx.strokeStyle = `rgba(120,225,255,${0.2 + 0.25 * ratio})`; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.ellipse(x, y - 6, 30, 30, 0, 0, TAU); ctx.stroke();
      ctx.restore();
    }
    // 수정탑 지지 기둥 (양쪽 날개)
    for (const s of [-1, 1]) {
      plate(ctx, [[x + s * 13.6, y + 9.4], [x + s * 17.6, y - 3.4], [x + s * 22.0, y + 7.6]], '#3a2c3c', { hi: '#a48cb0', lo: '#120c16' });
      plate(ctx, [[x + s * 14.8, y + 8.4], [x + s * 17.6, y + 0.6], [x + s * 20.0, y + 7.4]], '#7a5f80', { hi: '#d0b6d8', lo: '#3a2c3c', lw: 0.5 });
      // 작은 수정 결정
      orb(ctx, x + s * 19.4, y - 5.4 - (s > 0 ? 2 : 0), 2.6, 4.4, '#6fd8ff', { hi: '#ffffff', lo: '#2060b0', rot: s * 0.3 });
      glow(ctx, x + s * 19.4, y - 5.4 - (s > 0 ? 2 : 0), 7.0, 'rgba(110,210,255,0.5)');
    }
    // 수정 본체 (3D 다면체)
    const h = 30 * (0.45 + 0.55 * ratio);
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = rgrad(ctx, x, y - 4, 2, 40 * (0.6 + ratio * 0.5),
      [[0, `rgba(150,220,255,${0.5 * pulse + 0.2})`], [1, 'rgba(30,90,200,0)']]);
    ctx.beginPath(); ctx.arc(x, y - 4, 40 * (0.6 + ratio * 0.5), 0, TAU); ctx.fill();
    ctx.restore();
    // 왼면 / 오른면 / 중앙 면 (각도별 명암)
    const topY = y - h, midY = y - h * 0.42, botY = y + 6;
    plate(ctx, [[x, topY], [x - 11, midY], [x - 7, botY], [x - 1, botY + 0.5], [x - 2, topY + h * 0.55]], '#2a78d0', { hi: '#bfe8ff', lo: '#103a80', lw: 0.7 });
    plate(ctx, [[x, topY], [x + 11, midY], [x + 7, botY], [x + 1, botY + 0.5], [x + 2, topY + h * 0.55]], '#5fc0ff', { hi: '#f0fcff', lo: '#1a5aa8', lw: 0.7 });
    plate(ctx, [[x, topY], [x - 2, topY + h * 0.55], [x - 1, botY + 0.5], [x + 1, botY + 0.5], [x + 2, topY + h * 0.55]], '#cdf6ff', { hi: '#ffffff', lo: '#7fd0ff', lw: 0.6 });
    // 꼭대기 하이라이트
    orb(ctx, x - 0.6, topY + 2.2, 1.8, 2.4, '#ffffff', { line: false, spec: false });
    // 라이프 감소 균열
    if (ratio < 0.7) {
      ctx.strokeStyle = 'rgba(24,8,44,0.9)'; ctx.lineWidth = 1.7; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x - 2, y - h * 0.8); ctx.lineTo(x + 2, y - h * 0.45);
      ctx.lineTo(x - 1.5, y - 4); ctx.lineTo(x + 1, y + 4); ctx.stroke();
      ctx.strokeStyle = 'rgba(180,240,255,0.5)'; ctx.lineWidth = 0.7;
      ctx.beginPath(); ctx.moveTo(x - 1.4, y - h * 0.8); ctx.lineTo(x + 2.6, y - h * 0.45); ctx.stroke();
    }
    if (ratio < 0.35) {
      ctx.strokeStyle = 'rgba(24,8,44,0.8)'; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(x + 4, y - h * 0.55); ctx.lineTo(x + 1, y - h * 0.2); ctx.stroke();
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
    const useSpr = hasSprite(T);
    const sz = Math.max(M.pw, M.ph) * PIX * (M.sc || 1);
    const w = useSpr ? sz : M.pw * PIX * (M.sc || 1), h = useSpr ? sz : M.ph * PIX * (M.sc || 1);
    const flip = useSpr ? flipFor(T, dirX >= 0) : (dirX < 0);
    ctx.save();
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    if (race === 'zerg') {
      const sc = 1 - k * 0.35;
      ctx.globalAlpha = Math.max(0, 1 - k * 1.15);
      const spr = unitSprite(ti, 1);
      blit(ctx, spr, x, y + k * 4, w * sc, h * sc, flip);
      ctx.globalAlpha = 1;
      for (let i = 0; i < 7; i++) {
        const a = i * 0.9 + k * 2, r = 4 + k * 16 + (i % 3) * 3;
        ctx.globalAlpha = (1 - k) * 0.8;
        ctx.fillStyle = i % 2 ? 'rgba(150,60,170,0.9)' : 'rgba(120,200,90,0.75)';
        ctx.beginPath();
        ctx.ellipse(x + Math.cos(a) * r, y - h * 0.35 + Math.sin(a) * r * 0.5, 2 + (1 - k) * 2.4, 1.6, a, 0, TAU);
        ctx.fill();
      }
    } else if (race === 'protoss') {
      ctx.globalAlpha = Math.max(0, 1 - k * 1.4);
      const spr = unitSprite(ti, 1);
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      blit(ctx, spr, x, y - k * 6, w * (1 - k * 0.2), h * (1 - k * 0.2), flip);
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
      const spr = unitSprite(ti, 0);
      ctx.globalAlpha = Math.max(0, 1 - k * 1.6);
      blit(ctx, spr, x, y, w * (1 - k * 0.15), h * (1 - k * 0.15), flip);
      ctx.globalAlpha = 1;
      if (k < 0.5) {
        const a = 1 - k / 0.5;
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        const r = 6 + k * 26;
        const g = rgrad(ctx, x, y - h * 0.4, 0, r,
          [[0, `rgba(255,250,220,${a})`], [0.35, `rgba(255,170,70,${a * 0.9})`], [0.7, `rgba(255,110,30,${a * 0.5})`], [1, 'rgba(180,50,10,0)']]);
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y - h * 0.4, r, 0, TAU); ctx.fill();
        ctx.restore();
      }
      for (let i = 0; i < 5; i++) {
        const a = i * 1.3;
        ctx.globalAlpha = Math.max(0, (1 - k) * 0.5);
        ctx.fillStyle = '#4a4a4a';
        ctx.beginPath();
        ctx.arc(x + Math.cos(a) * k * 10, y - h * 0.5 - k * 18 - (i % 2) * 4, 3 + k * 7, 0, TAU);
        ctx.fill();
      }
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
  const TOWER_NAMES = ['성큰 콜로니', '강화 성큰', '킹 성큰', '포토 캐논', '시즈 탱크', '러커', '탐지탑'];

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
      for (const s2 of [-1, 1]) {
        ctx.beginPath(); ctx.moveTo(s2 * 10, 10); ctx.lineTo(s2 * 18, 20); ctx.stroke();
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
      const pw = spr._pw || spr.width, ph = spr._ph || spr.height;
      const s = Math.min(w / pw, h / ph) * 0.96;
      g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
      g.drawImage(spr, w / 2 - pw * s / 2, h / 2 - ph * s / 2 + 3, pw * s, ph * s);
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
    } else if (kind === 11) {
      // 인구수 확장 — 육각형 보급 상자 + 플러스
      g.strokeStyle = '#8fe6c0'; g.fillStyle = 'rgba(90,220,180,0.22)';
      g.beginPath();
      for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; g.lineTo(Math.cos(a) * 11, Math.sin(a) * 11); }
      g.closePath(); g.fill(); g.stroke();
      g.strokeStyle = '#d8ffee'; g.lineWidth = 2.4;
      g.beginPath(); g.moveTo(-5, 0); g.lineTo(5, 0); g.moveTo(0, -5); g.lineTo(0, 5); g.stroke();
    }
    g.restore();
  }

  // =====================================================================
  // 5.0 3구역 오브젝트 — 파란 비콘(발판) · 업그레이드 건물 4동
  // =====================================================================
  /** 파란 테란/프로토스 비콘(발판) — 스크린샷 2·3 감성: 꽃잎 링 + 푸른 원판 + 수정 기둥 */
  function drawBeacon(ctx, x, y, t, mode, hover) {
    const pulse = 0.5 + 0.5 * Math.sin(t * 3.2);
    const picked = mode === 'picked', locked = mode === 'locked', next = mode === 'next';
    const base = picked ? '110,255,170' : locked ? '105,125,150' : '90,175,255';
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = rgrad(ctx, x, y, 2, next ? 58 : 44, [[0, `rgba(${base},${next ? 0.40 + pulse * 0.16 : 0.26})`], [1, 'rgba(0,0,0,0)']]);
    ctx.beginPath(); ctx.arc(x, y, next ? 58 : 44, 0, TAU); ctx.fill();
    ctx.globalCompositeOperation = 'source-over';
    ell(ctx, x, y + 10, 30, 14, 0, 'rgba(0,0,0,0.5)');
    for (let i = 0; i < 8; i++) {
      const a = i * Math.PI / 4 + (picked ? 0 : t * 0.22);
      const px = x + Math.cos(a) * 21, py = y + Math.sin(a) * 9 + 2;
      ell(ctx, px, py, 12, 7, a * 0.5, picked ? '#1d5a3c' : locked ? '#2a3440' : '#12406e', `rgba(${base},0.8)`, 1.4);
    }
    ell(ctx, x, y + 2, 24, 12, 0, picked ? '#1a4d35' : locked ? '#232b34' : '#0e3358', `rgba(${base},0.95)`, 2);
    ell(ctx, x, y, 18, 9, 0, picked ? '#2c8a5a' : locked ? '#39424d' : '#1b5fa8', null, 0);
    ctx.strokeStyle = `rgba(${base},${0.55 + pulse * 0.3})`; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.ellipse(x, y, 12, 6, 0, 0, TAU); ctx.stroke();
    poly(ctx, [[x, y - 20], [x + 6, y - 4], [x + 3, y + 3], [x - 3, y + 3], [x - 6, y - 4]],
         picked ? '#8cffc0' : locked ? '#7f8a96' : '#7fd0ff', `rgba(${base},0.95)`, 1.2);
    line(ctx, x, y - 18, x, y + 2, 'rgba(255,255,255,0.8)', 1.6);
    glow(ctx, x, y - 6, 16, `rgba(${base},0.5)`);
    if (hover) {
      ctx.strokeStyle = '#ffe9a3'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.ellipse(x, y + 2, 32, 17, 0, 0, TAU); ctx.stroke();
    }
    if (next && !picked && !locked) {
      ctx.strokeStyle = `rgba(255,233,163,${0.5 + pulse * 0.4})`; ctx.lineWidth = 2;
      ctx.setLineDash([6, 5]); ctx.lineDashOffset = -(t * 22) % 11;
      ctx.beginPath(); ctx.ellipse(x, y + 2, 36, 20, 0, 0, TAU); ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.restore();
  }

  // =====================================================================
  // 업그레이드 건물 4동 — 스타1 리마스터(SCR) 고화질 건물 스프라이트 (512×512 투명 PNG)
  //   0 테란 아머리         static/sprites/bld_armory.png   (금속 장갑 + 랜딩 기어 + 초록 발광부)
  //   1 에볼루션 챔버       static/sprites/bld_evo.png      (보라 크립 바닥 패치 + 붉은 갑각·생체 조직)
  //   2 사이언스 퍼실리티   static/sprites/bld_science.png  (어두운 강철 구조물 + 중앙 코어/초록 창)
  //   3 프로토스 코어·파일런 static/sprites/bld_pylon.png  (골드 포지 구조 + 시안 크리스탈 파일런)
  // 로딩 완료된 스프라이트를 우선 사용하고, 로딩 중/누락 시에만 기존 벡터 폴백
  // =====================================================================
  const BLD_SPR_KEYS = ['bld_armory', 'bld_evo', 'bld_science', 'bld_pylon'];
  const BLD_SPR = {};
  function preloadBuildingSprites() {
    BLD_SPR_KEYS.forEach((k) => {
      if (BLD_SPR[k]) return;
      const im = new Image();
      im.decoding = 'async';
      im.onload = () => { BLD_SPR[k] = im; };
      im.onerror = () => { BLD_SPR[k] = null; };
      im.src = '/static/sprites/' + k + '.png';
      BLD_SPR[k] = im;
    });
  }
  function hasBuildingSprite(idx) {
    const im = BLD_SPR[BLD_SPR_KEYS[idx]];
    return !!(im && im.complete && im.naturalWidth > 0);
  }
  function bldSpritesReady() { return BLD_SPR_KEYS.every((k, i) => hasBuildingSprite(i)); }

  // 종족별 바닥 발광 색(항상 은은한 링) — 0 아머리(푸른 냉광) · 1 에볼루션(주황 생체광) · 2 사이언스(푸른 냉광) · 3 코어·파일런(금빛+시안)
  const BLD_GLOW = [
    { rgb: '110,190,255', ring: '120,205,255' },
    { rgb: '255,140,60',  ring: '255,170,90' },
    { rgb: '110,190,255', ring: '120,205,255' },
    { rgb: '255,214,120', ring: '150,225,255' },
  ];
  const BLD_DRAW_S = 134;       // 스프라이트 한 변(월드 px) — 512 캔버스를 134px 로 고화질 축소
  const BLD_BASE_Y = 36;        // 건물 접지선(아래 끝) y 오프셋
  const BLD_BOTTOM_F = 0.955;   // 512 캔버스에서 건물 아래 끝의 비율

  /** 업그레이드 건물 4동 — 0 테란 아머리 / 1 에볼루션 챔버 / 2 사이언스 퍼실리티 / 3 프로토스 코어·파일런 */
  function drawBuildingArt(ctx, idx, x, y, t, active, sc) {
    const k = sc || 1;
    const pulse = 0.5 + 0.5 * Math.sin(t * 2.4 + idx);
    const G = BLD_GLOW[idx] || BLD_GLOW[0];
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(k, k);
    // 바닥 그림자
    ell(ctx, 0, 30, 58, 20, 0, 'rgba(0,0,0,0.56)');
    // 종족 색 바닥 발광 + 얇은 링 (예시 사진처럼 항상 은은하게)
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.fillStyle = rgrad(ctx, 0, 22, 6, 88, [[0, `rgba(${G.rgb},${0.26 + pulse * 0.06})`], [0.55, `rgba(${G.rgb},0.10)`], [1, 'rgba(0,0,0,0)']]);
    ctx.beginPath(); ctx.ellipse(0, 22, 88, 36, 0, 0, TAU); ctx.fill();
    ctx.restore();
    ctx.strokeStyle = `rgba(${G.ring},${0.36 + pulse * 0.10})`; ctx.lineWidth = 1.8;
    ctx.beginPath(); ctx.ellipse(0, 30, 66, 25, 0, 0, TAU); ctx.stroke();
    // 선택(active) — 금빛 글로우 + 맥동하는 선택 링
    if (active) {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = rgrad(ctx, 0, 10, 4, 94, [[0, 'rgba(255,225,140,0.32)'], [1, 'rgba(0,0,0,0)']]);
      ctx.beginPath(); ctx.arc(0, 10, 94, 0, TAU); ctx.fill();
      ctx.restore();
      ctx.strokeStyle = `rgba(255,233,163,${0.62 + pulse * 0.33})`; ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.ellipse(0, 30, 71, 27, 0, 0, TAU); ctx.stroke();
      ctx.strokeStyle = `rgba(255,240,190,${0.20 + pulse * 0.16})`; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.ellipse(0, 30, 77, 31, 0, 0, TAU); ctx.stroke();
    }
    if (hasBuildingSprite(idx)) {
      // 고화질 리마스터 건물 스프라이트
      const S = BLD_DRAW_S;
      const y0 = BLD_BASE_Y - S * BLD_BOTTOM_F;
      ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
      if (active) { ctx.save(); ctx.shadowColor = 'rgba(255,224,150,0.5)'; ctx.shadowBlur = 14; }
      ctx.drawImage(BLD_SPR[BLD_SPR_KEYS[idx]], -S / 2, y0, S, S);
      if (active) ctx.restore();
    } else {
      drawBuildingVector(ctx, idx, pulse);
    }
    ctx.restore();
  }

  /** 기존 단순 벡터 도형 — 스프라이트 로딩 전/누락 시에만 쓰는 폴백 */
  function drawBuildingVector(ctx, idx, pulse) {
    if (idx === 0) {
      // 테란 아머리 — 강철 격납고 + 주황 용광로
      poly(ctx, [[-44, 26], [-36, -12], [-8, -28], [24, -18], [44, 22]], '#46525f', '#151b22', 2.2);
      poly(ctx, [[-34, 14], [-24, -14], [10, -20], [32, 8]], '#6d7c8c', '#232b33', 1.4);
      poly(ctx, [[-44, 26], [44, 22], [36, 34], [-38, 36]], '#2a323b', '#10151a', 1.6);
      // 용광로 입구
      ell(ctx, 2, 14, 16, 10, 0, '#1a0d06', '#0c0704', 1.4);
      ell(ctx, 2, 14, 12, 7, 0, `rgba(255,140,50,${0.7 + pulse * 0.25})`);
      glow(ctx, 2, 14, 22, 'rgba(255,120,40,0.55)');
      // 파이프·안테나
      line(ctx, -30, -20, -34, -46, '#8a97a5', 3.4);
      line(ctx, -23, -24, -26, -40, '#6f7c89', 2.4);
      ell(ctx, -34, -48, 7, 4, -0.4, '#9fb0bf', '#232c36', 1.2);
      line(ctx, 28, -16, 36, -44, '#8a97a5', 2.6);
      ell(ctx, 36, -46, 5, 3, 0, '#ffd27a', '#3a2c14', 1);
      // 경고 스트라이프
      ctx.save(); ctx.strokeStyle = 'rgba(255,190,70,0.75)'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.moveTo(-36, 30); ctx.lineTo(32, 27); ctx.stroke(); ctx.restore();
    } else if (idx === 1) {
      // 에볼루션 챔버 — 유기체 둥지 + 초록 포자 빛
      ell(ctx, 0, 16, 42, 20, 0, '#5a3a2a', '#1c0f0a', 2.2);
      ell(ctx, -18, 4, 20, 16, -0.3, '#6d4632', '#1c0f0a', 1.8);
      ell(ctx, 16, 2, 22, 18, 0.3, '#7a4d36', '#1c0f0a', 1.8);
      ell(ctx, 0, -10, 18, 15, 0, '#8a583c', '#1c0f0a', 1.8);
      glow(ctx, 0, -10, 26, `rgba(120,230,110,${0.35 + pulse * 0.2})`);
      ell(ctx, -16, 5, 6, 4, 0, '#b6ff8a'); ell(ctx, 17, 2, 7, 4, 0, '#9af07a'); ell(ctx, 0, -12, 6, 4, 0, '#c8ff9a');
      // 가시 촉수
      spike(ctx, -34, 14, -52, -6, 6, '#6d4632');
      spike(ctx, 34, 12, 52, -10, 6, '#6d4632');
      spike(ctx, 8, -22, 14, -44, 5, '#7a4d36');
      ell(ctx, 0, 24, 34, 10, 0, 'rgba(40,20,12,0.65)');
    } else if (idx === 2) {
      // 사이언스 퍼실리티 — 황금 피라미드 + 푸른 수정
      poly(ctx, [[-42, 24], [0, -18], [0, 28]], '#a8873a', '#2a2008', 2);
      poly(ctx, [[42, 24], [0, -18], [0, 28]], '#d6b355', '#2a2008', 2);
      poly(ctx, [[-42, 24], [42, 24], [0, 28], [0, 28]], '#6f5a26', '#2a2008', 1.4);
      poly(ctx, [[-16, 24], [0, -8], [16, 24]], '#1a1408', null, 0);
      // 푸른 수정 + 회전 링
      poly(ctx, [[0, -52], [9, -24], [0, -8], [-9, -24]], '#7fd6ff', '#1c4a6e', 1.6);
      line(ctx, 0, -50, 0, -10, 'rgba(240,252,255,0.85)', 1.8);
      glow(ctx, 0, -28, 28, `rgba(90,190,255,${0.45 + pulse * 0.2})`);
      ctx.save();
      ctx.strokeStyle = 'rgba(140,220,255,0.8)'; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.ellipse(0, -22, 26 + pulse * 4, 8, 0, 0, TAU); ctx.stroke();
      ctx.restore();
      ell(ctx, 0, 26, 40, 11, 0, 'rgba(20,14,4,0.55)');
    } else {
      // 프로토스 코어·파일런 — 푸른 수정 수정탑 + 보급 상자
      poly(ctx, [[-10, 26], [-4, -44], [4, -44], [10, 26]], '#3d6fa8', '#10243a', 1.8);
      poly(ctx, [[0, -62], [12, -34], [0, -8], [-12, -34]], '#8fe4ff', '#1c4a6e', 1.6);
      glow(ctx, 0, -34, 30, `rgba(90,190,255,${0.4 + pulse * 0.2})`);
      // 보급 상자 2개
      poly(ctx, [[-42, 24], [-42, 6], [-22, 2], [-22, 22]], '#6b7280', '#1d2229', 1.6);
      poly(ctx, [[-42, 6], [-22, 2], [-24, -4], [-42, 0]], '#8b93a1', '#1d2229', 1.2);
      poly(ctx, [[24, 24], [24, 8], [42, 4], [42, 22]], '#6b7280', '#1d2229', 1.6);
      poly(ctx, [[24, 8], [42, 4], [40, -2], [24, 2]], '#8b93a1', '#1d2229', 1.2);
      ell(ctx, 0, 28, 44, 12, 0, 'rgba(0,0,0,0.45)');
    }
  }

  /** 커맨드 카드용 건물 아이콘 (96×72 캔버스) — 리마스터 건물 스프라이트를 꽉 차게 */
  function drawBuildingIcon(canvas, idx, time) {
    const g = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, w, h);
    const grd = rgrad(g, w / 2, h * 0.4, 2, w * 0.7, [[0, 'rgba(60,90,120,0.35)'], [1, 'rgba(8,12,18,0.05)']]);
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
    const sc = 0.54;
    drawBuildingArt(g, idx, w / 2, h - 3 - BLD_BASE_Y * sc, time || 0, false, sc);
  }

  function setLayout(rows) {
    if (!rows || !rows.length) return;
    const key = rows.join('|');
    if (key === layoutKey) return;
    layoutKey = key;
    buildTerrain(buildWorldLayout(rows));
  }

  function init() { preloadSprites(); preloadBuildingSprites(); layoutKey = MAP.LAYOUT.join('|'); buildTerrain(WORLD_LAYOUT); }

  return {
    init, setLayout, drawUnit: drawUnitBody, drawMonster, drawTower, drawBase, drawSpawnPortal: drawEntrance,
    drawEntrance, drawPath, drawAlly, drawCreepPulse, drawBeacon, drawBuildingArt, drawBuildingIcon,
    BLD_SPR_KEYS, bldSpritesReady, hasBuildingSprite,
    drawWire, drawCmdIcon, towerSprite, deathDraw, MSPR, MTYPES, TOWER_NAMES, MCOLOR,
    SPR_KEYS, hasSprite, spritesReady, allySize, monsterBox,
    sprBaseFace, faceOf, flipFor, animFrames, animIdx, animsReady, ANIM_CFG, mtypeIndex,
    ANIM_SHEET, sheetKeys, sheetReady, usesSheet,
    terrain: () => terrain, terrainMini: () => terrainMini,
    raceOf: (ti) => (MSPR[MTYPES[ti]] ? MSPR[MTYPES[ti]].race : 'zerg'),
  };
})();
