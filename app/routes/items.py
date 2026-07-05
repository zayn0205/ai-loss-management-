from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
from datetime import datetime, timedelta
from app import db
from app.models import Item, Match, Notification, User, Setting, Message
from app.forms import LostItemForm, FoundItemForm
from app.utils import extract_embedding, cosine_similarity, structural_similarity_image, allowed_file
import random
import qrcode
from io import BytesIO
import base64

bp = Blueprint('items', __name__, url_prefix='/items')

def save_image(file):
    filename = secure_filename(f"{datetime.now().timestamp()}_{file.filename}")
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    return filename

def find_matches(new_item):
    matches = []
    print(f"\nFinding matches for {new_item.type} item: {new_item.title} (ID {new_item.id})")
    threshold = float(Setting.get('similarity_threshold', 0.50))

    if new_item.type == 'lost':
        candidates = Item.query.filter_by(type='found', status='active').all()
    else:
        candidates = Item.query.filter_by(type='lost', status='active').all()

    for cand in candidates:
        if not cand.embedding or not new_item.embedding:
            continue
        hash_sim = cosine_similarity(new_item.get_embedding(), cand.get_embedding())
        new_img = os.path.join(current_app.config['UPLOAD_FOLDER'], new_item.image_filename)
        cand_img = os.path.join(current_app.config['UPLOAD_FOLDER'], cand.image_filename)
        ssim_score = structural_similarity_image(new_img, cand_img)
        final_sim = (hash_sim * 0.7 + ssim_score * 0.3)

        if final_sim >= threshold:
            if new_item.type == 'lost':
                lost_id, found_id = new_item.id, cand.id
                lost_item, found_item = new_item, cand
            else:
                lost_id, found_id = cand.id, new_item.id
                lost_item, found_item = cand, new_item

            existing = Match.query.filter_by(lost_item_id=lost_id, found_item_id=found_id).first()
            if not existing:
                status = 'accepted' if final_sim >= 0.75 else 'pending'
                match = Match(lost_item_id=lost_id, found_item_id=found_id, similarity_score=final_sim, status=status)
                db.session.add(match)
                matches.append(match)
                lost_owner_id = lost_item.user_id
                notif_msg = f"Potential match! Your '{lost_item.title}' ↔ '{found_item.title}' ({final_sim*100:.1f}% match)"
                if status == 'accepted':
                    notif_msg += f" ✅ Auto-approved! Contact finder: {found_item.contact_info}. Pickup at: {found_item.pickup_location}"
                notif = Notification(user_id=lost_owner_id, match_id=match.id, message=notif_msg)
                db.session.add(notif)
                if status == 'accepted':
                    finder_msg = f"Your found item '{found_item.title}' has been auto-approved. Owner will contact you."
                    notif2 = Notification(user_id=found_item.user_id, match_id=match.id, message=finder_msg)
                    db.session.add(notif2)
                # Notify admin if pending
                if status == 'pending':
                    admin_user = User.query.filter_by(is_admin=True).first()
                    if admin_user:
                        notif_admin = Notification(
                            user_id=admin_user.id,
                            match_id=match.id,
                            message=f"New pending match: '{lost_item.title}' ↔ '{found_item.title}' ({final_sim*100:.1f}%) needs your approval.",
                            is_read=False
                        )
                        db.session.add(notif_admin)
            else:
                print(f"   Match already exists")
    db.session.commit()
    return matches

