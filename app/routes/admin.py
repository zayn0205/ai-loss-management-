from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from app import db
from app.models import User, Item, Match, Notification, Message, ContactMessage
from datetime import datetime
import os

bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin access required.', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated

@bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_users = User.query.count()
    total_items = Item.query.count()
    lost_items = Item.query.filter_by(type='lost').count()
    found_items = Item.query.filter_by(type='found').count()
    pending_matches = Match.query.filter_by(status='pending').count()
    resolved_matches = Match.query.filter_by(status='resolved').count()
    
    # Flash pending count
    if pending_matches > 0:
        flash(f'You have {pending_matches} pending match(es) waiting for approval.', 'warning')
    
    users_data = []
    for user in User.query.all():
        lost_count = Item.query.filter_by(user_id=user.id, type='lost').count()
        found_count = Item.query.filter_by(user_id=user.id, type='found').count()
        user_lost_ids = [i.id for i in Item.query.filter_by(user_id=user.id, type='lost').all()]
        matches_count = Match.query.filter(Match.lost_item_id.in_(user_lost_ids)).count() if user_lost_ids else 0
        users_data.append({'user': user, 'lost_count': lost_count, 'found_count': found_count, 'matches_count': matches_count})
    recent_matches = Match.query.order_by(Match.created_at.desc()).limit(10).all()
    return render_template('admin_dashboard.html', total_users=total_users, total_items=total_items, lost_items=lost_items, found_items=found_items, pending_matches=pending_matches, resolved_matches=resolved_matches, users_data=users_data, recent_matches=recent_matches)

@bp.route('/items')
@login_required
@admin_required
def manage_items():
    items = Item.query.order_by(Item.created_at.desc()).all()
    return render_template('admin_items.html', items=items)

@bp.route('/item/<int:item_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_item(item_id):
    item = Item.query.get_or_404(item_id)
    matches = Match.query.filter((Match.lost_item_id == item.id) | (Match.found_item_id == item.id)).all()
    for match in matches:
        Message.query.filter_by(match_id=match.id).delete()
        Notification.query.filter_by(match_id=match.id).delete()
        db.session.delete(match)
    image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], item.image_filename)
    if os.path.exists(image_path):
        os.remove(image_path)
    db.session.delete(item)
    db.session.commit()
    flash('Item and all related data deleted.', 'success')
    return redirect(url_for('admin.manage_items'))

@bp.route('/delete-selected-items', methods=['POST'])
@login_required
@admin_required
def delete_selected_items():
    item_ids = request.form.getlist('item_ids')
    if not item_ids:
        flash('No items selected.', 'warning')
        return redirect(url_for('admin.manage_items'))
    for item_id in item_ids:
        item = Item.query.get(item_id)
        if item:
            matches = Match.query.filter((Match.lost_item_id == item.id) | (Match.found_item_id == item.id)).all()
            for match in matches:
                Message.query.filter_by(match_id=match.id).delete()
                Notification.query.filter_by(match_id=match.id).delete()
                db.session.delete(match)
            db.session.delete(item)
    db.session.commit()
    flash(f'Deleted {len(item_ids)} item(s) and related data.', 'success')
    return redirect(url_for('admin.manage_items'))

@bp.route('/matches')
@login_required
@admin_required
def manage_matches():
    matches = Match.query.order_by(Match.created_at.desc()).all()
    return render_template('admin_matches.html', matches=matches)

@bp.route('/match/<int:match_id>/update', methods=['POST'])
@login_required
@admin_required
def update_match(match_id):
    match = Match.query.get_or_404(match_id)
    status = request.form.get('status')
    notes = request.form.get('admin_notes')
    if status:
        match.status = status
        match.admin_notes = notes
        if status == 'resolved' and not match.resolved_at:
            match.resolved_at = datetime.utcnow()
            lost_owner = User.query.get(match.lost_item.user_id)
            found_owner = User.query.get(match.found_item.user_id)
            msg_lost = f"Your lost item '{match.lost_item.title}' has been resolved. Contact finder: {match.found_item.contact_info}. Pickup: {match.found_item.pickup_location}"
            msg_found = f"Match resolved! Owner of '{match.lost_item.title}' will pick up from {match.found_item.pickup_location}."
            db.session.add(Notification(user_id=lost_owner.id, match_id=match.id, message=msg_lost))
            db.session.add(Notification(user_id=found_owner.id, match_id=match.id, message=msg_found))
        db.session.commit()
        flash('Match updated.', 'success')
    return redirect(url_for('admin.manage_matches'))

