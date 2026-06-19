from app import db
from app.models import Item, Notification, User
from datetime import datetime, timedelta
from flask import current_app
import logging

def check_claimed_items():
    """Move claimed items to trashed after 24 hours."""
    with current_app.app_context():
        threshold = datetime.utcnow() - timedelta(hours=24)
        items = Item.query.filter(Item.status == 'claimed', Item.claimed_at <= threshold, Item.trashed_at == None).all()
        for item in items:
            item.status = 'trashed'
            item.trashed_at = datetime.utcnow()
            db.session.add(item)
            admin = User.query.filter_by(is_admin=True).first()
            if admin:
                notif = Notification(
                    user_id=admin.id,
                    message=f"Item '{item.title}' (ID {item.id}) has been moved to trash after 24 hours of being claimed."
                )
                db.session.add(notif)
            db.session.commit()
            logging.info(f"Item {item.id} moved to trash.")

def cleanup_trash():
    """Permanently delete items that have been in trash for more than 24 hours."""
    with current_app.app_context():
        threshold = datetime.utcnow() - timedelta(hours=24)
        items = Item.query.filter(Item.status == 'trashed', Item.trashed_at <= threshold, Item.auto_delete == True).all()
        for item in items:
            admin = User.query.filter_by(is_admin=True).first()
            if admin:
                notif = Notification(
                    user_id=admin.id,
                    message=f"Item '{item.title}' (ID {item.id}) has been permanently deleted from trash."
                )
                db.session.add(notif)
            db.session.delete(item)
            db.session.commit()
            logging.info(f"Item {item.id} permanently deleted.")

def check_unmatched_items():
    """Delete items that have never been matched after 30 days."""
    with current_app.app_context():
        days = int(Setting.get('unmatched_retention_days', 30))
        threshold = datetime.utcnow() - timedelta(days=days)
        items = Item.query.filter(Item.status == 'active', Item.created_at <= threshold).all()
        for item in items:
            # Only delete if no match exists for this item
            has_match = Match.query.filter((Match.lost_item_id == item.id) | (Match.found_item_id == item.id)).first()
            if not has_match:
                db.session.delete(item)
                db.session.commit()
                logging.info(f"Unmatched item {item.id} deleted.")

def check_handed_over_items():
    """Move handed_over items to trashed after 24 hours."""
    with current_app.app_context():
        threshold = datetime.utcnow() - timedelta(hours=24)
        items = Item.query.filter(Item.status == 'handed_over', Item.handed_over_at <= threshold, Item.trashed_at == None).all()
        for item in items:
            item.status = 'trashed'
            item.trashed_at = datetime.utcnow()
            db.session.add(item)
            admin = User.query.filter_by(is_admin=True).first()
            if admin:
                notif = Notification(
                    user_id=admin.id,
                    message=f"Handed‑over item '{item.title}' (ID {item.id}) has been moved to trash after 24 hours."
                )
                db.session.add(notif)
            db.session.commit()
            logging.info(f"Handed‑over item {item.id} moved to trash.")