@bp.route('/report-lost', methods=['GET','POST'])
@login_required
def report_lost():
    form = LostItemForm()
    if form.validate_on_submit():
        try:
            filename = save_image(form.image.data)
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            embedding = extract_embedding(filepath)
            item = Item(
                user_id=current_user.id,
                type='lost',
                title=form.title.data,
                description=form.description.data,
                location=form.location.data,
                date_occurred=form.date_occurred.data,
                image_filename=filename,
                status='active'
            )
            if embedding:
                item.set_embedding(embedding)
            if form.latitude.data:
                item.latitude = form.latitude.data
            if form.longitude.data:
                item.longitude = form.longitude.data
            db.session.add(item)
            db.session.commit()
            matches = find_matches(item)
            flash(f'Lost item reported! {len(matches)} potential match(es) found.', 'success' if matches else 'info')
            return redirect(url_for('items.my_items'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    return render_template('report_lost.html', form=form)

@bp.route('/report-found', methods=['GET','POST'])
@login_required
def report_found():
    form = FoundItemForm()
    if form.validate_on_submit():
        try:
            filename = save_image(form.image.data)
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            embedding = extract_embedding(filepath)
            item = Item(
                user_id=current_user.id,
                type='found',
                title=form.title.data,
                description=form.description.data,
                location=form.location.data,
                date_occurred=form.date_occurred.data,
                image_filename=filename,
                pickup_location=form.pickup_location.data,
                contact_info=form.contact_info.data,
                instructions=form.instructions.data,
                status='active'
            )
            if embedding:
                item.set_embedding(embedding)
            if form.latitude.data:
                item.latitude = form.latitude.data
            if form.longitude.data:
                item.longitude = form.longitude.data
            db.session.add(item)
            db.session.commit()
            matches = find_matches(item)
            flash(f'Found item reported! {len(matches)} potential match(es) found.', 'success' if matches else 'info')
            return redirect(url_for('items.my_items'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    return render_template('report_found.html', form=form)

@bp.route('/my-items')
@login_required
def my_items():
    items = Item.query.filter_by(user_id=current_user.id).order_by(Item.created_at.desc()).all()
    lost_items = [i for i in items if i.type == 'lost']
    found_items = [i for i in items if i.type == 'found']
    lost_ids = [i.id for i in lost_items]
    found_ids = [i.id for i in found_items]
    matches = Match.query.filter(
        (Match.lost_item_id.in_(lost_ids)) | (Match.found_item_id.in_(found_ids))
    ).all()
    return render_template('my_items.html', lost_items=lost_items, found_items=found_items, matches=matches)

@bp.route('/matches')
@login_required
def view_matches():
    lost_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='lost').all()]
    found_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='found').all()]
    
    if lost_ids:
        # For loser: show only accepted matches (pending are hidden)
        matches = Match.query.filter(
            Match.lost_item_id.in_(lost_ids),
            Match.status == 'accepted'
        ).order_by(Match.created_at.desc()).all()
    else:
        matches = Match.query.filter(
            Match.found_item_id.in_(found_ids),
            Match.status == 'accepted'
        ).order_by(Match.created_at.desc()).all()
    
    return render_template('matches.html', matches=matches, has_more=False)

@bp.route('/notifications')
@login_required
def notifications():
    notifs = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    for n in notifs:
        if not n.is_read:
            n.is_read = True
    db.session.commit()
    return render_template('notifications.html', notifications=notifs)

@bp.route('/claim/<int:match_id>', methods=['POST'])
@login_required
def claim_match(match_id):
    match = Match.query.get_or_404(match_id)
    if current_user.id != match.lost_item.user_id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('items.view_matches'))
    if match.status != 'accepted':
        flash('Cannot claim.', 'warning')
        return redirect(url_for('items.view_matches'))
    match.status = 'resolved'
    match.resolved_at = datetime.utcnow()
    lost_item = match.lost_item
    lost_item.status = 'claimed'
    lost_item.claimed_at = datetime.utcnow()
    db.session.commit()
    finder = User.query.get(match.found_item.user_id)
    notif_finder = Notification(user_id=finder.id, match_id=match.id, message=f"Your found item '{match.found_item.title}' has been claimed by the owner.")
    notif_owner = Notification(user_id=current_user.id, match_id=match.id, message=f"You claimed '{match.lost_item.title}'. It will be archived in 24 hours.")
    db.session.add(notif_finder)
    db.session.add(notif_owner)
    db.session.commit()
    flash('Item claimed. Archiving in 24h.', 'success')
    return redirect(url_for('items.view_matches'))

@bp.route('/chat/<int:match_id>')
@login_required
def chat(match_id):
    match = Match.query.get_or_404(match_id)
    Notification.query.filter_by(user_id=current_user.id, match_id=match.id, is_read=False).update({"is_read": True})
    db.session.commit()
    if current_user.id not in [match.lost_item.user_id, match.found_item.user_id]:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.dashboard'))
    messages = Message.query.filter_by(match_id=match.id).order_by(Message.timestamp).all()
    return render_template('chat.html', match=match, messages=messages)

@bp.route('/generate-qr/<int:match_id>')
@login_required
def generate_qr(match_id):
    match = Match.query.get_or_404(match_id)
    if current_user.id not in [match.lost_item.user_id, match.found_item.user_id]:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.dashboard'))
    if not match.handover_code:
        match.handover_code = str(random.randint(100000, 999999))
        db.session.commit()
    token = f"{match_id}:{current_user.id}:{match.handover_code}"
    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return render_template('qr_code.html', qr_image=img_str, match=match, handover_code=match.handover_code)

