/* =========================================================================
   hud.js — 개인 물량막기 콘솔 UI
   자원/생명 건물 HP/일꾼 · 커맨드 카드(뽑기/유닛/업글/관리) · 선택정보 · TOP10 · 로비 · 결과
   ========================================================================= */
'use strict';

const HUD = (() => {
  const $ = (id) => document.getElementById(id);
  const el = {};
  const COLORS = ['#ff5b52', '#4f9dff', '#57e08a', '#e8c877', '#b06aff', '#4fe0d0', '#ff9a4d', '#e8e8e8'];
  const STYLE_NAME = { single: '단일', splash: '광역', line: '직선 관통', storm: '사이오닉 스톰', scarab: '스캐럽 폭발' };
  // 서버 sim.SHOP 과 같은 순서 · 같은 비용
  const SHOP_INFO = [
    { key: 'zergling', name: '저글링', cost: 35, dmg: 10, cd: 0.65, range: 2.6, air: false, style: 'single', hp: 70, armor: 0, tier: 1, desc: '값싼 근접 요원 · 빠른 연타' },
    { key: 'marine', name: '마린', cost: 45, dmg: 11, cd: 0.55, range: 4.4, air: true, style: 'single', hp: 80, armor: 1, tier: 1, desc: '지상/공중 사격 · 가성비 기본병' },
    { key: 'zealot', name: '질럿', cost: 70, dmg: 22, cd: 0.85, range: 2.8, air: false, style: 'single', hp: 180, armor: 2, tier: 1, desc: '근접 쌍수 사이오닉 블레이드' },
    { key: 'firebat', name: '파이어뱃', cost: 105, dmg: 20, cd: 0.85, range: 3.0, air: false, style: 'splash', hp: 120, armor: 1, tier: 1, desc: '근접 화염 스플래시' },
    { key: 'vulture', name: '벌쳐', cost: 110, dmg: 18, cd: 0.50, range: 4.0, air: false, style: 'single', hp: 90, armor: 1, tier: 2, desc: '초고속 연사 레이서' },
    { key: 'hydralisk', name: '히드라리스크', cost: 140, dmg: 20, cd: 0.90, range: 4.6, air: true, style: 'single', hp: 110, armor: 1, tier: 2, desc: '지상/공중 모두 사격' },
    { key: 'dragoon', name: '드라군', cost: 170, dmg: 34, cd: 1.10, range: 5.0, air: true, style: 'single', hp: 200, armor: 2, tier: 2, desc: '사거리 긴 플라즈마 포' },
    { key: 'goliath', name: '골리앗', cost: 180, dmg: 24, cd: 0.60, range: 4.6, air: true, style: 'single', hp: 260, armor: 3, tier: 2, desc: '공중 대응 기계 병기' },
    { key: 'ghost', name: '고스트', cost: 205, dmg: 48, cd: 1.25, range: 6.2, air: true, style: 'single', hp: 90, armor: 1, tier: 2, desc: '초장거리 저격' },
    { key: 'mutalisk', name: '뮤탈리스크', cost: 220, dmg: 18, cd: 0.70, range: 4.0, air: true, style: 'splash', hp: 140, armor: 1, tier: 2, desc: '공중 연쇄 스플래시' },
    { key: 'darktemplar', name: '다크 템플러', cost: 230, dmg: 60, cd: 0.80, range: 3.0, air: false, style: 'splash', hp: 130, armor: 2, tier: 2, desc: '근접 베기 · 소형 스플래시' },
    { key: 'hightemplar', name: '하이 템플러', cost: 270, dmg: 42, cd: 1.80, range: 6.0, air: true, style: 'storm', hp: 100, armor: 1, tier: 2, desc: '사이오닉 스톰 — 넓은 범위 마법' },
    { key: 'tank', name: '시즈 탱크', cost: 290, dmg: 68, cd: 2.00, range: 7.0, air: false, style: 'splash', hp: 320, armor: 4, tier: 3, desc: '초장거리 광역 포격' },
    { key: 'lurker', name: '러커', cost: 255, dmg: 40, cd: 1.30, range: 4.6, air: false, style: 'line', hp: 160, armor: 2, tier: 3, desc: '직선 관통 가시' },
    { key: 'reaver', name: '리버', cost: 340, dmg: 90, cd: 2.10, range: 6.5, air: false, style: 'scarab', hp: 260, armor: 3, tier: 3, desc: '스캐럽 강력 스플래시' },
    { key: 'archon', name: '아콘', cost: 350, dmg: 52, cd: 0.90, range: 4.0, air: true, style: 'splash', hp: 260, armor: 2, tier: 3, desc: '플라즈마 광역' },
    { key: 'guardian', name: '가디언', cost: 400, dmg: 75, cd: 2.00, range: 8.0, air: true, style: 'splash', hp: 240, armor: 3, tier: 3, desc: '초장거리 폭격' },
    { key: 'torrasque', name: '토라스크', cost: 420, dmg: 85, cd: 1.20, range: 3.6, air: false, style: 'splash', hp: 600, armor: 5, tier: 3, desc: '거대 울트라 — 근접 학살' },
    { key: 'rayner', name: '짐 레이너', cost: 560, dmg: 70, cd: 0.45, range: 6.0, air: true, style: 'single', hp: 500, armor: 4, tier: 4, desc: '테란 영웅 — 초고속 저격' },
    { key: 'kerrigan', name: '케리건', cost: 660, dmg: 110, cd: 0.70, range: 5.0, air: true, style: 'splash', hp: 550, armor: 4, tier: 4, desc: '저그 여왕 — 광역 사이오닉' },
    { key: 'battlecruiser', name: '배틀크루저', cost: 790, dmg: 120, cd: 1.40, range: 8.0, air: true, style: 'splash', hp: 800, armor: 5, tier: 4, desc: '테란 제독함 — 대함 폭격' },
  ];
  // 서버 sim.GACHA_COST 와 같은 비용
  const GACHA_COST = { unit: 90, adv: 160, hero: 250 };
  const UPG_MAX = { weapon: 10, armor: 8, adrenal: 8, crit: 8, luck: 6, supply: 5 };
  const UPG_BASE = { weapon: 100, armor: 110, adrenal: 120, crit: 140, luck: 180, supply: 150 };
  const UPG_STEP = { weapon: 65, armor: 70, adrenal: 80, crit: 95, luck: 120, supply: 130 };
  const GACHA_SHOW = {
    unit: ['marine', 'zergling', 'zealot', 'hydralisk', 'firebat', 'vulture'],
    adv: ['dragoon', 'mutalisk', 'goliath', 'ghost', 'darktemplar', 'hightemplar', 'marauder'],
    hero: ['archon', 'reaver', 'torrasque', 'guardian', 'rayner', 'kerrigan', 'battlecruiser'],
  };
  // 뽑기가 메인! 기본 탭 = 뽑기
  const GACHA_TAB = [
    { k: 'gacha', kind: 'unit', label: '일반 뽑기', hot: 'Q', cost: 90, type: -9, icon: 8 },
    { k: 'gacha', kind: 'adv', label: '고급 뽑기', hot: 'W', cost: 160, type: -10, icon: 9 },
    { k: 'gacha', kind: 'hero', label: '영웅 뽑기', hot: 'E', cost: 250, type: -11, icon: 10 },
  ];
  const SHOP_TAB = SHOP_INFO.map((s, i) => ({ k: 'summon', key: s.key, label: s.name, type: 100 + i, shop: i, hot: i < 9 ? String(i + 1) : '' }));
  const UPG_TAB = [
    { k: 'up', kind: 'weapon', label: '공격력', hot: 'Z', type: -3, icon: 6 },
    { k: 'up', kind: 'armor', label: '방어력', hot: 'X', type: -4, icon: 7 },
    { k: 'up', kind: 'adrenal', label: '공속', hot: 'C', type: -5, icon: 9 },
    { k: 'up', kind: 'crit', label: '치명타', hot: 'V', type: -15, icon: 10 },
    { k: 'up', kind: 'luck', label: '뽑기확률', hot: 'B', type: -16, icon: 8 },
    { k: 'up', kind: 'supply', label: '인구수 확장', hot: 'G', type: -19, icon: 11 },
  ];
  const MANAGE_TAB = [
    { k: 'sell', label: '판매', hot: 'S', type: -2, icon: 10 },
    { k: 'move', label: '재배치', hot: 'M', type: -6, icon: 7 },
    { k: 'dedupe', label: '중복정리', hot: '', type: -17, icon: 10 },
    { k: 'push', label: '강제정리', hot: '', type: -18, icon: 9 },
    { k: 'auto', label: '자동진행', hot: '', type: -14, icon: null },
  ];
  const TABS = { gacha: GACHA_TAB, shop: SHOP_TAB, upg: UPG_TAB, manage: MANAGE_TAB };
  let tab = 'gacha';
  let profile = { nick: '', race: 'terran', color: 1 };
  let cb = {};
  let btnEls = [];
  let wireCanvas = null, wireCtx = null, iconTime = 0;
  let rankSig = '', annSig = '', lastAnnId = 0;
  let chatSig = '', chatUnread = 0, chatMobile = false;

  function init(callbacks) {
    cb = callbacks || {};
    [
      'hudMin', 'hudLife', 'hudKills', 'hudCiv', 'hudTimer', 'hudWp', 'hudAr', 'hudAd', 'hudSupLv',
      'hudRem', 'hudSup', 'topMin', 'topSup', 'topLife', 'resSup',
      'stageNum', 'stageName', 'stageMax', 'banner', 'toasts', 'buildHint',
      'cmdCard', 'cmdTabs', 'wire',
      'selName', 'selDmg', 'selRng', 'selKills', 'selUp', 'selHint', 'selHp', 'lbl1', 'lbl2', 'lbl3', 'lbl4',
      'lobbyOverlay', 'nickInput', 'lobbyInfo', 'joinBtn', 'lobbyRankBtn',
      'continueBox', 'continueBtn', 'newRunBtn',
      'resultOverlay', 'resultTitle', 'resultSub', 'resultStats', 'resultRank',
      'retryBtn', 'restartBtn', 'lobbyBtn',
      'helpOverlay', 'helpClose', 'btnHelp', 'btnRank', 'btnSound',
      'rankPanel', 'rankList', 'rankMe', 'rankClose', 'annList', 'annTicker', 'annBanner',
      'onlineCount', 'onlineList', 'btnStart', 'startNum', 'btnAuto',
      'nextWave', 'btnLand', 'speedBar', 'spd1', 'spd2', 'spd3', 'hudSpeed', 'hudBlk',
      'statusPanel', 'spOnlineCount', 'spOnlineList', 'spTopList', 'spRound', 'spRoundMax',
      'minimap', 'miniWrap', 'miniZone', 'specBar', 'specText', 'specBack', 'btnSelectAll',
      'secBar', 'sec1', 'sec2', 'sec3', 'sec4',
      'chatPanel', 'chatList', 'chatInput', 'chatSend', 'chatClose', 'chatOnline',
      'btnBgm', 'btnChat', 'chatBadge',
    ].forEach(id => el[id] = $(id));

    const saved = JSON.parse(localStorage.getItem('sd_profile') || 'null');
    if (saved) profile = Object.assign(profile, saved, { race: 'terran' });
    if (el.nickInput) el.nickInput.value = profile.nick || '';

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
    [1, 2, 3].forEach((v) => {
      const b = el['spd' + v];
      if (b) b.onclick = () => { if (cb.onCmd) cb.onCmd({ k: 'speed', v }); };
    });
    el.btnHelp.onclick = () => el.helpOverlay.classList.toggle('hidden');
    el.helpClose.onclick = () => el.helpOverlay.classList.add('hidden');
    el.btnSound.onclick = () => {
      const m = SFX.toggle();
      el.btnSound.textContent = m ? '🔇' : '🔊';
    };
    el.btnSound.textContent = SFX.muted() ? '🔇' : '🔊';
    // 배경음악(BGM) 별도 ON/OFF 토글
    if (el.btnBgm) {
      refreshBgmBtn();
      el.btnBgm.onclick = () => {
        SFX.ensure();
        const on = SFX.toggleBgm();
        refreshBgmBtn();
        toast(on ? '배경음악 ON' : '배경음악 OFF', '');
      };
    }
    initChat();

    el.cmdTabs.querySelectorAll('.ctab').forEach(b => {
      b.onclick = () => setTab(b.dataset.tab);
    });
    // 접속자 닉네임 클릭/탭 → 실시간 관전
    const watchClick = (e) => {
      const node = e.target && e.target.closest ? e.target.closest('[data-wid]') : null;
      if (!node) return;
      const id = node.getAttribute('data-wid');
      const nick = node.getAttribute('data-wn') || '';
      e.preventDefault();
      if (id && cb.onWatch) cb.onWatch(id, nick);
    };
    if (el.onlineList) el.onlineList.addEventListener('click', watchClick);
    if (el.spOnlineList) el.spOnlineList.addEventListener('click', watchClick);
    if (el.specBack) el.specBack.onclick = () => { if (cb.onWatchBack) cb.onWatchBack(); };
    if (el.btnSelectAll) el.btnSelectAll.onclick = () => { if (cb.onSelectAll) cb.onSelectAll(); };
    // 섹터 1/2/3/4 선택 버튼
    if (el.secBar) {
      el.secBar.querySelectorAll('.secBtn').forEach(b => {
        b.onclick = () => { const n = parseInt(b.getAttribute('data-sec'), 10) || 1; if (cb.onSector) cb.onSector(n); };
      });
    }
    buildCommandCard();
    if (!el.console) el.console = $('console');
    wireCanvas = el.wire; wireCtx = wireCanvas.getContext('2d');
    window.addEventListener('resize', () => { iconTime = 0; });
    renderContinue();
  }

  function setTab(t) {
    if (!TABS[t]) t = 'gacha';
    tab = t;
    el.cmdTabs.querySelectorAll('.ctab').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
    if (!el.console) el.console = $('console');
    if (el.console) el.console.classList.toggle('shop-open', t === 'shop');
    buildCommandCard();
    setTimeout(relayout, 30);
    iconTime = 0;
  }

  function cmdsForTab() { return TABS[tab] || GACHA_TAB; }

  function renderContinue() {
    const s = Save.read();
    const st = s ? Math.max(1, Math.min(15, s.stage)) : 0;
    if (!s || st < 1) {
      el.continueBox.classList.add('hidden');
      el.joinBtn.classList.remove('hidden');
      return;
    }
    el.continueBox.classList.remove('hidden');
    el.joinBtn.classList.add('hidden');
    el.continueBtn.textContent = `이어하기 (${st >= 15 ? 'Final 15' : 'Round ' + st})`;
    el.newRunBtn.textContent = '처음부터 새로 시작';
    if (s.nick) { profile.nick = s.nick; el.nickInput.value = s.nick; }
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

  function refreshBgmBtn() {
    if (!el.btnBgm) return;
    const on = SFX.bgm();
    el.btnBgm.classList.toggle('on', on);
    el.btnBgm.classList.toggle('off', !on);
    el.btnBgm.textContent = '🎵';
    el.btnBgm.title = on ? '배경음악(BGM) ON — 누르면 끄기' : '배경음악(BGM) OFF — 누르면 켜기';
  }

  // ------------------------------------------------------------------
  // 실시간 채팅 — 입력/전송(Enter) · 모바일 드로어 토글 · 새 메시지 배지
  // ------------------------------------------------------------------
  function isChatMobile() {
    return document.body.classList.contains('mobile-land') ||
      (window.matchMedia && window.matchMedia('(max-width:760px)').matches);
  }
  function chatVisible() {
    if (!el.chatPanel) return false;
    if (isChatMobile()) return el.chatPanel.classList.contains('open');
    return getComputedStyle(el.chatPanel).display !== 'none';
  }
  function setChatOpen(open) {
    if (!el.chatPanel) return;
    el.chatPanel.classList.toggle('open', !!open);
    if (el.btnChat) el.btnChat.classList.toggle('open', !!open);
    if (open) {
      chatUnread = 0;
      if (el.chatBadge) { el.chatBadge.classList.add('hidden'); el.chatBadge.textContent = '0'; }
      if (cb.onChatRead) cb.onChatRead();
      renderChat(G, true);
      scrollChatBottom();
    }
  }
  function scrollChatBottom() {
    if (el.chatList) el.chatList.scrollTop = el.chatList.scrollHeight;
  }
  function sendChatInput() {
    if (!el.chatInput) return;
    const text = String(el.chatInput.value || '').replace(/\s+/g, ' ').trim().slice(0, 120);
    if (!text) { el.chatInput.value = ''; return; }
    if (cb.onChat) cb.onChat(text);
    el.chatInput.value = '';
    el.chatInput.focus();
  }
  function initChat() {
    if (!el.chatInput || !el.chatSend) return;
    el.chatSend.onclick = (e) => { e.preventDefault(); sendChatInput(); };
    el.chatInput.addEventListener('keydown', (e) => {
      // 한글 IME 조합 중의 Enter 는 전송하지 않는다
      if (e.isComposing || e.keyCode === 229) return;
      if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); sendChatInput(); }
      else if (e.key === 'Escape') { el.chatInput.blur(); }
      e.stopPropagation();
    });
    el.chatInput.addEventListener('focus', () => { try { View.setHold(true); } catch (err) { } });
    el.chatInput.addEventListener('blur', () => { try { View.setHold(false); } catch (err) { } });
    if (el.btnChat) el.btnChat.onclick = () => {
      setChatOpen(!el.chatPanel.classList.contains('open'));
    };
    if (el.chatClose) el.chatClose.onclick = () => setChatOpen(false);
    // 입력칸을 누를 때 게임 캔버스 단축키/드래그로 번지지 않게 막는다
    ['pointerdown', 'mousedown', 'touchstart'].forEach(ev => {
      el.chatPanel.addEventListener(ev, (e) => e.stopPropagation(), { passive: true });
    });
    window.addEventListener('resize', () => {
      const m = isChatMobile();
      if (m !== chatMobile) { chatMobile = m; chatSig = ''; }
    });
  }
  function setChatUnread(n) {
    chatUnread = Math.max(0, n | 0);
    if (chatVisible()) chatUnread = 0;
    if (el.chatBadge) {
      el.chatBadge.textContent = chatUnread > 99 ? '99+' : String(chatUnread);
      el.chatBadge.classList.toggle('hidden', chatUnread <= 0);
    }
  }
  function renderChat(G, force) {
    if (!el.chatList || !G) return;
    const list = G.chat || [];
    const last = list.length ? list[list.length - 1].i : 0;
    const on = (G.online || []).length;
    const sig = list.length + ':' + last + ':' + on;
    if (!force && sig === chatSig) return;
    chatSig = sig;
    if (el.chatOnline) el.chatOnline.textContent = on;
    const nearBottom = el.chatList.scrollHeight - el.chatList.scrollTop - el.chatList.clientHeight < 30;
    const frag = document.createDocumentFragment();
    if (!list.length) {
      const em = document.createElement('div');
      em.className = 'chatEmpty';
      em.textContent = '아직 채팅이 없습니다 — 친구에게 한마디!';
      frag.appendChild(em);
    } else {
      const myId = G.me && G.me.i;
      for (const m of list.slice(-50)) {
        const row = document.createElement('div');
        row.className = 'chatMsg' + (myId && m.sid === myId ? ' me' : '');
        const nk = document.createElement('span');
        nk.className = 'cmNick';
        nk.textContent = String(m.n || '?');
        if (!(myId && m.sid === myId)) {
          nk.style.color = COLORS[((m.c | 0) % COLORS.length + COLORS.length) % COLORS.length];
        }
        const tx = document.createElement('span');
        tx.className = 'cmText';
        tx.textContent = String(m.m == null ? '' : m.m);   // XSS 방지 — 항상 textContent
        try { if (m.t) row.title = new Date(m.t * 1000).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }); } catch (e) { }
        row.appendChild(nk); row.appendChild(tx);
        frag.appendChild(row);
      }
    }
    el.chatList.textContent = '';
    el.chatList.appendChild(frag);
    if (nearBottom || force) scrollChatBottom();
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

  function upCost(kind, lv) { return UPG_BASE[kind] + UPG_STEP[kind] * (lv || 0); }

  // ------------------------------------------------------------------
  function relayout() { try { Renderer.resize(); } catch (e) { } }

  function onView() {
    // 가로/세로 전환 시 아이콘 다시 그리고 버튼 라벨 갱신
    iconTime = 0;
    if (el.btnLand) {
      const show = View.phoneLike ? View.phoneLike() : false;
      el.btnLand.classList.toggle('hidden', !show);
      el.btnLand.classList.toggle('on', !!(View.state && View.state().pref));
      el.btnLand.textContent = View.state && View.state().rotated ? '🔄 가로(회전)' : '🔄 가로';
    }
    relayout();
  }

  /** 정비 시간 예고 칩 — 입구 위에 “다음: 질럿 ×24” */
  function updateNextWave(G) {
    const box = el.nextWave;
    if (!box) return;
    const nx = G.next;
    const show = !!(nx && G.phase === 'play' && !G.waveActive && G.me && !G.me.ov);
    if (!show) { box.classList.add('hidden'); return; }
    box.classList.remove('hidden');
    box.classList.toggle('boss', !!nx.boss);
    box.querySelector('.nwName').textContent = (nx.boss ? '★' : '') + (nx.name || '');
    box.querySelector('.nwCount').textContent = '×' + (nx.cnt || 0);
    const badges = [];
    if (nx.boss) badges.push('<i class="bd boss">보스</i>');
    else if (nx.mini) badges.push('<i class="bd mini">특수</i>');
    if (nx.air) badges.push('<i class="bd air">공중</i>');
    box.querySelector('.nwBadges').innerHTML = badges.join('');
    box.title = `${nx.label || ('ROUND ' + nx.n)} ${nx.sname || ''} — 총 ${nx.total}기 · ${(nx.comp || []).join(' · ')}`;
    try {
      const p = Renderer.worldToScreen((MAP.SPAWN[0] + 0.5) * 32, (MAP.SPAWN[1] + 0.5) * 32);
      const stage = document.getElementById('stage');
      const w = box.offsetWidth || 120, h = box.offsetHeight || 22;
      const sw = stage ? stage.offsetWidth : 800, sh = stage ? stage.offsetHeight : 600;
      const left = Math.max(6, Math.min(sw - w - 6, p.x + 2));
      const top = Math.max(64, Math.min(sh - h - 6, p.y + 46));
      box.style.left = Math.round(left) + 'px';
      box.style.top = Math.round(top) + 'px';
    } catch (e) { }
  }

  function update(G) {
    const me = G.me;
    const t = performance.now() / 1000;
    el.hudMin.textContent = me ? me.m : 0;
    el.hudLife.textContent = me ? Math.ceil(me.l) : 0;
    el.hudKills.textContent = me ? me.k : 0;
    el.hudCiv.textContent = me ? (me.civ || 0) : 0;
    el.hudWp.textContent = me ? `Lv.${me.wp || 0}` : 'Lv.0';
    if (el.hudAr) el.hudAr.textContent = me ? `Lv.${me.ar || 0}` : 'Lv.0';
    el.hudAd.textContent = me ? `Lv.${me.ad || 0}` : 'Lv.0';
    if (el.hudSupLv) el.hudSupLv.textContent = me ? `Lv.${me.supl || 0}` : 'Lv.0';
    // 상단 HUD: 라운드 · 남은 적 · 킬 · 미네랄 · 인구수 · 생명 · 배속
    const isFinal = (G.stage || 1) >= (G.roundMax || 15);
    if (el.stageNum) el.stageNum.textContent = isFinal ? `FINAL ${G.roundMax || 15}` : `Round ${Math.max(1, G.stage || 1)}`;
    if (el.stageMax) { el.stageMax.textContent = isFinal ? '' : `/ Final ${G.roundMax || 15}`; el.stageMax.style.display = isFinal ? 'none' : ''; }
    el.stageName.textContent = G.stageName || '';
    if (el.topMin) el.topMin.textContent = me ? me.m : 0;
    if (el.topLife) el.topLife.textContent = me ? `HP ${Math.ceil(me.l)}` : 'HP 0';
    if (el.topSup) el.topSup.textContent = me ? `${me.sup || 0}/${me.supm || 17}` : '0/17';
    if (el.resSup) el.resSup.textContent = me ? `${me.sup || 0}/${me.supm || 17}` : '0/17';
    if (el.hudRem) el.hudRem.textContent = me ? (me.rem || 0) : 0;
    if (el.spRound) el.spRound.textContent = isFinal ? `FINAL ${G.roundMax || 15}` : `Round ${Math.max(1, G.stage || 1)}`;
    if (el.spRoundMax) el.spRoundMax.textContent = isFinal ? '' : `/ Final ${G.roundMax || 15}`;
    if (el.miniZone) el.miniZone.textContent = G.watch ? `👁 ${G.watch.n}` : '내 구역';
    // 섹터 선택 바 — 선택한 섹터 강조 · 섹터별 현재/최대 인원 표시
    if (el.secBar && me) {
      const sc = me.sec || [0, 0, 0, 0], scap = me.seccap || 5;
      for (let i = 1; i <= 4; i++) {
        const b = el['sec' + i]; if (!b) continue;
        const cnt = sc[i - 1] || 0;
        const q = b.querySelector('i');
        const txt = `${cnt}/${scap}`;
        if (q && q.textContent !== txt) q.textContent = txt;
        b.classList.toggle('on', (G.sector || 1) === i);
        b.classList.toggle('full', cnt >= scap);
        const tt = `섹터 ${i} — ${cnt}/${scap}기 · ${i === 1 ? '오른쪽 위 코너' : i === 2 ? '왼쪽 아래 코너' : i === 3 ? '왼쪽 안쪽 코너' : '코어 앞 코너'}`;
        if (b.title !== tt) b.title = tt;
      }
    }
    if (G.phase === 'play') {
      const rem = me ? (me.rem || 0) : 0;
      if (G.watch) {
        const sm = G.specMe;
        if (el.hudTimer) el.hudTimer.textContent = `👁 ${G.watch.n} 관전 중 — ${G.specLabel || ''} · 남은 적 ${sm ? (sm.rem || 0) : 0}`;
      } else if (G.waveActive) {
        el.hudTimer.textContent = `${isFinal ? 'FINAL ' + (G.roundMax || 15) : 'ROUND ' + G.stage} 진행 · 남은 적 ${rem}`;
      } else if (G.auto) el.hudTimer.textContent = `다음 라운드까지 ${(G.prep || 0).toFixed(1)}s · 남은 적 ${rem} · 자동진행`;
      else el.hudTimer.textContent = `정비 시간 · 남은 적 ${rem}${G.next ? ' · 다음 ' + G.next.name + ' ×' + G.next.cnt : ''} — [▶ ${isFinal ? 'FINAL ' + (G.roundMax || 15) : 'ROUND ' + Math.max(1, G.stage || 1)} 시작]`;
    } else if (G.phase === 'over') el.hudTimer.textContent = '게임 종료';
    else el.hudTimer.textContent = '대기 중';
    const canStart = G.phase === 'play' && !!(me && me.al) && !G.waveActive && !G.watch;
    if (el.btnStart) {
      el.btnStart.classList.toggle('hidden', !canStart);
      if (canStart && el.startNum) el.startNum.textContent = isFinal ? `FINAL ${G.roundMax || 15}` : `ROUND ${Math.max(1, G.stage)}`;
    }
    if (el.btnAuto) {
      el.btnAuto.classList.toggle('hidden', G.phase !== 'play' || !!G.watch);
      const atxt = `자동진행 ${G.auto ? 'ON' : 'OFF'}`;
      if (el.btnAuto.textContent !== atxt) el.btnAuto.textContent = atxt;
      el.btnAuto.classList.toggle('on', !!G.auto);
    }
    // 관전 배너
    if (el.specBar) {
      if (G.watch) {
        el.specBar.classList.remove('hidden');
        const sm = G.specMe;
        if (el.specText) {
          el.specText.textContent = `👁 ${G.watch.n} 관전 중 · ${G.specLabel || 'Round ' + G.specStage} ${G.specSn || ''}`
            + (sm ? ` · HP ${Math.ceil(sm.l)} · 남은 적 ${sm.rem || 0}` : '');
        }
      } else el.specBar.classList.add('hidden');
    }
    // 모바일 전체 선택 버튼
    if (el.btnSelectAll) {
      const units = (me && me.units) || [];
      const sel = (G.sel && G.sel.kind === 'unit') ? (G.sel.ids || []) : [];
      const allSel = units.length > 0 && sel.length === units.length;
      el.btnSelectAll.textContent = allSel ? `선택 해제 (${sel.length})` : `전체 선택 (${units.length})`;
      el.btnSelectAll.classList.toggle('on', sel.length > 0);
      el.btnSelectAll.disabled = !units.length || !!G.watch || G.phase !== 'play';
    }
    renderSpeed(me);
    if (el.hudBlk) el.hudBlk.textContent = (me && me.blk) || 0;
    updateSelection(G, t);
    updateCmds(G);
    updateNextWave(G);
    renderOnline(G);
    renderRank(G);
    renderAnn(G);
    renderChat(G);
    if (t - iconTime > 0.22) { iconTime = t; drawIcons(t); }
    if (G.phase === 'over') renderResult(G);
  }

  function renderSpeed(me) {
    const sp = (me && me.sp) || 1;
    [1, 2, 3].forEach((v) => {
      const b = el['spd' + v];
      if (b) b.classList.toggle('on', sp === v);
    });
    if (el.hudSpeed) el.hudSpeed.textContent = sp + 'x';
  }

  function iconBg(g, cv) {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, cv.width, cv.height);
    const gr = g.createRadialGradient(cv.width / 2, cv.height * 0.35, 2, cv.width / 2, cv.height * 0.5, cv.width * 0.72);
    gr.addColorStop(0, 'rgba(44,66,88,0.45)'); gr.addColorStop(1, 'rgba(8,12,18,0.2)');
    g.fillStyle = gr; g.fillRect(0, 0, cv.width, cv.height);
  }

  function drawIcons(t) {
    btnEls.forEach(({ cv, c }) => {
      const g = cv.getContext('2d');
      if (c.k === 'gacha' || c.k === 'summon') {
        iconBg(g, cv);
        let key = c.key;
        if (c.k === 'gacha') {
          const list = (GACHA_SHOW[c.kind] || GACHA_SHOW.unit).filter(k => k !== 'marauder');
          key = list[Math.floor(t * 1.5 + (c.kind === 'hero' ? 1 : c.kind === 'adv' ? 3 : 0)) % list.length];
        }
        // 원작 스프라이트(정사각 박스)가 카드 안에 꽉 차게 스케일
        const wide = ART.allySize ? ART.allySize(key) : 44;
        const sc = Math.min(1.55, (cv.width * 0.9) / wide, (cv.height * 0.82) / wide);
        g.save();
        g.translate(cv.width / 2, cv.height * 0.88);
        g.scale(sc, sc);
        g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
        ART.drawAlly(g, key, 0, 0, t, -1.2);
        g.restore();
        if (c.k === 'gacha') {
          // 등급 별 표시 (상단 가운데 — 키/비용과 겹치지 않게)
          g.fillStyle = c.kind === 'hero' ? '#ffe9a3' : c.kind === 'adv' ? '#9fe4ff' : '#cfe0ee';
          g.font = 'bold 9px monospace'; g.textAlign = 'center'; g.textBaseline = 'top';
          g.fillText(c.kind === 'hero' ? '★영웅' : c.kind === 'adv' ? '★고급' : '일반', cv.width / 2, 2);
        }
      } else if (c.type >= 0) ART.drawCmdIcon(cv, c.type, t);
      else if (c.icon != null) ART.drawCmdIcon(cv, c.icon, t);
      else {
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.clearRect(0, 0, cv.width, cv.height);
      }
    });
  }

  function selectedUnits(G) {
    if (!G.sel || !G.me || G.sel.kind !== 'unit') return [];
    const ids = G.sel.ids || [];
    return (G.me.units || []).filter(u => ids.includes(u.id));
  }
  function selectedUnit(G) {
    const us = selectedUnits(G);
    return us.length === 1 ? us[0] : null;
  }

  function updateCmds(G) {
    const me = G.me;
    const alive = me && me.al && G.phase === 'play' && !G.watch;
    const nUnits = me ? (G.me.units || []).length : 0;
    const supMax = me ? (me.supm || 17) : 17;
    const selN = (G.sel && G.sel.kind === 'unit') ? (G.sel.ids || []).length : 0;
    const secCnt = me ? (me.sec || [0, 0, 0, 0]) : [0, 0, 0, 0];
    const secCap = me ? (me.seccap || 5) : 5;
    const hasFreeSec = secCnt.some(c => c < secCap);
    const secNow = Math.max(1, Math.min(4, G.sector || 1));
    btnEls.forEach(({ b, c, cost }) => {
      let enabled = false, costTxt = '';
      if (c.k === 'gacha') {
        const m = GACHA_COST[c.kind] || 90;
        costTxt = `${m}`;
        enabled = alive && me.m >= m && nUnits < supMax && hasFreeSec;
        b.title = (nUnits >= supMax ? `인구수 가득 참 (${nUnits}/${supMax}) — 업글 탭 인구수 확장 · ` : '')
          + (!hasFreeSec ? `모든 섹터 가득 참 (${secCap}/${secCap}×4) — 판매·인구수 확장 · ` : '')
          + `현재 섹터 ${secNow} (${secCnt[secNow - 1] || 0}/${secCap})에 배치 · `
          + (c.kind === 'hero'
            ? '영웅 뽑기 — 250 미네랄 · 1회 1기! 고급(티어3)·영웅(티어4) 확률 대박'
            : c.kind === 'adv'
              ? '고급 뽑기 — 160 미네랄 · 1회 1기! 중급(티어2~3) 위주 + 영웅 확률'
              : '일반 뽑기 — 90 미네랄 · 1회 1기! 값싼 유닛 위주 (가끔 고급 · 영웅) (메인!)');
      } else if (c.k === 'summon') {
        const s = SHOP_INFO[c.shop];
        costTxt = s ? `${s.cost}` : '';
        enabled = alive && me.m >= s.cost && nUnits < supMax && hasFreeSec;
        b.title = (nUnits >= supMax ? `인구수 가득 참 (${nUnits}/${supMax}) — 업글 탭 인구수 확장 · ` : '')
          + (!hasFreeSec ? `모든 섹터 가득 참 (${secCap}/${secCap}×4) — 판매·인구수 확장 · ` : '')
          + `선택한 섹터(${secNow}: ${secCnt[secNow - 1] || 0}/${secCap}) 타일에 배치 · `
          + `${s.name} — 미네랄 ${s.cost} · 공격력 ${s.dmg} · 사거리 ${s.range} · ${STYLE_NAME[s.style] || ''} · ${s.desc}`;
      } else if (c.k === 'up') {
        const lv = me ? (c.kind === 'weapon' ? me.wp : c.kind === 'armor' ? me.ar : c.kind === 'adrenal' ? me.ad
          : c.kind === 'crit' ? (me.cr || 0) : c.kind === 'supply' ? (me.supl || 0) : (me.lk || 0)) : 0;
        const mx = UPG_MAX[c.kind];
        const m = upCost(c.kind, lv);
        costTxt = lv >= mx ? 'MAX' : `${m}`;
        enabled = alive && lv < mx && me.m >= m;
        b.title = c.kind === 'weapon'
          ? `공격력 업그레이드 Lv.${lv} — 모든 아군 유닛 피해 +12% (최대 ${mx})`
          : c.kind === 'armor'
            ? `방어력 업그레이드 Lv.${lv} — 아군이 받는 피해 -${(lv * 2.4).toFixed(1)}씩 · 자동 수리 +${(lv * 0.18).toFixed(1)}%/s · 생명 건물 피해 -${Math.round(lv * 6)}% (최대 ${mx})`
            : c.kind === 'adrenal'
              ? `공격 속도 업그레이드 Lv.${lv} — 모든 아군 유닛 공격 속도 +7% (최대 ${mx})`
              : c.kind === 'crit'
                ? `치명타 확률 업그레이드 Lv.${lv} — 치명타 ${Math.round((0.05 + 0.035 * lv) * 100)}% · 치명타 피해 ×2.2 (최대 ${mx})`
                : c.kind === 'supply'
                  ? `인구수 확장 Lv.${lv} — 최대 인구수 +5 (현재 ${me ? me.supm : 17} → ${Math.min(40, (me ? me.supm : 17) + 5)} · 최대 40)`
                  : `뽑기 확률 강화 Lv.${lv} — 뽑기에서 상위 등급이 나올 확률 +${(lv * 3)}% (최대 ${mx})`;
      } else if (c.k === 'dedupe') {
        costTxt = '60%';
        enabled = alive && nUnits > 2;
        b.title = '같은 유닛 중복 정리 — 종류별로 2기만 남기고 나머지를 60% 환급 판매';
      } else if (c.k === 'push') {
        costTxt = me && me.pc > 0 ? `${Math.ceil(me.pc)}s` : 'OK';
        enabled = alive && (!me || !me.pc);
        b.title = '강제 이동/정리 — 한 지점에 뭉쳐 낀 적을 전장 위로 다시 펼친다';
      } else if (c.k === 'sell') {
        enabled = alive && selN > 0;
        b.title = '선택한 유닛 판매 (구매가의 60% 환급)';
      } else if (c.k === 'move') {
        enabled = alive && selN > 0;
        b.title = '선택한 유닛을 빈 전장 타일로 재배치 (M) — PC 우클릭·모바일 탭으로도 바로 이동';
      } else if (c.k === 'auto') {
        costTxt = G.auto ? 'ON' : 'OFF';
        enabled = true;
        b.title = '자동 진행 토글 — 켜면 정비 시간 후 자동으로 다음 라운드 시작';
      }
      b.classList.toggle('off', !enabled);
      const isReady = (c.k === 'summon' || c.k === 'gacha') && G.buildMode && G.buildMode.kind === 'unit' && G.buildMode.key === c.key && G.buildMode.kind2 === c.kind;
      b.classList.toggle('ready', !!isReady);
      b.classList.toggle('ready2', c.k === 'move' && G.buildMode && G.buildMode.kind === 'move');
      if (cost.textContent !== costTxt) cost.textContent = costTxt;
    });
  }

  function setLbl(node, longTxt, shortTxt) {
    if (!node) return;
    const ll = node.querySelector('.ll'), ls = node.querySelector('.ls');
    if (ll) ll.textContent = longTxt; else node.textContent = longTxt;
    if (ls) ls.textContent = shortTxt || longTxt;
  }

  function updateSelection(G, t) {
    const me = G.me;
    const us = selectedUnits(G);
    const un = us.length === 1 ? us[0] : null;
    if (us.length > 1) {
      const cnt = {};
      us.forEach(u => { const s = SHOP_INFO.find(q => q.key === u.key); const nm = s ? s.name : u.key; cnt[nm] = (cnt[nm] || 0) + 1; });
      const parts = Object.keys(cnt).map(k => `${k}×${cnt[k]}`);
      setLbl(el.lbl1, '선택 유닛', '선택'); setLbl(el.lbl2, '유닛 수', '수');
      setLbl(el.lbl3, '킬 합계', '킬'); setLbl(el.lbl4, '평균 HP', 'HP');
      el.selName.textContent = `${us.length}기 선택 — ${parts.slice(0, 3).join(' ')}${parts.length > 3 ? ' …' : ''}`;
      el.selDmg.textContent = parts[0] || '-'; el.selRng.textContent = `${us.length}기`;
      el.selKills.textContent = us.reduce((a, u) => a + (u.kills || 0), 0);
      const hpAvg = us.reduce((a, u) => a + (u.hp == null ? 1 : u.hp), 0) / us.length;
      el.selUp.textContent = Math.round(hpAvg * 100) + '%';
      el.selHint.textContent = 'PC: 우클릭 빈 칸 이동 · 적 우클릭 일점사 · 좌드래그 박스 선택 / 모바일: 빈 칸 탭 이동 · 적 탭 일점사';
      el.selHp.style.width = Math.round(hpAvg * 100) + '%';
      el.selHp.style.background = 'linear-gradient(#6ff58f,#1f9b3f)';
      wireCtx.clearRect(0, 0, wireCanvas.width, wireCanvas.height);
      ART.drawWire(wireCtx, wireCanvas.width, wireCanvas.height, 0, t);
      return;
    }
    if (un) {
      const s = SHOP_INFO.find(q => q.key === un.key) || { name: un.key, cost: 0, dmg: 0, range: 1, style: 'single', desc: '' };
      setLbl(el.lbl1, '공격력', '공격'); setLbl(el.lbl2, '사거리', '사거리');
      setLbl(el.lbl3, '킬 수', '킬'); setLbl(el.lbl4, '공격 유형', '유형');
      el.selName.textContent = s.name + (s.tier === 4 ? ' ★영웅' : '');
      const mult = 1 + 0.12 * (me ? me.wp : 0);
      el.selDmg.textContent = Math.round(s.dmg * mult);
      el.selRng.textContent = (s.range || 1).toFixed(1);
      el.selKills.textContent = un.kills;
      el.selUp.textContent = STYLE_NAME[s.style] || '단일';
      const hpR = un.hp == null ? 1 : Math.max(0, Math.min(1, un.hp));
      const hpMax = s.hp || 80;
      el.selHint.textContent = `${Math.round(hpMax * hpR)} / ${hpMax} HP · 방어력 ${(s.armor || 0)} + 방업 ${(me ? (me.ar || 0) : 0)}`
        + (s.air ? ' · 공중 공격' : ' · 지상만') + ' · 우클릭/탭으로 이동·일점사 · 판매 S · 재배치 M';
      el.selHp.style.width = Math.round(hpR * 100) + '%';
      el.selHp.style.background = hpR > 0.55 ? 'linear-gradient(#6ff58f,#1f9b3f)'
        : hpR > 0.28 ? 'linear-gradient(#ffe27a,#d69a1e)' : 'linear-gradient(#ff8a7a,#d63a2e)';
      wireCtx.clearRect(0, 0, wireCanvas.width, wireCanvas.height);
      const wbox = ART.allySize ? ART.allySize(un.key) : 44;
      const wsc = Math.min(1.6, (wireCanvas.width * 0.9) / wbox, (wireCanvas.height * 0.84) / wbox);
      wireCtx.save();
      wireCtx.translate(wireCanvas.width / 2, wireCanvas.height * 0.9);
      wireCtx.scale(wsc, wsc);
      ART.drawAlly(wireCtx, un.key, 0, 4 / wsc, t, -1.2);
      wireCtx.restore();
      return;
    }
    if (me) {
      setLbl(el.lbl1, '공격 업글', '공격'); setLbl(el.lbl2, '방어 업글', '방어');
      setLbl(el.lbl3, '공속 업글', '공속'); setLbl(el.lbl4, '클리어', '클리어');
      el.selName.textContent = `${me.n} · 생명 건물 방어`;
      el.selDmg.textContent = `Lv.${me.wp || 0}`;
      el.selRng.textContent = `Lv.${me.ar || 0}`;
      el.selKills.textContent = `Lv.${me.ad || 0}`;
      el.selUp.textContent = `${me.bw || 0}/15`;
      const pct = Math.max(0, Math.min(1, (me.l || 0) / (me.lm || 1)));
      el.selHint.textContent = `생명 건물 ${Math.ceil(me.l)} / ${me.lm} · 유닛 탭 선택 → 빈 칸 탭 이동 · 적 탭 일점사 · 회색 절벽 벽에는 배치 불가`;
      el.selHp.style.width = Math.round(pct * 100) + '%';
      el.selHp.style.background = pct > 0.55 ? 'linear-gradient(#6ff58f,#1f9b3f)' : pct > 0.28 ? 'linear-gradient(#ffe27a,#d69a1e)' : 'linear-gradient(#ff8a7a,#d63a2e)';
    } else {
      el.selName.textContent = '유닛을 선택하세요';
      el.selDmg.textContent = '-'; el.selRng.textContent = '-';
      el.selKills.textContent = '-'; el.selUp.textContent = '-';
      el.selHint.textContent = '유닛을 탭하면 상세 정보가 표시됩니다';
      el.selHp.style.width = '0%';
    }
    ART.drawWire(wireCtx, wireCanvas.width, wireCanvas.height, -1, t);
  }

  let onlineSig = '';
  function renderOnline(G) {
    const list = G.online || [];
    const sig = list.map(q => `${q.id || ''}:${q.n}:${q.s}:${q.on}:${q.me}:${q.ov}:${q.al}`).join('|');
    if (sig === onlineSig) return;
    onlineSig = sig;
    if (el.onlineCount) el.onlineCount.textContent = list.length;
    if (el.spOnlineCount) el.spOnlineCount.textContent = list.length;
    if (el.onlineList) {
      if (!list.length) { el.onlineList.innerHTML = '<span class="obEmpty">접속자가 없습니다</span>'; }
      else {
        el.onlineList.innerHTML = list.map(q => {
          const st = q.on ? `${q.s >= 15 ? 'F' : 'R'}${q.s}${q.ov ? ' ☠' : ''}` : '로비';
          const att = (!q.me && q.id) ? ` data-wid="${esc(q.id)}" data-wn="${esc(q.n)}" title="탭해서 관전"` : '';
          return `<span class="obChip${q.me ? ' me' : ''}${q.on ? ' play' : ''}${(!q.me && q.id) ? ' watchable' : ''}"${att}>${esc(q.n)} <b>${st}</b></span>`;
        }).join('');
      }
    }
    // 상황판 — 닉네임 탭 → 실시간 관전 · 현재 라운드 표시
    if (el.spOnlineList) {
      if (!list.length) { el.spOnlineList.innerHTML = '<div class="spEmpty">지금은 접속자가 없습니다</div>'; }
      else {
        el.spOnlineList.innerHTML = list.map(q => {
          let st, cls = '';
          if (!q.on) { st = '로비'; cls = ' lobby'; }
          else if (q.ov) { st = '☠ ' + (q.s >= 15 ? 'F' : 'R') + q.s; cls = ' dark'; }
          else st = (q.al ? '▶ ' : '') + (q.s >= 15 ? 'F' : 'R') + q.s;
          const att = (!q.me && q.id) ? ` data-wid="${esc(q.id)}" data-wn="${esc(q.n)}" title="탭해서 관전"` : '';
          return `<div class="spRow spOnRow${q.me ? ' me' : ''}${q.on ? '' : ' idle'}${(!q.me && q.id) ? ' watchable' : ''}"${att}>
            <i class="spLiveDot"></i><span class="spNk">${esc(q.n)}</span><span class="spSt${cls}">${st}</span></div>`;
        }).join('');
      }
    }
  }

  function renderRank(G) {
    const lb = G.lb || [];
    const sig = lb.map(q => `${q.r}:${q.n}:${q.b}:${q.s}:${q.me ? 1 : 0}`).join('|');
    if (sig === rankSig) return;
    rankSig = sig;
    let html = '', spHtml = '';
    lb.forEach(q => {
      const cls = q.me ? ' me' : (q.live ? ' live' : '');
      const medal = q.r === 1 ? '🥇' : q.r === 2 ? '🥈' : q.r === 3 ? '🥉' : q.r;
      html += `<li class="rankRow${cls}">
        <span class="rk">${medal}</span>
        <span class="nm">${esc(q.n)}</span>
        <span class="sc"><b>${q.b}</b><i>라운드</i></span>
      </li>`;
      spHtml += `<li class="spRow spTopRow r${q.r}${q.me ? ' me' : ''}${q.live ? ' live' : ''}">
        <span class="spRk">${q.r}</span><span class="spNk">${esc(q.n)}</span><span class="spSt">${q.b >= 15 ? 'F' : 'R'}${q.b}</span></li>`;
    });
    if (!lb.length) html = '<li class="rankEmpty">아직 기록이 없습니다 — 첫 돌파의 주인공이 되세요!</li>';
    if (!lb.length) spHtml = '<li class="spEmpty">아직 기록이 없습니다<br>첫 돌파의 주인공이 되세요!</li>';
    el.rankList.innerHTML = html;
    if (el.spTopList) el.spTopList.innerHTML = spHtml;
    const mine = (G.me && lb.find(q => q.me)) || null;
    el.rankMe.innerHTML = mine
      ? `내 순위 <b>#${mine.r}</b> · <b>${mine.b}</b> 라운드 클리어`
      : (G.me ? `내 기록 <b>${G.me.bw || 0}</b> 라운드 · TOP10 진입을 노려보세요` : '');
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
    try { View.setLobby(true); } catch (e) { }
    el.resultOverlay.classList.add('hidden');
    el.joinBtn.disabled = false;
    el.continueBtn.disabled = false;
    el.joinBtn.textContent = '게임 입장';
    renderContinue();
    if (G && G.lb) { renderRank(G); renderAnn(G); }
  }

  function hideLobby() {
    el.lobbyOverlay.classList.add('hidden');
    try { View.setLobby(false); } catch (e) { }   // 입장 → 가로(landscape) 플레이로 전환
  }

  function renderResult(G) {
    if (G.phase !== 'over' || !G.me) { el.resultOverlay.classList.add('hidden'); return; }
    el.resultOverlay.classList.remove('hidden');
    const me = G.me;
    const win = !!me.vic;
    el.resultTitle.textContent = win ? '🏆 Final 15 최종 클리어!' : '☠ 패배';
    el.resultSub.textContent = win ? '최종 보스 영웅 아콘을 막아냈습니다!' : `${G.label || ('Round ' + G.stage)} — 생명 건물이 파괴되었습니다`;
    el.resultStats.innerHTML = `
      <div><span>도달 라운드</span><b>${G.stage} / 15</b></div>
      <div><span>클리어</span><b>${me.bw || 0}</b></div>
      <div><span>처치</span><b>${me.k}</b></div>`;
    const lb = G.lb || [];
    const mine = lb.find(q => q.me);
    let s = '';
    lb.slice(0, 5).forEach(q => {
      s += `<div class="rrow ${q.me ? 'me' : ''}"><div class="rk">${q.r}</div>
        <div class="nm">${esc(q.n)}</div><div class="sc">${q.b} 라운드</div></div>`;
    });
    if (mine && mine.r > 5) {
      s += `<div class="rrow me"><div class="rk">${mine.r}</div><div class="nm">${esc(mine.n)}</div><div class="sc">${mine.b} 라운드</div></div>`;
    }
    el.resultRank.innerHTML = s;
    el.retryBtn.textContent = `${G.label || ('Round ' + G.stage)} 재도전`;
  }

  return {
    init, update, toast, banner, announce, hint, toggleRank, setTab, onView,
    showLobby, hideLobby, renderResult, renderContinue, get tab() { return tab; },
    chatVisible, setChatOpen, setChatUnread, refreshBgmBtn,
    el, profile: () => profile, COLORS, SHOP_INFO, TABS, STYLE_NAME, GACHA_COST, UPG_MAX,
    CMDS: GACHA_TAB, cmdsForTab, upCost,
  };
})();