@bp.route('/match/<int:match_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_match(match_id):
    match = Match.query.get_or_404(match_id)
    if match.status != 'pending':
        flash('Match already processed.', 'warning')
        return redirect(url_for('admin.manage_matches'))
    match.status = 'accepted'
    db.session.commit()
    lost_owner = User.query.get(match.lost_item.user_id)
    found_owner = User.query.get(match.found_item.user_id)
    msg_lost = f"✅ Your match for '{match.lost_item.title}' has been approved! Contact finder: {match.found_item.contact_info}. Pickup: {match.found_item.pickup_location}"
    msg_found = f"✅ Your found item '{match.found_item.title}' has been approved!"
    db.session.add(Notification(user_id=lost_owner.id, match_id=match.id, message=msg_lost))
    db.session.add(Notification(user_id=found_owner.id, match_id=match.id, message=msg_found))
    db.session.commit()
    flash('Match approved and both parties notified.', 'success')
    return redirect(url_for('admin.manage_matches'))

@bp.route('/match/<int:match_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_match(match_id):
    match = Match.query.get_or_404(match_id)
    match.status = 'rejected'
    db.session.commit()
    lost_owner = User.query.get(match.lost_item.user_id)
    msg = f"Your match for '{match.lost_item.title}' was not approved."
    db.session.add(Notification(user_id=lost_owner.id, match_id=match.id, message=msg))
    db.session.commit()
    flash('Match rejected.', 'info')
    return redirect(url_for('admin.manage_matches'))

@bp.route('/approve-all-high-confidence')
@login_required
@admin_required
def approve_all_high_confidence():
    matches = Match.query.filter(Match.status == 'pending', Match.similarity_score >= 0.75).all()
    count = 0
    for match in matches:
        match.status = 'accepted'
        lost_owner = User.query.get(match.lost_item.user_id)
        found_owner = User.query.get(match.found_item.user_id)
        msg_lost = f"✅ Your match for '{match.lost_item.title}' has been auto-approved (high confidence). Contact finder: {match.found_item.contact_info}"
        msg_found = f"✅ Your found item '{match.found_item.title}' has been approved."
        db.session.add(Notification(user_id=lost_owner.id, match_id=match.id, message=msg_lost))
        db.session.add(Notification(user_id=found_owner.id, match_id=match.id, message=msg_found))
        count += 1
    db.session.commit()
    flash(f'Approved {count} high-confidence matches (≥75%) and notified both parties.', 'success')
    return redirect(url_for('admin.manage_matches'))

@bp.route('/users')
@login_required
@admin_required
def manage_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@bp.route('/user/<int:user_id>')
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    lost_items = Item.query.filter_by(user_id=user.id, type='lost').order_by(Item.created_at.desc()).all()
    found_items = Item.query.filter_by(user_id=user.id, type='found').order_by(Item.created_at.desc()).all()
    user_lost_ids = [i.id for i in lost_items]
    if user_lost_ids:
        matches = Match.query.filter(Match.lost_item_id.in_(user_lost_ids)).order_by(Match.created_at.desc()).all()
    else:
        matches = []
    return render_template('admin_user_detail.html', user=user, lost_items=lost_items, found_items=found_items, matches=matches)

@bp.route('/force-match')
@login_required
@admin_required
def force_match():
    from app.routes.items import find_matches
    lost_items = Item.query.filter_by(type='lost', status='active').all()
    created = 0
    for lost in lost_items:
        matches = find_matches(lost)
        created += len(matches)
    flash(f'Forced matching complete. {created} new matches created.', 'success')
    return redirect(url_for('admin.dashboard'))

@bp.route('/delete-selected-matches', methods=['POST'])
@login_required
@admin_required
def delete_selected_matches():
    match_ids = request.form.getlist('match_ids')
    if not match_ids:
        flash('No matches selected.', 'warning')
        return redirect(url_for('admin.manage_matches'))
    for match_id in match_ids:
        match = Match.query.get(match_id)
        if match:
            Message.query.filter_by(match_id=match.id).delete()
            Notification.query.filter_by(match_id=match.id).delete()
            db.session.delete(match)
    db.session.commit()
    flash(f'Deleted {len(match_ids)} match(es).', 'success')
    return redirect(url_for('admin.manage_matches'))

@bp.route('/notifications')
@login_required
@admin_required
def manage_notifications():
    notifications = Notification.query.order_by(Notification.created_at.desc()).all()
    return render_template('admin_notifications.html', notifications=notifications)

@bp.route('/delete-selected-notifications', methods=['POST'])
@login_required
@admin_required
def delete_selected_notifications():
    notif_ids = request.form.getlist('notification_ids')
    if not notif_ids:
        flash('No notifications selected.', 'warning')
        return redirect(url_for('admin.manage_notifications'))
    for nid in notif_ids:
        notif = Notification.query.get(nid)
        if notif:
            db.session.delete(notif)
    db.session.commit()
    flash(f'Deleted {len(notif_ids)} notification(s).', 'success')
    return redirect(url_for('admin.manage_notifications'))

@bp.route('/map')
@login_required
@admin_required
def map_view():
    return render_template('admin_map.html')

@bp.route('/map-data')
@login_required
@admin_required
def map_data():
    items = Item.query.filter(Item.latitude.isnot(None), Item.longitude.isnot(None)).all()
    features = []
    for item in items:
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [item.longitude, item.latitude]},
            'properties': {
                'title': item.title,
                'type': item.type,
                'description': item.description[:100],
                'status': item.status,
                'user': item.user.username,
                'id': item.id,
                'user_id': item.user_id
            }
        })
    return {'type': 'FeatureCollection', 'features': features}

