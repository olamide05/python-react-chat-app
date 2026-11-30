import os
import socket

from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit

DIST = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")

app = Flask(__name__, static_folder=None)
socketio = SocketIO(app, cors_allowed_origins="*")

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
    msg = {"from": sender, "text": text, "to": data.get("to")}
    if msg["to"]:
        target = sid_for(msg["to"])
        if target:
            emit("message", msg, to=target)
        emit("message", msg, to=request.sid)  # echo to sender
    else:
        emit("message", msg, broadcast=True)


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
