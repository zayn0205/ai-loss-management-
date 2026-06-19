from flask_socketio import emit, join_room, leave_room
from app import socketio, db
from app.models import Message, Match, User, Notification
from flask_login import current_user
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@socketio.on('connect')
def handle_connect():
    if current_user.is_authenticated:
        room = f"user_{current_user.id}"
        join_room(room)
        logger.info(f'User {current_user.id} connected and joined room {room}')

@socketio.on('disconnect')
def handle_disconnect():
    logger.info('Client disconnected')

@socketio.on('join_match_room')
def handle_join_match_room(data):
    match_id = data['match_id']
    room = f"match_{match_id}"
    join_room(room)
    logger.info(f'User {current_user.id} joined room {room}')

@socketio.on('send_message')
def handle_send_message(data):
    try:
        match_id = data['match_id']
        receiver_id = data['receiver_id']
        message_text = data['message']

        sender_id = current_user.id
        sender = User.query.get(sender_id)

        # Save message
        msg = Message(
            match_id=match_id,
            sender_id=sender_id,
            receiver_id=receiver_id,
            message=message_text
        )
        db.session.add(msg)
        db.session.commit()
        logger.info(f"Message saved: {msg.id}")

        # Create a notification for the receiver (chat alert)
        notif = Notification(
            user_id=receiver_id,
            match_id=match_id,
            message=f"New message from {sender.username}: {message_text[:50]}",
            is_read=False
        )
        db.session.add(notif)
        db.session.commit()

        # Emit to the receiver's personal room (for toast)
        receiver_room = f"user_{receiver_id}"
        emit('receive_message', {
            'sender_id': sender_id,
            'sender_name': sender.username,
            'message': message_text,
            'time': datetime.now().strftime('%H:%M'),
            'match_id': match_id
        }, room=receiver_room)

        # Also emit to the match room (for chat page)
        match_room = f"match_{match_id}"
        emit('receive_message_chat', {
            'sender_id': sender_id,
            'sender_name': sender.username,
            'message': message_text,
            'time': datetime.now().strftime('%H:%M')
        }, room=match_room)

    except Exception as e:
        logger.error(f"Error sending message: {e}")
