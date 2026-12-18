/* =========================================================================
   net.js — WebSocket 우선, 실패하면 /api/sync 폴링으로 자동 폴백
   ========================================================================= */
'use strict';

const Net = (() => {
  const S = {
    ws: null,
    token: localStorage.getItem('sd_token') || '',
    profile: null,
    resume: null,
    best: 0,
    joined: false,
    pid: null,
    usingPoll: false,
    closedByUser: false,
    tries: 0,
    pollTimer: null,
    pollFails: 0,
    wsRetryAt: 0,
    gotSnap: false,
    joinAt: 0,
    wsTimer: null,
    cmds: [],
    lastSnap: 0,
    onSnapshot: null,
    onJoined: null,
    onStatus: null,
    onErr: null,
  };
  if (!S.token) {
    S.token = 'tk' + Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem('sd_token', S.token);
  }

  function status(txt, cls) { if (S.onStatus) S.onStatus(txt, cls); }
  function joinMsg() {
    const p = S.profile || {};
    const m = { t: 'join', nick: p.nick, race: p.race, color: p.color, token: S.token, best: S.best };
    if (S.resume) m.resume = S.resume;
    return m;
  }

  function connect(profile, opts) {
    S.profile = profile;
    S.resume = (opts && opts.resume) || null;
    S.best = (opts && opts.best) || 0;
    S.closedByUser = false;
    openWS();
  }

  function openWS() {
    if (S.usingPoll) return;
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    let ws;
    try { ws = new WebSocket(`${proto}//${location.host}/ws`); }
    catch (e) { startPolling('웹소켓 연결 불가'); return; }
    S.ws = ws;
    let opened = false;
    const watchdog = setTimeout(() => {
      if (!opened) { try { ws.close(); } catch (e) { } startPolling('서버 응답 지연'); }
    }, 7000);

    ws.onopen = () => {
      opened = true; clearTimeout(watchdog);
      S.tries = 0;
      status('연결됨', 'good');
      sendRaw(joinMsg());
      const q = S.cmds.splice(0);
      q.forEach(c => { if (c.t !== 'join') send(c); });
    };
    ws.onmessage = (e) => {
      let msg; try { msg = JSON.parse(e.data); } catch (err) { return; }
      handle(msg);
    };
    ws.onclose = () => {
      clearTimeout(watchdog);
      S.ws = null;
      S.joined = false;
      if (S.closedByUser) return;
      S.tries++;
      if (S.tries <= 4) {
        status('재연결 중… (' + S.tries + ')', 'warn');
        setTimeout(openWS, 900 + S.tries * 500);
      } else {
        startPolling('웹소켓 연결 끊김');
      }
    };
    ws.onerror = () => { };
  }

  function handle(msg) {
    if (msg.t === 'joined') {
      S.joined = true; S.pid = msg.pid;
      S.gotSnap = false; S.joinAt = Date.now();
      if (msg.token) { S.token = msg.token; localStorage.setItem('sd_token', S.token); }
      if (S.onJoined) S.onJoined(msg);
      // 웹소켓이 붙었는데 스냅샷이 끝내 오지 않으면(프록시가 WS를 먹는 환경) 폴링으로 전환
      if (S.wsTimer) clearTimeout(S.wsTimer);
      S.wsTimer = setTimeout(() => {
        if (S.ws && !S.usingPoll && S.joined && !S.gotSnap && Date.now() - S.joinAt >= 1500) {
          startPolling('웹소켓 응답 없음');
        }
      }, 1900);
      return;
    }
    if (msg.t === 'needjoin') {
      sendRaw(joinMsg());
      return;
    }
    if (msg.t === 'err') { if (S.onErr) S.onErr(msg.m); return; }
    if (msg.t === 'left') { S.joined = false; return; }
    if (msg.t === 's') {
      S.gotSnap = true;
      S.lastSnap = Date.now();
      if (S.wsTimer) { clearTimeout(S.wsTimer); S.wsTimer = null; }
      if (msg.me) S.pid = msg.me;
      if (S.onSnapshot) S.onSnapshot(msg);
      return;
    }
  }

  function sendRaw(obj) {
    if (S.ws && S.ws.readyState === 1) S.ws.send(JSON.stringify(obj));
    else if (S.cmds.length < 24) S.cmds.push(obj);
  }

  function send(obj) {
    if (S.usingPoll || !S.ws || S.ws.readyState !== 1) {
      if (S.cmds.length < 24) S.cmds.push(obj);
      return;
    }
    S.ws.send(JSON.stringify(obj));
  }

  // 실시간 채팅 전송 — 서버는 받은 메시지를 스냅샷(ch/chs)으로 모든 접속자에게 돌려준다
  function sendChat(text) {
    const t = String(text == null ? '' : text).replace(/\s+/g, ' ').trim().slice(0, 120);
    if (!t) return false;
    send({ t: 'chat', m: t });
    return true;
  }

  // ---- 폴링 폴백 ----
  function startPolling(reason) {
    if (S.usingPoll) return;
    S.usingPoll = true;
    S.joined = false;               // 첫 폴링 스냅샷에서 lobby 면 onJoined 로 시작 명령을 다시 보낸다
    if (S.wsTimer) { clearTimeout(S.wsTimer); S.wsTimer = null; }
    status('폴링 모드로 전환 (' + reason + ')', 'warn');
    if (S.ws) { try { S.ws.onclose = null; S.ws.close(); } catch (e) { } S.ws = null; }
    pollOnce();
  }

  async function pollOnce() {
    if (!S.usingPoll) return;
    const body = { token: S.token, cmds: S.cmds.splice(0, 12), best: S.best };
    if (!S.joined && S.profile) {
      body.nick = S.profile.nick; body.race = S.profile.race; body.color = S.profile.color;
      if (S.resume) body.resume = S.resume;
    }
    try {
      const r = await fetch('/api/sync', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const msg = await r.json();
      if (msg && msg.t === 's' && msg.p) {
        S.gotSnap = true;
        if (!S.joined) {
          S.joined = true;
          if (msg.ph === 'lobby' && S.onJoined) S.onJoined({ pid: msg.me, how: 'poll', started: 0 });
        }
        S.pid = msg.me || S.pid;
        if (msg.err && msg.err.length && S.onErr) msg.err.forEach(m => S.onErr(m));
        if (S.onSnapshot) S.onSnapshot(msg);
      }
      S.pollFails = 0;
    } catch (e) {
      S.pollFails++;
    }
    if (Date.now() > S.wsRetryAt) {
      S.wsRetryAt = Date.now() + 45000;
      if (tryBackToWS()) return;
    }
    let iv = document.hidden ? 900 : 130;
    if (S.pollFails > 3) iv = Math.min(2000, 300 * S.pollFails);
    S.pollTimer = setTimeout(pollOnce, iv);
  }

  function tryBackToWS() {
    if (!S.profile || typeof WebSocket === 'undefined') return false;
    try {
      const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
      const test = new WebSocket(`${proto}//${location.host}/ws`);
      let ok = false;
      test.onopen = () => {
        ok = true;
        S.usingPoll = false;
        if (S.pollTimer) clearTimeout(S.pollTimer);
        S.ws = test;
        S.tries = 0;
        S.joined = false;
        test.onmessage = (e) => { try { handle(JSON.parse(e.data)); } catch (err) { } };
        test.onclose = () => {
          S.ws = null; S.joined = false;
          if (!S.closedByUser) startPolling('웹소켓 끊김');
        };
        test.send(JSON.stringify(joinMsg()));
      };
      test.onerror = () => { try { test.close(); } catch (e) { } };
      setTimeout(() => { if (!ok) { try { test.close(); } catch (e) { } } }, 4000);
      return true;
    } catch (e) { return false; }
  }

  function leave() {
    S.closedByUser = true;
    if (S.ws) { try { S.ws.send(JSON.stringify({ t: 'leave' })); } catch (e) { } try { S.ws.close(); } catch (e) { } }
    if (S.pollTimer) clearTimeout(S.pollTimer);
    S.usingPoll = false;
    S.joined = false;
  }

  return {
    connect, send, sendChat, leave,
    set onSnapshot(f) { S.onSnapshot = f; }, set onJoined(f) { S.onJoined = f; },
    set onStatus(f) { S.onStatus = f; }, set onErr(f) { S.onErr = f; },
    get pid() { return S.pid; }, get joined() { return S.joined; },
    get usingPoll() { return S.usingPoll; }, get token() { return S.token; },
    set best(v) { S.best = v; }, set resume(v) { S.resume = v; },
  };
})();
