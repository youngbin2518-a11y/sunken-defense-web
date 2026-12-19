"""
개인 물량막기 — Flask + WebSocket(flask-sock) 서버.

- `/` 접속 → 닉네임 입력 → **혼자 자기 라운드(1~30) 진행**
- 중앙 생명 건물 HP가 0이 되면 패배. 회색 전장(애쉬월드)에 유닛을 뽑기·구매해 배치·길막·일점사.
- Round 1 ~ Final 23 (원작 A2.3 hell 23라운드·총 11,680기) · 최대 인구 자동 확장(라운드 돌파마다 +2, 20→45) · 4종족/분류 × 공격력·방어력 8업글 · 선택권 적립 추가 뽑기 · 실시간 관전(다른 플레이어 닉네임 탭).
- 누군가 라운드를 돌파하면 접속 중인 모두에게 공지, 오른쪽 TOP10 상황판 갱신
- WebSocket이 막히는 환경을 위해 `/api/sync` 폴링 폴백도 제공한다.
- 랭킹은 SQLite(`sunken.db`)에 저장되어 Render 무료 서버가 잠들어도 남는다.
"""
import json
import os
import queue
import threading
import time
import traceback
import uuid

from flask import Flask, jsonify, request, send_from_directory
from flask_sock import Sock

import sim
from sim import GAME

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=os.path.join(BASE, "static"), static_url_path="/static")
app.config["SOCK_SERVER_OPTIONS"] = {"ping_interval": 20}
sock = Sock(app)

SNAPSHOT_HZ = 12


class Conn:
    def __init__(self, cid):
        self.id = cid
        self.q = queue.Queue(maxsize=6)
        self.session = None
        self.alive = True
        self.last = time.time()
        self.full_tick = 0

    def push(self, obj):
        try:
            self.q.put_nowait(obj)
        except queue.Full:
            try:
                self.q.get_nowait()
                self.q.put_nowait(obj)
            except Exception:
                pass


GAME.conns = {}

_pump_lock = threading.Lock()
_pump_last = time.time()


def pump(max_dt=0.12):
    """벽시계 기준으로 시뮬레이션을 진행시킨다.

    요청 처리 스레드(/api/sync · /ws)에서도 호출하므로, 백그라운드 스레드가 돌지 않는
    호스팅 환경(Render 등)에서도 게임이 정상적으로 흐른다.
    max_dt 를 작게 잡아 두는 이유: 3x 배속에서도 한 서브틱이 0.36초를 넘지 않아
    적이 길막 유닛을 뚫고 지나가는 터널링이 생기지 않는다.
    """
    global _pump_last
    with _pump_lock:
        now = time.time()
        dt = now - _pump_last
        if dt < 0.010:
            return
        _pump_last = now
        try:
            GAME.compact_tick(min(dt, max_dt))
        except Exception:
            traceback.print_exc()


def sim_loop():
    while GAME.running:
        pump()
        time.sleep(1.0 / 30)


def broadcast_loop():
    """스냅샷을 모든 연결에 뿌린다."""
    interval = 1.0 / SNAPSHOT_HZ
    last = time.time()
    while GAME.running:
        time.sleep(max(0.0, interval - (time.time() - last)))
        last = time.time()
        conns = list(GAME.conns.values())
        if not conns:
            continue
        try:
            with GAME.lock:
                for c in conns:
                    s = c.session
                    if s is None or getattr(c, "stall", False):
                        continue
                    snap = GAME.snapshot(s)
                    # 랭킹은 3초에 한 번만 무겁게 계산해도 충분하지만 항상 최신으로 보낸다
                    c.push(json.dumps(snap, separators=(",", ":"), ensure_ascii=False))
        except Exception:
            traceback.print_exc()


def _join_conn(c, msg):
    nick = str(msg.get("nick", ""))[:12]
    race = str(msg.get("race", "zerg"))
    try:
        color = int(msg.get("color", 0))
    except Exception:
        color = 0
    token = str(msg.get("token", ""))[:40] or uuid.uuid4().hex
    resume = msg.get("resume") if isinstance(msg.get("resume"), dict) else None
    best = msg.get("best", 0)
    s, how = GAME.join(nick, race, color, token, c.id, resume=resume, best=best)
    c.session = s
    out = {"t": "joined", "pid": s.id, "token": s.token, "how": how,
           "nick": s.nick, "stage": max(1, s.stage), "best": max(s.best_stage, s.cleared),
           "started": 1 if s.started else 0}
    if resume:
        norm = sim.normalize_save(resume)
        if norm:
            out["resume"] = norm
    return out


@app.route("/")
def index():
    return send_from_directory(os.path.join(BASE, "static"), "index.html")


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/api/state")
def api_state():
    pump()
    with GAME.lock:
        return jsonify({
            "sessions": [{
                "id": s.id, "nick": s.nick, "stage": s.stage, "lives": s.lives,
                "kills": s.kills, "minerals": int(s.minerals),
                "units": len(s.units), "hp": int(s.lives), "alive": s.alive, "over": s.over,
                "best": max(s.best_stage, s.cleared),
            } for s in GAME.sessions.values()],
            "top": GAME.leaderboard(10),
            "ann": GAME.ann[-5:],
            # 실시간 채팅 최근 20줄 (스냅샷 ch/chs 와 같은 형식 · 상태 확인/디버그용)
            "chat": [[c["i"], c["s"], c["n"], c["c"], c["m"], c["t"]] for c in GAME.chat[-20:]],
            "chat_seq": GAME.chat_seq,
        })