@bp.route('/message-user', methods=['GET', 'POST'])
@login_required
@admin_required
def message_user():
    users = User.query.all()
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        subject = request.form.get('subject')
        message = request.form.get('message')
        if user_id and subject and message:
            user = User.query.get(user_id)
            if user:
                notif = Notification(
                    user_id=user.id,
                    message=f"📨 Admin message: {subject}\n{message}\n\nTo reply, use the Contact form.",
                    is_read=False
                )
                db.session.add(notif)
                db.session.commit()
                flash(f'Message sent to {user.username}.', 'success')
            else:
                flash('User not found.', 'danger')
        else:
            flash('All fields are required.', 'danger')
        return redirect(url_for('admin.message_user'))
    return render_template('admin_message_user.html', users=users)

@bp.route('/contact-messages')
@login_required
@admin_required
def view_contact_messages():
    messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).all()
    return render_template('admin_contact_messages.html', messages=messages)

@bp.route('/contact-message/<int:msg_id>/mark-read', methods=['POST'])
@login_required
@admin_required
def mark_contact_read(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    msg.status = 'read'
    db.session.commit()
    flash('Message marked as read.', 'success')
    return redirect(url_for('admin.view_contact_messages'))

@bp.route('/contact-message/<int:msg_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_contact_message(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    db.session.delete(msg)
    db.session.commit()
    flash('Message deleted.', 'success')
    return redirect(url_for('admin.view_contact_messages'))

@bp.route('/contact-message/<int:msg_id>/reply', methods=['POST'])
@login_required
@admin_required
def reply_contact_message(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    reply_text = request.form.get('reply')
    if reply_text:
        msg.reply = reply_text
        msg.replied_at = datetime.utcnow()
        msg.reply_from_admin = True
        msg.reply_read = False
        msg.status = 'read'
        db.session.commit()
        notif = Notification(
            user_id=msg.user_id,
            message=f"Admin replied to your contact message '{msg.subject[:50]}': {reply_text[:100]}",
            is_read=False
        )
        db.session.add(notif)
        db.session.commit()
        flash('Reply sent and user notified.', 'success')
    else:
        flash('Reply cannot be empty.', 'danger')
    return redirect(url_for('admin.view_contact_messages'))
