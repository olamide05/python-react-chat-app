import os
import socket
import sqlite3
import time

from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit

DIST = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")

app = Flask(__name__, static_folder=None)
socketio = SocketIO(app, cors_allowed_origins="*")

DB_PATH = os.path.join(os.path.dirname(__file__), "chat.db")
HISTORY_LIMIT = 200


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                recipient TEXT,
                text TEXT NOT NULL,
                ts INTEGER NOT NULL
            )"""
        )


def save_message(msg):
    with db() as conn:
        conn.execute(
            "INSERT INTO messages (sender, recipient, text, ts) VALUES (?, ?, ?, ?)",
            (msg["from"], msg["to"], msg["text"], msg["ts"]),
        )


def history_for(username):
    """Lobby messages + private messages involving this user, oldest first."""
    with db() as conn:
        rows = conn.execute(
            """SELECT sender, recipient, text, ts FROM messages
               WHERE recipient IS NULL OR sender = ? OR recipient = ?
               ORDER BY id DESC LIMIT ?""",
            (username, username, HISTORY_LIMIT),
        ).fetchall()
    return [
        {"from": r["sender"], "to": r["recipient"], "text": r["text"], "ts": r["ts"]}
        for r in reversed(rows)
    ]


init_db()

# sid -> username
users = {}


def sid_for(username):
    for sid, name in users.items():
        if name == username:
            return sid
    return None


def broadcast_users():
    emit("users", sorted(users.values()), broadcast=True)


@socketio.on("register")
def handle_register(username):
    username = (username or "").strip()[:20]
    if not username:
        emit("register_result", {"ok": False, "error": "Username required"})
        return
    if sid_for(username) and sid_for(username) != request.sid:
        emit("register_result", {"ok": False, "error": "Username taken"})
        return
    users[request.sid] = username
    emit("register_result", {"ok": True, "username": username})
    emit("history", history_for(username))
    broadcast_users()


@socketio.on("disconnect")
def handle_disconnect():
    if users.pop(request.sid, None):
        broadcast_users()


@socketio.on("message")
def handle_message(data):
    """data = {text, to}. `to` omitted/None = lobby (everyone)."""
    sender = users.get(request.sid)
    text = (data.get("text") or "").strip()[:1000]
    if not sender or not text:
        return
    msg = {"from": sender, "text": text, "to": data.get("to") or None, "ts": int(time.time())}
    save_message(msg)
    if msg["to"]:
        target = sid_for(msg["to"])
        if target:
            emit("message", msg, to=target)
        emit("message", msg, to=request.sid)  # echo to sender
    else:
        emit("message", msg, broadcast=True)


@app.route("/api/info")
def info():
    return {"url": f"http://{lan_ip()}:{os.environ.get('PORT', 5000)}"}


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve(path):
    full = os.path.join(DIST, path)
    if path and os.path.isfile(full):
        return send_from_directory(DIST, path)
    if os.path.isfile(os.path.join(DIST, "index.html")):
        return send_from_directory(DIST, "index.html")
    return "Frontend not built. Run: cd frontend && npm install && npm run build", 404


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packets sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\nOpen on any device on the same Wi-Fi/hotspot: http://{lan_ip()}:{port}\n")
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)
