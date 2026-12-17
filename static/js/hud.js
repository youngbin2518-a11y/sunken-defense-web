/* =========================================================================
   hud.js — XY 성큰디펜스 콘솔 UI
   자원/시민 · 커맨드 카드(건설/상점/업글) · 선택정보 · TOP10 · 로비 · 결과
   ========================================================================= */
'use strict';

const HUD = (() => {
  const $ = (id) => document.getElementById(id);
  const el = {};
  const RACES = [
    { k: 'zerg', n: '저그', em: '🜲', ds: '성큰 -10%' },
    { k: 'terran', n: '테란', em: '✦', ds: '탱크 -10%' },
    { k: 'protoss', n: '프로토스', em: '◈', ds: '캐논 -10%' },
  ];
  const COLORS = ['#ff5b52', '#4f9dff', '#57e08a', '#e8c877', '#b06aff', '#4fe0d0', '#ff9a4d', '#e8e8e8'];
  const TOWER_INFO = [
    { name: '성큰 콜로니', dmg: 16, range: 3.4, cost: [75, 0], desc: '지상 공격 주력. 길을 막아 미로를 만듭니다.' },
    { name: '강화 성큰', dmg: 34, range: 3.9, cost: [110, 20], desc: '성큰 진화 1단계.' },
    { name: '킹 성큰', dmg: 74, range: 4.4, cost: [190, 60], desc: '성큰 최종 진화. 광역 촉수.' },
    { name: '포토 캐논', dmg: 14, range: 3.6, cost: [130, 0], desc: '공중/지상 모두 공격. 은신 탐지 반경 6.0.' },
    { name: '시즈 탱크', dmg: 62, range: 6.5, cost: [180, 40], desc: '초장거리 광역 포격. 지상만.' },
    { name: '러커', dmg: 30, range: 4.2, cost: [150, 40], desc: '직선 관통 가시.' },
    { name: '탐지탑', dmg: 0, range: 0, detect: 8.5, cost: [90, 0], desc: '은신 유닛 탐지 반경 8.5 — 주변 포탑·유닛이 은신 유닛을 공격합니다.' },
  ];
  const STYLE_NAME = { single: '단일', splash: '광역', line: '직선 관통', storm: '사이오닉 스톰', scarab: '스캐럽 폭발' };
  // 서버 sim.SHOP 과 같은 순서 · 같은 비용
  const SHOP_INFO = [
    { key: 'zergling', name: '저글링', cost: [35, 0], dmg: 9, cd: 0.65, range: 2.0, air: false, style: 'single', tier: 1, desc: '값싼 근접 요원 · 빠른 연타' },
    { key: 'marine', name: '마린', cost: [45, 0], dmg: 11, cd: 0.55, range: 4.4, air: true, style: 'single', tier: 1, desc: '지상/공중 사격 · 가성비 기본병' },
    { key: 'zealot', name: '질럿', cost: [70, 0], dmg: 22, cd: 0.85, range: 2.2, air: false, style: 'single', tier: 1, desc: '근접 쌍수 사이오닉 블레이드' },
    { key: 'firebat', name: '파이어뱃', cost: [75, 10], dmg: 20, cd: 0.85, range: 2.4, air: false, style: 'splash', tier: 1, desc: '근접 화염 스플래시' },
    { key: 'vulture', name: '벌쳐', cost: [80, 10], dmg: 18, cd: 0.50, range: 4.0, air: false, style: 'single', tier: 2, desc: '초고속 연사 레이서' },
    { key: 'hydralisk', name: '히드라리스크', cost: [95, 15], dmg: 20, cd: 0.90, range: 4.6, air: true, style: 'single', tier: 2, desc: '지상/공중 모두 사격' },
    { key: 'dragoon', name: '드라군', cost: [110, 20], dmg: 34, cd: 1.10, range: 5.0, air: true, style: 'single', tier: 2, desc: '사거리 긴 플라즈마 포' },
    { key: 'goliath', name: '골리앗', cost: [120, 20], dmg: 24, cd: 0.60, range: 4.6, air: true, style: 'single', tier: 2, desc: '공중 대응 기계 병기' },
    { key: 'ghost', name: '고스트', cost: [130, 25], dmg: 48, cd: 1.25, range: 6.2, air: true, style: 'single', tier: 2, desc: '초장거리 저격' },
    { key: 'mutalisk', name: '뮤탈리스크', cost: [130, 30], dmg: 18, cd: 0.70, range: 4.0, air: true, style: 'splash', tier: 2, desc: '공중 연쇄 스플래시' },
    { key: 'darktemplar', name: '다크 템플러', cost: [140, 30], dmg: 60, cd: 0.80, range: 2.4, air: false, style: 'splash', tier: 2, desc: '근접 베기 · 소형 스플래시' },
    { key: 'hightemplar', name: '하이 템플러', cost: [150, 40], dmg: 42, cd: 1.80, range: 6.0, air: true, style: 'storm', tier: 2, desc: '사이오닉 스톰 — 넓은 범위 마법' },
    { key: 'tank', name: '시즈 탱크', cost: [170, 40], dmg: 68, cd: 2.00, range: 7.0, air: false, style: 'splash', tier: 3, desc: '초장거리 광역 포격' },
    { key: 'lurker', name: '러커', cost: [150, 35], dmg: 40, cd: 1.30, range: 4.6, air: false, style: 'line', tier: 3, desc: '직선 관통 가시' },
    { key: 'reaver', name: '리버', cost: [190, 50], dmg: 90, cd: 2.10, range: 6.5, air: false, style: 'scarab', tier: 3, desc: '스캐럽 강력 스플래시' },
    { key: 'archon', name: '아콘', cost: [200, 50], dmg: 52, cd: 0.90, range: 3.6, air: true, style: 'splash', tier: 3, desc: '플라즈마 광역' },
    { key: 'guardian', name: '가디언', cost: [220, 60], dmg: 75, cd: 2.00, range: 8.0, air: true, style: 'splash', tier: 3, desc: '초장거리 폭격' },
    { key: 'torrasque', name: '토라스크', cost: [240, 60], dmg: 85, cd: 1.20, range: 3.2, air: false, style: 'splash', tier: 3, desc: '거대 울트라 — 근접 학살' },
    { key: 'rayner', name: '짐 레이너', cost: [320, 80], dmg: 70, cd: 0.45, range: 6.0, air: true, style: 'single', tier: 4, desc: '테란 영웅 — 초고속 저격' },
    { key: 'kerrigan', name: '케리건', cost: [360, 100], dmg: 110, cd: 0.70, range: 5.0, air: true, style: 'splash', tier: 4, desc: '저그 여왕 — 광역 사이오닉' },
    { key: 'battlecruiser', name: '배틀크루저', cost: [400, 130], dmg: 120, cd: 1.40, range: 8.0, air: true, style: 'splash', tier: 4, desc: '테란 제독함 — 대함 폭격' },
  ];
  const BUILD_TAB = [
    { k: 'build', key: 'sunken', label: '성큰', hot: 'Q', type: 0 },
    { k: 'build', key: 'cannon', label: '캐논', hot: 'W', type: 3 },
    { k: 'build', key: 'tank', label: '탱크', hot: 'E', type: 4 },
    { k: 'build', key: 'lurker', label: '러커', hot: 'R', type: 5 },
    { k: 'build', key: 'detector', label: '탐지탑', hot: 'D', type: 6 },
    { k: 'upgrade', label: '진화', hot: 'A', type: -1, icon: 9 },
    { k: 'sell', label: '판매', hot: 'S', type: -2, icon: 10 },
    { k: 'scan', label: '스캔', hot: 'F', type: -8, icon: 7 },
    { k: 'gacha', kind: 'unit', label: '유닛뽑기', hot: 'C', type: -9, icon: 8 },
  ];
  const SHOP_TAB = SHOP_INFO.map((s, i) => ({ k: 'summon', key: s.key, label: s.name, type: 100 + i, shop: i }));
  const GACHA_TAB = [
    { k: 'gacha', kind: 'unit', label: '유닛 뽑기', hot: 'C', type: -9, icon: 8 },
    { k: 'gacha', kind: 'hero', label: '영웅 뽑기', hot: 'V', type: -10, icon: 10 },
    { k: 'gacha', kind: 'civ', label: '시민 뽑기', hot: 'G', type: -11, icon: 9 },
    { k: 'gamble', label: '자원 뽑기', hot: 'H', type: -12, icon: 8 },
    { k: 'lotto', kind: 'civ', label: '시민 복권', hot: 'J', type: -7, icon: 8 },
    { k: 'lotto', kind: 'min', label: '미네랄 복권', hot: 'K', type: -13, icon: 8 },
  ];
  const UPG_TAB = [
    { k: 'up', kind: 'weapon', label: '공격력', hot: 'Z', type: -3, icon: 6 },
    { k: 'up', kind: 'adrenal', label: '공속', hot: 'X', type: -4, icon: 7 },
    { k: 'upgrade', label: '진화', hot: 'A', type: -1, icon: 9 },
    { k: 'sell', label: '판매', hot: 'S', type: -2, icon: 10 },
    { k: 'scan', label: '스캔', hot: 'F', type: -8, icon: 7 },
    { k: 'auto', label: '자동진행', hot: '', type: -14, icon: null },
  ];
  const TABS = { build: BUILD_TAB, shop: SHOP_TAB, gacha: GACHA_TAB, upg: UPG_TAB };
  let tab = 'build';
  let profile = { nick: '', race: 'zerg', color: 1 };
  let cb = {};
  let btnEls = [];
  let wireCanvas = null, wireCtx = null, iconTime = 0;
  let rankSig = '', annSig = '', lastAnnId = 0;

  function init(callbacks) {
    cb = callbacks || {};
    [
      'hudMin', 'hudGas', 'hudLife', 'hudKills', 'hudCiv', 'hudTimer', 'hudWp', 'hudAd',
      'stageNum', 'stageName', 'banner', 'toasts', 'buildHint',
      'cmdCard', 'cmdTabs', 'minimap', 'wire',
      'selName', 'selDmg', 'selRng', 'selKills', 'selUp', 'selHint', 'selHp', 'lbl1', 'lbl2', 'lbl3', 'lbl4',
      'lobbyOverlay', 'nickInput', 'raceRow', 'colorRow', 'lobbyInfo', 'joinBtn', 'lobbyRankBtn',
      'continueBox', 'continueBtn', 'newRunBtn',
      'resultOverlay', 'resultTitle', 'resultSub', 'resultStats', 'resultRank',
      'retryBtn', 'restartBtn', 'lobbyBtn',
      'helpOverlay', 'helpClose', 'btnHelp', 'btnRank', 'btnSound',
      'rankPanel', 'rankList', 'rankMe', 'rankClose', 'annList', 'annTicker', 'annBanner',
      'onlineCount', 'onlineList', 'btnStart', 'startNum', 'btnAuto',
    ].forEach(id => el[id] = $(id));

    const saved = JSON.parse(localStorage.getItem('sd_profile') || 'null');
    if (saved) profile = Object.assign(profile, saved);
    el.nickInput.value = profile.nick || '';
    renderRaces(); renderColors();

    el.joinBtn.onclick = () => doJoin(false);
    el.continueBtn.onclick = () => doJoin(true);
    el.newRunBtn.onclick = () => { Save.clear(); doJoin(false); };
    el.lobbyRankBtn.onclick = () => toggleRank(true);
    el.rankClose.onclick = () => toggleRank(false);
    el.btnRank.onclick = () => toggleRank();
    el.retryBtn.onclick = () => { if (cb.onRetry) cb.onRetry(); };
    el.restartBtn.onclick = () => { Save.clear(); if (cb.onRestart) cb.onRestart(); };
    el.lobbyBtn.onclick = () => { if (cb.onLobby) cb.onLobby(); };
    if (el.btnStart) el.btnStart.onclick = () => { if (cb.onCmd) cb.onCmd({ k: 'start' }); };
    if (el.btnAuto) el.btnAuto.onclick = () => { if (cb.onCmd) cb.onCmd({ k: 'auto' }); };
    el.btnHelp.onclick = () => el.helpOverlay.classList.toggle('hidden');
    el.helpClose.onclick = () => el.helpOverlay.classList.add('hidden');
    el.btnSound.onclick = () => {
      const m = SFX.toggle();
      el.btnSound.textContent = m ? '🔇' : '🔊';
    };
    el.btnSound.textContent = SFX.muted() ? '🔇' : '🔊';

    el.cmdTabs.querySelectorAll('.ctab').forEach(b => {
      b.onclick = () => setTab(b.dataset.tab);
    });
    buildCommandCard();
    wireCanvas = el.wire; wireCtx = wireCanvas.getContext('2d');
    window.addEventListener('resize', () => { iconTime = 0; });
    renderContinue();
  }

  function setTab(t) {
    tab = t;
    el.cmdTabs.querySelectorAll('.ctab').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
    buildCommandCard();
    iconTime = 0;
  }

  function cmdsForTab() { return TABS[tab] || BUILD_TAB; }

  function renderContinue() {
    const s = Save.read();
    const st = s ? Math.max(1, Math.min(30, s.stage)) : 0;
    if (!s || st < 2) {
      el.continueBox.classList.add('hidden');
      el.joinBtn.classList.remove('hidden');
      return;
    }
    el.continueBox.classList.remove('hidden');
    el.joinBtn.classList.add('hidden');
    el.continueBtn.textContent = `이어하기 (STAGE ${st})`;
    el.newRunBtn.textContent = '처음부터 새로 시작';
    if (s.nick) { profile.nick = s.nick; el.nickInput.value = s.nick; }
    if (s.race) { profile.race = s.race; renderRaces(); }
    if (typeof s.color === 'number') { profile.color = s.color; renderColors(); }
  }

  function doJoin(useSave) {
    const nick = (el.nickInput.value || '').trim().slice(0, 12);
    if (!nick) { toast('닉네임을 입력해주세요', 'warn'); el.nickInput.focus(); return; }
    profile.nick = nick;
    localStorage.setItem('sd_profile', JSON.stringify(profile));
    SFX.ensure();
    el.joinBtn.disabled = true;
    el.continueBtn.disabled = true;
    el.joinBtn.textContent = '접속 중…';
    if (cb.onJoin) cb.onJoin(profile, useSave ? Save.read() : null);
  }

  function renderRaces() {
    el.raceRow.innerHTML = '';
    RACES.forEach(r => {
      const b = document.createElement('button');
      b.className = 'raceBtn' + (profile.race === r.k ? ' on' : '');
      b.innerHTML = `<span class="em">${r.em}</span><span>${r.n}</span><span class="ds">${r.ds}</span>`;
      b.onclick = () => { profile.race = r.k; renderRaces(); };
      el.raceRow.appendChild(b);
    });
  }

  function renderColors() {
    el.colorRow.innerHTML = '';
    COLORS.forEach((c, i) => {
      const b = document.createElement('button');
      b.className = 'sw' + (profile.color === i ? ' on' : '');
      b.style.background = c; b.style.color = c;
      b.onclick = () => { profile.color = i; renderColors(); };
      el.colorRow.appendChild(b);
    });
  }

  function buildCommandCard() {
    el.cmdCard.innerHTML = '';
    el.cmdCard.classList.toggle('scroll', tab === 'shop');
    btnEls = [];
    cmdsForTab().forEach((c) => {
      const b = document.createElement('button');
      b.className = 'cmdBtn';
      const cv = document.createElement('canvas');
      cv.width = 96; cv.height = 72;
      b.appendChild(cv);
      const lb = document.createElement('span'); lb.className = 'lb'; lb.textContent = c.label; b.appendChild(lb);
      const key = document.createElement('span'); key.className = 'key'; key.textContent = c.hot || ''; b.appendChild(key);
      const cost = document.createElement('span'); cost.className = 'cost'; b.appendChild(cost);
      b.onclick = (e) => { e.preventDefault(); if (cb.onCmd) cb.onCmd(c); };
      b.title = c.label;
      el.cmdCard.appendChild(b);
      btnEls.push({ b, c, cv, cost });
    });
  }

  // ------------------------------------------------------------------
  function toast(text, cls = '') {
    const d = document.createElement('div');
    d.className = 'toast ' + cls;
    d.textContent = text;
    el.toasts.appendChild(d);
    while (el.toasts.children.length > 4) el.toasts.removeChild(el.toasts.firstChild);
    setTimeout(() => { d.style.transition = 'opacity .3s'; d.style.opacity = '0'; setTimeout(() => d.remove(), 320); }, 1900);
  }

  let bannerTimer = null;
  function banner(main, sub, danger, dur = 2200) {
    el.banner.innerHTML = main + (sub ? `<span class="sub">${sub}</span>` : '');
    el.banner.classList.toggle('danger', !!danger);
    el.banner.classList.add('show');
    clearTimeout(bannerTimer);
    bannerTimer = setTimeout(() => el.banner.classList.remove('show'), dur);
  }

  let annTimer = null;
  function announce(text, kind) {
    el.annBanner.textContent = text;
    el.annBanner.classList.remove('show');
    void el.annBanner.offsetWidth;
    el.annBanner.classList.add('show');
    el.annBanner.classList.toggle('final', kind === 'final');
    clearTimeout(annTimer);
    annTimer = setTimeout(() => el.annBanner.classList.remove('show'), 3200);
  }

  function hint(text, bad) {
    if (!text) { el.buildHint.classList.remove('on'); return; }
    el.buildHint.textContent = text;
    el.buildHint.classList.add('on');
    el.buildHint.classList.toggle('bad', !!bad);
  }

  function toggleRank(force) {
    const show = force != null ? force : !el.rankPanel.classList.contains('open');
    el.rankPanel.classList.toggle('open', show);
    el.btnRank.classList.toggle('on', show);
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }

  // ------------------------------------------------------------------
  function update(G) {
    const me = G.me;
    const t = performance.now() / 1000;
    el.hudMin.textContent = me ? me.m : 0;
    el.hudGas.textContent = me ? me.g : 0;
    el.hudLife.textContent = me ? me.l : 0;
    el.hudKills.textContent = me ? me.k : 0;
    el.hudCiv.textContent = me ? (me.civ || 0) : 0;
    el.hudWp.textContent = me ? me.wp : 0;
    el.hudAd.textContent = me ? me.ad : 0;
    el.stageNum.textContent = Math.max(1, G.stage || 1);
    el.stageName.textContent = G.stageName || '';
    if (G.phase === 'play') {
      const rem = me ? (me.rem || 0) : 0;
      if (G.waveActive) el.hudTimer.textContent = `STAGE ${G.stage} 진행 · 남은 적 ${rem}`;
      else if (G.auto) el.hudTimer.textContent = `다음 스테이지까지 ${(G.prep || 0).toFixed(1)}s · 자동진행`;
      else el.hudTimer.textContent = '정비 시간 — 준비되면 [▶ 스테이지 시작]';
    } else if (G.phase === 'over') el.hudTimer.textContent = '게임 종료';
    else el.hudTimer.textContent = '대기 중';
    const canStart = G.phase === 'play' && !!(me && me.al) && !G.waveActive;
    if (el.btnStart) {
      el.btnStart.classList.toggle('hidden', !canStart);
      if (canStart && el.startNum) el.startNum.textContent = `STAGE ${Math.max(1, G.stage)}`;
    }
    if (el.btnAuto) {
      el.btnAuto.classList.toggle('hidden', G.phase !== 'play');
      const atxt = `자동진행 ${G.auto ? 'ON' : 'OFF'}`;
      if (el.btnAuto.textContent !== atxt) el.btnAuto.textContent = atxt;
      el.btnAuto.classList.toggle('on', !!G.auto);
    }
    updateSelection(G, t);
    updateCmds(G);
    renderOnline(G);
    renderRank(G);
    renderAnn(G);
    if (t - iconTime > 0.22) { iconTime = t; drawIcons(t); }
    if (G.phase === 'over') renderResult(G);
  }

  function drawIcons(t) {
    btnEls.forEach(({ cv, c }) => {
      if (c.k === 'summon') {
        // 상점 유닛 아이콘
        const g = cv.getContext('2d');
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.clearRect(0, 0, cv.width, cv.height);
        g.fillStyle = 'rgba(30,50,70,0.35)';
        g.fillRect(0, 0, cv.width, cv.height);
        if (c.key) ART.drawAlly(g, c.key, cv.width / 2, cv.height * 0.82, t, -1.2);
      } else if (c.type >= 0) ART.drawCmdIcon(cv, c.type, t);
      else if (c.icon != null) ART.drawCmdIcon(cv, c.icon, t);
      else {
        const g = cv.getContext('2d');
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.clearRect(0, 0, cv.width, cv.height);
      }
    });
  }

  function selectedTower(G) {
    if (!G.sel || !G.me || G.sel.kind !== 'tower') return null;
    return G.me.towers[G.sel.id] || null;
  }
  function selectedUnit(G) {
    if (!G.sel || !G.me || G.sel.kind !== 'unit') return null;
    return (G.me.units || []).find(u => u.id === G.sel.id) || null;
  }

  function updateCmds(G) {
    const me = G.me;
    const alive = me && me.al && G.phase === 'play';
    btnEls.forEach(({ b, c, cost }) => {
      let enabled = false, costTxt = '';
      if (c.k === 'build') {
        const ti = TOWER_INFO[c.type];
        const disc = me && ((me.r === 'zerg' && c.key === 'sunken') || (me.r === 'terran' && c.key === 'tank') || (me.r === 'protoss' && c.key === 'cannon'));
        const m = Math.round(ti.cost[0] * (disc ? 0.9 : 1)), g = ti.cost[1];
        costTxt = g ? `${m}/${g}` : `${m}`;
        enabled = alive && me.m >= m && me.g >= g;
        b.title = `${ti.name} — ${ti.desc}`;
      } else if (c.k === 'summon') {
        const s = SHOP_INFO[c.shop];
        costTxt = s ? (s.cost[1] ? `${s.cost[0]}/${s.cost[1]}` : `${s.cost[0]}`) : '';
        enabled = alive && me.m >= s.cost[0] && me.g >= s.cost[1] && ((G.me.units || []).length < 80);
        b.title = `${s.name} — 미네랄 ${s.cost[0]}${s.cost[1] ? ', 가스 ' + s.cost[1] : ''} · 공격력 ${s.dmg} · 사거리 ${s.range} · ${STYLE_NAME[s.style] || ''} · ${s.desc}`;
      } else if (c.k === 'upgrade') {
        const st = selectedTower(G);
        const upKey = st && st.type === 0 ? 'greater' : st && st.type === 1 ? 'king' : null;
        if (upKey) {
          const ti = TOWER_INFO[upKey === 'greater' ? 1 : 2];
          const disc = me && me.r === 'zerg' && st.type === 0;
          const m = Math.round(ti.cost[0] * (disc ? 0.9 : 1)), g = ti.cost[1];
          costTxt = `${m}/${g}`;
          enabled = alive && me.m >= m && me.g >= g;
          b.title = `${ti.name} 으로 진화 (미네랄 ${m}, 가스 ${g})`;
        } else { enabled = false; b.title = '성큰을 선택하면 진화할 수 있습니다'; }
      } else if (c.k === 'sell') {
        enabled = alive && !!(selectedTower(G) || selectedUnit(G));
        b.title = '선택한 타워/유닛 판매 (타워 70% · 유닛 60% 환불)';
      } else if (c.k === 'up') {
        if (c.kind === 'weapon') {
          const lv = me ? me.wp : 0, m = 100 + 65 * lv;
          costTxt = lv >= 10 ? 'MAX' : `${m}`;
          enabled = alive && lv < 10 && me.m >= m;
          b.title = `공격력 업그레이드 Lv.${lv} (모든 타워/유닛 +12%)`;
        } else {
          const lv = me ? me.ad : 0, m = 120 + 80 * lv;
          costTxt = lv >= 8 ? 'MAX' : `${m}`;
          enabled = alive && lv < 8 && me.m >= m;
          b.title = `공격 속도 업그레이드 Lv.${lv}`;
        }
      } else if (c.k === 'scan') {
        const act = me && me.sc > 0;
        costTxt = act ? `${Math.ceil(me.sc)}s` : '50';
        enabled = alive && !act && me.m >= 50;
        b.title = '전술 스캔 — 50 미네랄로 10초간 모든 은신 유닛 탐지 (F)';
      } else if (c.k === 'gacha') {
        if (c.kind === 'hero') {
          costTxt = '250'; enabled = alive && me.m >= 250;
          b.title = '영웅 뽑기 — 250 미네랄로 희귀/영웅 유닛 대박 (V)';
        } else if (c.kind === 'civ') {
          costTxt = '2CIV'; enabled = alive && me.civ >= 2;
          b.title = '시민 뽑기 — 시민 2로 랜덤 유닛 뽑기 (G)';
        } else {
          costTxt = '90'; enabled = alive && me.m >= 90;
          b.title = '유닛 뽑기 — 90 미네랄로 랜덤 유닛 1~3기 / 영웅 대박 (C)';
        }
      } else if (c.k === 'auto') {
        costTxt = G.auto ? 'ON' : 'OFF';
        enabled = true;
        b.title = '자동 진행 토글 — 켜면 정비 시간 후 자동으로 다음 웨이브 시작';
      } else if (c.k === 'gamble') {
        costTxt = '100';
        enabled = alive && me.m >= 100;
        b.title = '자원 뽑기 — 100 미네랄';
      } else if (c.k === 'lotto') {
        if (c.kind === 'civ') { costTxt = '1CIV'; enabled = alive && me.civ >= 1; b.title = '시민 복권 — 1시민으로 대박(시민 +4) 노리기'; }
        else { costTxt = '150'; enabled = alive && me.m >= 150; b.title = '미네랄 복권 — 150 미네랄로 시민 노리기'; }
      }
      b.classList.toggle('off', !enabled);
      b.classList.toggle('ready', c.k === 'build' && G.buildMode && G.buildMode.key === c.key && G.buildMode.kind === 'tower');
      b.classList.toggle('ready', c.k === 'summon' && G.buildMode && G.buildMode.key === c.key && G.buildMode.kind === 'unit');
      if (cost.textContent !== costTxt) cost.textContent = costTxt;
    });
  }

  function updateSelection(G, t) {
    const me = G.me;
    const st = selectedTower(G);
    const un = selectedUnit(G);
    if (st) {
      const info = TOWER_INFO[st.type];
      el.lbl1.textContent = '공격력'; el.lbl2.textContent = '사거리';
      el.lbl3.textContent = '킬 수'; el.lbl4.textContent = '진화';
      el.selName.textContent = info.name + (st.type <= 2 ? ` Lv.${st.type + 1}` : '');
      const mult = 1 + 0.12 * (me ? me.wp : 0);
      el.selDmg.textContent = info.dmg ? Math.round(info.dmg * mult) : '탐지';
      el.selRng.textContent = (info.detect ? info.detect : info.range).toFixed(1);
      el.selKills.textContent = st.kills;
      el.selUp.textContent = st.type === 0 ? '강화 가능' : st.type === 1 ? '킹 가능' : '최종';
      el.selHint.textContent = info.desc;
      el.selHp.style.width = '100%';
      ART.drawWire(wireCtx, wireCanvas.width, wireCanvas.height, st.type, t);
      return;
    }
    if (un) {
      const s = SHOP_INFO.find(q => q.key === un.key) || { name: un.key, cost: [0, 0], dmg: 0, range: 1, style: 'single', desc: '' };
      el.lbl1.textContent = '공격력'; el.lbl2.textContent = '사거리';
      el.lbl3.textContent = '킬 수'; el.lbl4.textContent = '공격 유형';
      el.selName.textContent = s.name + ' (상점 유닛)';
      const mult = 1 + 0.12 * (me ? me.wp : 0);
      el.selDmg.textContent = Math.round(s.dmg * mult);
      el.selRng.textContent = (s.range || 1).toFixed(1);
      el.selKills.textContent = un.kills;
      el.selUp.textContent = STYLE_NAME[s.style] || '단일';
      el.selHint.textContent = (s.desc || '') + (s.air ? ' · 공중 공격 가능' : ' · 지상만') + ' · 팔면 60% 환급';
      el.selHp.style.width = '100%';
      wireCtx.clearRect(0, 0, wireCanvas.width, wireCanvas.height);
      ART.drawAlly(wireCtx, un.key, wireCanvas.width / 2, wireCanvas.height * 0.8, t, -1.2);
      return;
    }
    if (me) {
      el.lbl1.textContent = '공격 업글'; el.lbl2.textContent = '공속 업글';
      el.lbl3.textContent = '킬 수'; el.lbl4.textContent = '클리어';
      el.selName.textContent = `${me.n} · ${me.r === 'zerg' ? '저그' : me.r === 'terran' ? '테란' : '프로토스'}`;
      el.selDmg.textContent = `Lv.${me.wp}`;
      el.selRng.textContent = `Lv.${me.ad}`;
      el.selKills.textContent = me.k;
      el.selUp.textContent = `${me.bw || 0}/30`;
      el.selHint.textContent = '타워/유닛을 탭하면 이름·정보가 표시됩니다 · Q W E R D 건설 · 1~9 상점';
    } else {
      el.selName.textContent = '타워를 선택하세요';
      el.selDmg.textContent = '-'; el.selRng.textContent = '-';
      el.selKills.textContent = '-'; el.selUp.textContent = '-';
      el.selHint.textContent = '타워를 탭하면 정보가 표시됩니다';
    }
    el.selHp.style.width = '0%';
    ART.drawWire(wireCtx, wireCanvas.width, wireCanvas.height, -1, t);
  }

  let onlineSig = '';
  function renderOnline(G) {
    const list = G.online || [];
    const sig = list.map(q => `${q.n}:${q.s}:${q.on}:${q.me}:${q.ov}`).join('|');
    if (sig === onlineSig) return;
    onlineSig = sig;
    if (el.onlineCount) el.onlineCount.textContent = list.length;
    if (!el.onlineList) return;
    if (!list.length) { el.onlineList.innerHTML = '<span class="obEmpty">접속자가 없습니다</span>'; return; }
    el.onlineList.innerHTML = list.map(q => {
      const st = q.on ? `S${q.s}${q.ov ? ' ☠' : ''}` : '로비';
      return `<span class="obChip${q.me ? ' me' : ''}${q.on ? ' play' : ''}">${esc(q.n)} <b>${st}</b></span>`;
    }).join('');
  }

  function renderRank(G) {
    const lb = G.lb || [];
    const sig = lb.map(q => `${q.r}:${q.n}:${q.b}:${q.s}`).join('|');
    if (sig === rankSig) return;
    rankSig = sig;
    let html = '';
    lb.forEach(q => {
      const cls = q.me ? ' me' : (q.live ? ' live' : '');
      const medal = q.r === 1 ? '🥇' : q.r === 2 ? '🥈' : q.r === 3 ? '🥉' : q.r;
      html += `<li class="rankRow${cls}">
        <span class="rk">${medal}</span>
        <span class="nm">${esc(q.n)}</span>
        <span class="sc"><b>${q.b}</b><i>스테이지</i></span>
      </li>`;
    });
    if (!lb.length) html = '<li class="rankEmpty">아직 기록이 없습니다 — 첫 돌파의 주인공이 되세요!</li>';
    el.rankList.innerHTML = html;
    const mine = (G.me && lb.find(q => q.me)) || null;
    el.rankMe.innerHTML = mine
      ? `내 순위 <b>#${mine.r}</b> · <b>${mine.b}</b> 스테이지 클리어`
      : (G.me ? `내 기록 <b>${G.me.bw || 0}</b> 스테이지 · TOP10 진입을 노려보세요` : '');
  }

  function renderAnn(G) {
    const ann = G.ann || [];
    const top = ann[ann.length - 1];
    if (top && top.i !== lastAnnId) {
      lastAnnId = top.i;
      announce(top.msg, top.kind);
      el.annTicker.textContent = top.msg;
      el.annTicker.classList.remove('hidden');
    }
    const sig = ann.map(a => a.i).join(',');
    if (sig === annSig) return;
    annSig = sig;
    let html = '';
    ann.slice().reverse().forEach(a => {
      html += `<div class="annRow${a.kind === 'final' ? ' final' : ''}">${esc(a.msg)}</div>`;
    });
    if (!html) html = '<div class="annEmpty">돌파 소식이 여기에 표시됩니다</div>';
    el.annList.innerHTML = html;
  }

  // ------------------------------------------------------------------
  function showLobby(G) {
    el.lobbyOverlay.classList.remove('hidden');
    el.resultOverlay.classList.add('hidden');
    el.joinBtn.disabled = false;
    el.continueBtn.disabled = false;
    el.joinBtn.textContent = '게임 입장';
    renderContinue();
    if (G && G.lb) { renderRank(G); renderAnn(G); }
  }

  function hideLobby() { el.lobbyOverlay.classList.add('hidden'); }

  function renderResult(G) {
    if (G.phase !== 'over' || !G.me) { el.resultOverlay.classList.add('hidden'); return; }
    el.resultOverlay.classList.remove('hidden');
    const me = G.me;
    const win = !!me.vic;
    el.resultTitle.textContent = win ? '🏆 30 스테이지 완주!' : '☠ 탈락';
    el.resultSub.textContent = win ? '영웅 아콘을 격파했습니다!' : `STAGE ${G.stage} 에서 기지가 함락되었습니다`;
    el.resultStats.innerHTML = `
      <div><span>도달 스테이지</span><b>${G.stage} / 30</b></div>
      <div><span>클리어</span><b>${me.bw || 0}</b></div>
      <div><span>처치</span><b>${me.k}</b></div>`;
    const lb = G.lb || [];
    const mine = lb.find(q => q.me);
    let s = '';
    lb.slice(0, 5).forEach(q => {
      s += `<div class="rrow ${q.me ? 'me' : ''}"><div class="rk">${q.r}</div>
        <div class="nm">${esc(q.n)}</div><div class="sc">${q.b} 스테이지</div></div>`;
    });
    if (mine && mine.r > 5) {
      s += `<div class="rrow me"><div class="rk">${mine.r}</div><div class="nm">${esc(mine.n)}</div><div class="sc">${mine.b} 스테이지</div></div>`;
    }
    el.resultRank.innerHTML = s;
    el.retryBtn.textContent = `STAGE ${Math.max(1, G.stage)} 재도전`;
  }

  return {
    init, update, toast, banner, announce, hint, toggleRank, setTab,
    showLobby, hideLobby, renderResult, renderContinue, get tab() { return tab; },
    el, profile: () => profile, COLORS, RACES, TOWER_INFO, SHOP_INFO, TABS, STYLE_NAME,
    CMDS: BUILD_TAB, cmdsForTab,
  };
})();
