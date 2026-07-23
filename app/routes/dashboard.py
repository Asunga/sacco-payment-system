"""
Dashboard Routes
Displays system dashboard and statistics
"""

from flask import Blueprint, render_template
from flask_login import login_required, current_user
from sqlalchemy import func, desc
from app.models import db, User, Transaction, Invoice, Receipt
from datetime import datetime, timedelta

dashboard_bp = Blueprint('dashboard', __name__)


def get_dashboard_stats():
    """Get dashboard statistics"""
    
    # Total statistics
    total_users = User.query.filter_by(is_active=True).count()
    total_members = User.query.filter_by(role='member', is_active=True).count()
    total_revenue = db.session.query(func.sum(Transaction.amount)).filter_by(
        status='completed'
    ).scalar() or 0
    
    # Recent transactions (last 10)
    recent_transactions = Transaction.query.filter_by(status='completed').order_by(
        desc(Transaction.created_at)
    ).limit(10).all()
    
    # Pending payments
    pending_invoices = Invoice.query.filter(
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).count()
    pending_amount = db.session.query(func.sum(Invoice.amount)).filter(
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).scalar() or 0
    
    # Today's transactions
    today = datetime.utcnow().date()
    today_transactions = Transaction.query.filter(
        func.date(Transaction.created_at) == today,
        Transaction.status == 'completed'
    ).count()
    today_revenue = db.session.query(func.sum(Transaction.amount)).filter(
        func.date(Transaction.created_at) == today,
        Transaction.status == 'completed'
    ).scalar() or 0
    
    # This month transactions
    first_day = datetime(datetime.utcnow().year, datetime.utcnow().month, 1).date()
    month_transactions = Transaction.query.filter(
        func.date(Transaction.created_at) >= first_day,
        Transaction.status == 'completed'
    ).count()
    month_revenue = db.session.query(func.sum(Transaction.amount)).filter(
        func.date(Transaction.created_at) >= first_day,
        Transaction.status == 'completed'
    ).scalar() or 0
    
    return {
        'total_users': total_users,
        'total_members': total_members,
        'total_revenue': float(total_revenue),
        'recent_transactions': recent_transactions,
        'pending_invoices': pending_invoices,
        'pending_amount': float(pending_amount),
        'today_transactions': today_transactions,
        'today_revenue': float(today_revenue),
        'month_transactions': month_transactions,
        'month_revenue': float(month_revenue),
    }


def get_member_dashboard_stats(member):
    """Get dashboard statistics for member"""
    
    # Member-specific stats
    total_paid = db.session.query(func.sum(Transaction.amount)).filter_by(
        user_id=member.id, status='completed'
    ).scalar() or 0
    
    outstanding_balance = db.session.query(func.sum(Invoice.amount)).filter(
        Invoice.user_id == member.id,
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).scalar() or 0
    
    recent_payments = Transaction.query.filter_by(
        user_id=member.id, status='completed'
    ).order_by(desc(Transaction.created_at)).limit(5).all()
    
    pending_invoices = Invoice.query.filter(
        Invoice.user_id == member.id,
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).all()
    
    return {
        'total_paid': float(total_paid),
        'outstanding_balance': float(outstanding_balance),
        'recent_payments': recent_payments,
        'pending_invoices': pending_invoices,
        'total_transactions': Transaction.query.filter_by(user_id=member.id).count()
    }


@dashboard_bp.route('/')
@login_required
def index():
    """Dashboard index"""
    
    if current_user.is_admin() or current_user.is_accountant():
        # Admin/Accountant dashboard
        stats = get_dashboard_stats()
        return render_template('dashboard/admin_dashboard.html', **stats)
    else:
        # Member dashboard
        stats = get_member_dashboard_stats(current_user)
        return render_template('dashboard/member_dashboard.html', **stats)


@dashboard_bp.route('/activity')
@login_required
def activity():
    """User activity log"""
    
    if current_user.is_member():
        transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(
            desc(Transaction.created_at)
        ).paginate(page=1, per_page=20)
    else:
        transactions = Transaction.query.order_by(
            desc(Transaction.created_at)
        ).paginate(page=1, per_page=20)
    
    return render_template('dashboard/activity.html', transactions=transactions)