@bp.route('/confirm-handover/<int:match_id>', methods=['GET', 'POST'])
@login_required
def confirm_handover(match_id):
    match = Match.query.get_or_404(match_id)
    if current_user.id != match.found_item.user_id:
        flash('Only the finder can confirm handover.', 'danger')
        return redirect(url_for('main.dashboard'))
    if match.status != 'accepted':
        flash('This match cannot be confirmed.', 'warning')
        return redirect(url_for('items.view_matches'))
    if request.method == 'POST':
        code = request.form.get('code')
        if code == match.handover_code:
            match.status = 'resolved'
            match.resolved_at = datetime.utcnow()
            match.lost_item.status = 'handed_over'
            match.lost_item.handed_over_at = datetime.utcnow()
            match.found_item.status = 'handed_over'
            match.found_item.handed_over_at = datetime.utcnow()
            db.session.commit()
            notif = Notification(user_id=match.lost_item.user_id, match_id=match.id, message=f"✅ Your item '{match.lost_item.title}' has been successfully retrieved by the finder!")
            db.session.add(notif)
            db.session.commit()
            flash('Handover confirmed successfully. Thank you!', 'success')
            return redirect(url_for('items.view_matches'))
        else:
            flash('Invalid handover code.', 'danger')
    return render_template('confirm_code.html', match=match)

@bp.route('/unread-count')
@login_required
def unread_count():
    count = Message.query.filter_by(receiver_id=current_user.id, is_read=False).count()
    return {'count': count}

@bp.route('/recent-matches-with-messages')
@login_required
def recent_matches_with_messages():
    lost_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='lost').all()]
    found_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='found').all()]
    matches = Match.query.filter((Match.lost_item_id.in_(lost_ids)) | (Match.found_item_id.in_(found_ids))).all()
    result = []
    for match in matches:
        other = match.found_item.user if current_user.id == match.lost_item.user_id else match.lost_item.user
        last_msg = Message.query.filter_by(match_id=match.id).order_by(Message.timestamp.desc()).first()
        result.append({'match_id': match.id, 'other_user': other.username, 'last_message': last_msg.message[:50] if last_msg else 'No messages yet'})
    return result

@bp.route('/delete-selected-notifications', methods=['POST'])
@login_required
def delete_selected_notifications():
    notif_ids = request.form.getlist('notification_ids')
    if not notif_ids:
        flash('No notifications selected.', 'warning')
        return redirect(url_for('items.notifications'))
    for nid in notif_ids:
        notif = Notification.query.get(nid)
        if notif and notif.user_id == current_user.id:
            db.session.delete(notif)
    db.session.commit()
    flash(f'Deleted {len(notif_ids)} notification(s).', 'success')
    return redirect(url_for('items.notifications'))

@bp.route('/confirm-match/<int:match_id>', methods=['POST'])
@login_required
def confirm_match(match_id):
    match = Match.query.get_or_404(match_id)
    if current_user.id != match.lost_item.user_id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('items.view_matches'))
    if match.status != 'pending':
        flash('Already processed.', 'warning')
        return redirect(url_for('items.view_matches'))
    other_pending = Match.query.filter(Match.lost_item_id == match.lost_item_id, Match.id != match.id, Match.status == 'pending').all()
    for other in other_pending:
        other.status = 'rejected'
    match.status = 'accepted'
    db.session.commit()
    notif_loser = Notification(user_id=match.lost_item.user_id, match_id=match.id, message=f"You confirmed the match for '{match.lost_item.title}'. You can now chat.")
    notif_finder = Notification(user_id=match.found_item.user_id, match_id=match.id, message=f"The owner confirmed your found item '{match.found_item.title}'. You can now chat.")
    db.session.add(notif_loser)
    db.session.add(notif_finder)
    db.session.commit()
    flash('Match confirmed! You can now chat.', 'success')
    return redirect(url_for('items.view_matches'))

@bp.route('/reject-match/<int:match_id>', methods=['POST'])
@login_required
def reject_match(match_id):
    match = Match.query.get_or_404(match_id)
    if current_user.id != match.lost_item.user_id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('items.view_matches'))
    if match.status not in ['pending', 'accepted']:
        flash('This match cannot be rejected.', 'warning')
        return redirect(url_for('items.view_matches'))
    match.status = 'rejected'
    db.session.commit()
    flash('Rejected. The next best match will be shown (if any).', 'info')
    return redirect(url_for('items.view_matches'))

@bp.route('/next-suggestion')
@login_required
def next_suggestion():
    lost_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id, type='lost').all()]
    current = Match.query.filter(Match.lost_item_id.in_(lost_ids), Match.status == 'pending').order_by(Match.similarity_score.desc()).first()
    if current:
        current.status = 'rejected'
        db.session.commit()
    return redirect(url_for('items.view_matches'))

@bp.route('/notification/view/<int:notif_id>')
@login_required
def view_notification(notif_id):
    notif = Notification.query.get_or_404(notif_id)
    if notif.user_id != current_user.id and not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.index'))
    notif.is_read = True
    db.session.commit()
    if notif.match_id:
        return redirect(url_for('items.view_matches'))
    elif "contact" in notif.message.lower():
        return redirect(url_for('contact.contact'))
    else:
        return redirect(url_for('items.notifications'))
