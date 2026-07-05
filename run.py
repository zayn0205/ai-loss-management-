from app import create_app, socketio

app = create_app()

if __name__ == '__main__':
    socketio.run(app, debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 10000, async_mode='threading')), allow_unsafe_werkzeug=True)
