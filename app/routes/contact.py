from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import ContactMessage, Notification
from app.forms import ContactForm

bp = Blueprint('contact', __name__, url_prefix='/contact')

@bp.route('/', methods=['GET', 'POST'])
@login_required
def contact():
    form = ContactForm()
    pre_subject = request.args.get('subject', '')
    if pre_subject and not form.is_submitted():
        form.subject.data = pre_subject
    if form.validate_on_submit():
        msg = ContactMessage(
            user_id=current_user.id,
            subject=form.subject.data,
            message=form.message.data
        )
        db.session.add(msg)
        db.session.commit()
        flash('Your message has been sent to the admin. Thank you.', 'success')
        return redirect(url_for('main.dashboard'))
    return render_template('contact.html', form=form)

@bp.route('/unread-count')
@login_required
def unread_count():
    count = ContactMessage.query.filter_by(user_id=current_user.id, reply_from_admin=True, reply_read=False).count()
    return {'count': count}
