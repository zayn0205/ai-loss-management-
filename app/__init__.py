from flask import Flask
from app.extensions import db, login_manager, socketio
import os
import app.socket_events

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'your-secret-key'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lost_found.db'
    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
    app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}
    app.config['SIMILARITY_THRESHOLD'] = 0.30

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in.'
    socketio.init_app(app, cors_allowed_origins="*")

    from app.models import User, Item, Match, Notification, Setting, Message
    from app.routes import main, auth, items, admin, contact
    from app.tasks import check_claimed_items, cleanup_trash, check_unmatched_items, check_handed_over_items

    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(items.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(contact.bp)

    with app.app_context():
        db.create_all()
        from werkzeug.security import generate_password_hash
        if not User.query.filter_by(email='admin@system.com').first():
            admin = User(
                username='Administrator',
                email='admin@system.com',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin created: admin@system.com / admin123")

    # Background scheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    import atexit
    scheduler = BackgroundScheduler()
    scheduler.add_job(func=check_claimed_items, trigger="interval", hours=1, id='check_claimed')
    scheduler.add_job(func=cleanup_trash, trigger="interval", hours=1, id='cleanup_trash')
    scheduler.add_job(func=check_unmatched_items, trigger='interval', hours=24, id='check_unmatched')
    scheduler.add_job(func=check_handed_over_items, trigger='interval', hours=1, id='check_handed_over')
    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())

    @app.context_processor
    def inject_pending_matches():
        from flask_login import current_user
        from app.models import Match
        if current_user.is_authenticated and current_user.is_admin:
            pending = Match.query.filter_by(status='pending').count()
            return dict(pending_matches_count=pending)
        return dict(pending_matches_count=0)

    return app

@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))
