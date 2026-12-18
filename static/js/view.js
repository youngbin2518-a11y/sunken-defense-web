/* =========================================================================
   view.js — 모바일 가로(landscape) 플레이 지원
   - 폰(터치 기기)에서 세로로 열리면 Screen Orientation API 로 가로 잠금을 시도하고,
     미지원/거부/세로 유지 상태에서는 body 를 90도 강제 회전(CSS)해 가로 화면으로 플레이.
   - 회전 중에는 터치 좌표(화면) → 레이아웃 좌표 변환을 제공한다 (캔버스 타일 터치).
   - 가로 UI 레이아웃 클래스(body.mobile-land)를 붙여 왼쪽 큰 맵 + 오른쪽 컴팩트 레일 배치.
   - punch-prison-3d-web 에서 검증된 방식(force-land + toLocal)을 그대로 따른다.
   ========================================================================= */
'use strict';

const View = (() => {
  let pref = true;        // 가로 고정 선호 (사용자 토글, localStorage 저장)
  let hold = false;       // 타이핑 중 잠시 회전 해제
  let lobbyOpen = true;   // 로비(닉네임 입력 폼)는 세로 그대로 — 입장 순간 가로로 전환
  let rotated = false;    // 지금 CSS 90도 회전 중
  let land = false;       // 가로 UI 레이아웃 사용 중
  let onChange = null;

  try { pref = localStorage.getItem('sd_land') !== '0'; } catch (e) { pref = true; }

  function phoneLike() {
    try {
      if (window.matchMedia && window.matchMedia('(pointer:coarse)').matches) return true;
    } catch (e) { }
    return (navigator.maxTouchPoints || 0) > 0;
  }

  function wantRotate() {
    if (!pref || hold || lobbyOpen) return false;
    if (!phoneLike()) return false;
    return window.innerHeight > window.innerWidth;   // 폰이 세로일 때만 90도 회전
  }

  /** 로비 표시/숨김에 따라 가로 전환 시점을 조절한다 */
  function setLobby(on) {
    on = !!on;
    if (lobbyOpen === on) return;
    lobbyOpen = on;
    refresh();
  }

  /** body 회전 적용 + 가로 UI 클래스. 반환 = 레이아웃 크기 */
  function apply() {
    const b = document.body;
    const W = Math.max(1, window.innerWidth), H = Math.max(1, window.innerHeight);
    rotated = wantRotate();
    if (rotated) {
      b.classList.add('land-rot');
      b.style.width = H + 'px';
      b.style.height = W + 'px';
      b.style.transform = 'translate(' + W + 'px,0) rotate(90deg)';
    } else {
      b.classList.remove('land-rot');
      b.style.width = '';
      b.style.height = '';
      b.style.transform = '';
    }
    const lw = rotated ? H : W, lh = rotated ? W : H;
    land = phoneLike() && lw > lh && lw >= 560;
    b.classList.toggle('mobile-land', land);
    b.classList.toggle('tiny-land', land && lh < 340);
    return { w: lw, h: lh, land, rotated };
  }

  function refresh() {
    apply();
    if (onChange) { try { onChange(state()); } catch (e) { } }
    try { if (window.Renderer) Renderer.resize(); } catch (e) { }
  }

  /** 화면(클라이언트) 좌표 → body 레이아웃 좌표 */
  function clientToLayout(cx, cy) {
    if (!rotated) return { x: cx, y: cy };
    return { x: cy, y: window.innerWidth - cx };
  }
  /** body 레이아웃 좌표 → 화면(클라이언트) 좌표 (테스트/디버그용) */
  function layoutToClient(lx, ly) {
    if (!rotated) return { x: lx, y: ly };
    return { x: window.innerWidth - ly, y: lx };
  }
  /** 요소의 body 기준 레이아웃 위치 (transform 영향 없음) */
  function layoutOffset(el) {
    let x = 0, y = 0, n = el;
    while (n) { x += n.offsetLeft || 0; y += n.offsetTop || 0; n = n.offsetParent; }
    return { x, y };
  }
  /** 포인터 이벤트 → 캔버스 내부 레이아웃 좌표 */
  function canvasPoint(el, clientX, clientY) {
    const p = clientToLayout(clientX, clientY);
    const o = layoutOffset(el);
    return { x: p.x - o.x, y: p.y - o.y };
  }

  /** 사용자 제스처(입장 버튼) 안에서 호출 — 전체화면 + 가로 방향 잠금 시도 */
  function enterLandscape() {
    if (!phoneLike()) return;
    pref = true;
    try { localStorage.setItem('sd_land', '1'); } catch (e) { }
    try {
      const de = document.documentElement;
      if (de && de.requestFullscreen && !document.fullscreenElement) {
        const pr = de.requestFullscreen({ navigationUI: 'hide' });
        if (pr && pr.catch) pr.catch(() => { });
      }
    } catch (e) { }
    try {
      const so = window.screen && window.screen.orientation;
      if (so && so.lock) {
        const lk = so.lock('landscape');
        if (lk && lk.catch) lk.catch(() => { });
      }
    } catch (e) { }
    setTimeout(refresh, 90);
    setTimeout(refresh, 480);
  }

  function toggleLand() {
    pref = !pref;
    try { localStorage.setItem('sd_land', pref ? '1' : '0'); } catch (e) { }
    refresh();
    return pref;
  }

  /** 닉네임 입력 중에는 회전을 잠시 풀어 정상 방향으로 타이핑 */
  function setHold(v) {
    if (hold === !!v) return;
    hold = !!v;
    refresh();
  }

  function state() {
    return { land, rotated, phone: phoneLike(), pref, lobby: lobbyOpen,
      w: Math.round(document.body.offsetWidth), h: Math.round(document.body.offsetHeight) };
  }

  function init(handler) {
    onChange = handler || null;
    apply();
    refresh();
    window.addEventListener('resize', () => refresh());
    window.addEventListener('orientationchange', () => {
      setTimeout(refresh, 120); setTimeout(refresh, 420);
    });
    document.addEventListener('fullscreenchange', () => setTimeout(refresh, 120));
    window.addEventListener('load', () => refresh());
    return state();
  }

  return {
    init, refresh, apply, state, toggleLand, enterLandscape, setHold, setLobby,
    clientToLayout, layoutToClient, layoutOffset, canvasPoint, phoneLike,
    get land() { return land; }, get rotated() { return rotated; },
  };
})();
