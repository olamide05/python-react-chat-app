from flask import Flask, render_template
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
socketio = SocketIO(app)

# Handle user registration
@socketio.on('register')
def handle_register(username):
    print(f"User registered: {username}")

# Handle private messaging
@socketio.on('private_message')
def handle_private_message(msg):
    room = msg['room']
    emit('private_message', {'from': msg['from'], 'text': msg['text']}, room=room)

# Join a specific room
@socketio.on('join_room')
def handle_join_room(room):
    join_room(room)
    print(f"User joined room: {room}")

@app.route('/')
def index():
    return render_template('index.html')


if __name__ == '__main__':
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)

