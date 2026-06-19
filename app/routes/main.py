from flask import Blueprint, render_template
from flask_login import login_required, current_user

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return render_template('index.html')

@bp.route('/about')
def about():
    return render_template('about.html')

@bp.route('/dashboard')
@login_required
def dashboard():
    from app.models import Item, Notification, Match
    lost_count = Item.query.filter_by(user_id=current_user.id, type='lost', status='active').count()
    found_count = Item.query.filter_by(user_id=current_user.id, type='found', status='active').count()
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    recent_matches = []
    if not current_user.is_admin:
        lost_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='lost').all()]
        if lost_ids:
            recent_matches = Match.query.filter(Match.lost_item_id.in_(lost_ids)).order_by(Match.created_at.desc()).limit(5).all()
    else:
        recent_matches = Match.query.order_by(Match.created_at.desc()).limit(10).all()
    return render_template('dashboard.html', lost_count=lost_count, found_count=found_count, unread_count=unread_count, recent_matches=recent_matches)