@app.route("/api/leaderboard")
def api_leaderboard():
    pump()
    with GAME.lock:
        return jsonify({"t": "lb", "lb": GAME.leaderboard(10), "ann": GAME.ann[-8:]})


@app.route("/api/solo/save", methods=["POST"])
def api_solo_save():
    """개인 세이브 백업 (원본은 클라이언트 localStorage)."""
    data = request.get_json(silent=True) or {}
    norm = sim.normalize_save(data.get("save"))
    if not norm:
        return jsonify({"ok": False, "err": "세이브 형식이 올바르지 않습니다"}), 400
    token = str(data.get("token", ""))[:40]
    with GAME.lock:
        s = GAME.session_of(token) if token else None
        if s:
            s.best_stage = max(s.best_stage, norm["best"])
            GAME.board.upsert(s.token, s.nick, norm["best"], norm["stage"], norm["kills"])
    return jsonify({"ok": True, "save": norm})


@app.route("/api/solo/restore", methods=["POST"])
def api_solo_restore():
    data = request.get_json(silent=True) or {}
    norm = sim.normalize_save(data.get("save"))
    if not norm:
        return jsonify({"ok": False, "err": "이어할 세이브가 없습니다"}), 400
    return jsonify({"ok": True, "save": norm})


@app.route("/api/sync", methods=["POST"])
def api_sync():
    """폴링 폴백: 명령 배열을 보내고 스냅샷을 받는다."""
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", ""))[:40]
    conn_id = "poll-" + (token or uuid.uuid4().hex)
    pump()
    with GAME.lock:
        s = GAME.session_of(token)
        if s is None:
            if "nick" not in data:
                return jsonify({"t": "s", "need": "join"})
            resume = data.get("resume") if isinstance(data.get("resume"), dict) else None
            s, _how = GAME.join(str(data.get("nick", ""))[:12], "terran",
                                0, token, resume=resume,
                                best=data.get("best", 0))
        s.conn = conn_id
        s.last_seen = time.time()
        errors = []
        for m in data.get("cmds", [])[:12]:
            try:
                err = GAME.cmd(s, m)
            except Exception as e:
                err = "명령 처리 오류: %s" % e
            if err:
                errors.append(err)
        c = GAME.conns.get(conn_id)
        if c is None:
            c = Conn(conn_id)
            GAME.conns[conn_id] = c
        c.session = s
        c.last = time.time()
        snap = GAME.snapshot(s)
    snap["err"] = errors
    return jsonify(snap)


@app.route("/api/gc")
def api_gc():
    now = time.time()
    with GAME.lock:
        for cid, c in list(GAME.conns.items()):
            if cid.startswith("poll-") and now - c.last > 20:
                GAME.conns.pop(cid, None)
    return "ok"


@sock.route("/ws")
def ws(conn):
    c = Conn(uuid.uuid4().hex[:10])
    GAME.conns[c.id] = c
    last_push = 0.0
    # 테스트용: joined 이후 WS가 조용해지는 환경(Render 프록시 등)을 재현하는 스위치
    stall = os.environ.get("SUNKEN_TEST_WS_STALL") == "1"
    c.stall = stall
    try:
        while c.alive:
            pump()
            raw = conn.receive(timeout=0.02) if (not stall or c.session is None) else None
            if raw:
                try:
                    msg = json.loads(raw)
                except Exception:
                    msg = None
                if isinstance(msg, dict):
                    try:
                        if c.session is None:
                            if msg.get("t") == "join":
                                c.push(json.dumps(_join_conn(c, msg), ensure_ascii=False))
                            else:
                                c.push(json.dumps({"t": "needjoin"}))
                        else:
                            if msg.get("t") == "ping":
                                c.push(json.dumps({"t": "pong"}))
                            elif msg.get("t") == "leave":
                                c.session = None
                                c.push(json.dumps({"t": "left"}))
                            else:
                                err = GAME.cmd(c.session, msg)
                                if err:
                                    c.push(json.dumps({"t": "err", "m": err}, ensure_ascii=False))
                    except Exception as e:
                        traceback.print_exc()
                        c.push(json.dumps({"t": "err", "m": "명령 오류: %s" % e}, ensure_ascii=False))
            # 이 연결의 스냅샷을 직접 밀어준다 (broadcast_loop 스레드에 의존하지 않음)
            if c.session is not None and not stall:
                now = time.time()
                if now - last_push >= 1.0 / SNAPSHOT_HZ:
                    last_push = now
                    try:
                        snap = json.dumps(GAME.snapshot(c.session), separators=(",", ":"), ensure_ascii=False)
                        c.push(snap)
                    except Exception:
                        traceback.print_exc()
            drained = 0
            while drained < 16:
                try:
                    data = c.q.get_nowait()
                except queue.Empty:
                    break
                conn.send(data)
                drained += 1
    except Exception:
        pass
    finally:
        c.alive = False
        GAME.conns.pop(c.id, None)


def cleanup_loop():
    while GAME.running:
        time.sleep(10)
        now = time.time()
        with GAME.lock:
            for s in list(GAME.sessions.values()):
                if now - s.last_seen > 900:      # 15분 미접속 세션 정리
                    GAME.sessions.pop(s.id, None)
                    GAME.tokens.pop(s.token, None)
            for cid, c in list(GAME.conns.items()):
                if cid.startswith("poll-") and now - c.last > 25:
                    GAME.conns.pop(cid, None)


sim.GAME.running = True
try:
    threading.Thread(target=sim_loop, daemon=True).start()
    threading.Thread(target=broadcast_loop, daemon=True).start()
    threading.Thread(target=cleanup_loop, daemon=True).start()
except Exception:  # pragma: no cover
    traceback.print_exc()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)
