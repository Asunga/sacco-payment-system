"""
Reports Routes
Generates various financial and transaction reports
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from app.models import db, Transaction, Invoice, PaymentMethod, User, Report
from sqlalchemy import func, desc
from datetime import datetime, timedelta, date
import json

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')


def get_daily_revenue(start_date=None, end_date=None):
    """Get daily revenue report"""
    if not start_date:
        start_date = date.today() - timedelta(days=30)
    if not end_date:
        end_date = date.today()
    
    query = db.session.query(
        func.date(Transaction.created_at).label('date'),
        func.count(Transaction.id).label('count'),
        func.sum(Transaction.amount).label('total')
    ).filter(
        Transaction.status == 'completed',
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).group_by(func.date(Transaction.created_at)).order_by(
        func.date(Transaction.created_at).desc()
    )
    
    return query.all()


def get_monthly_revenue(year=None):
    """Get monthly revenue report"""
    if not year:
        year = date.today().year
    
    query = db.session.query(
        func.strftime('%m', Transaction.created_at).label('month'),
        func.count(Transaction.id).label('count'),
        func.sum(Transaction.amount).label('total')
    ).filter(
        Transaction.status == 'completed',
        func.strftime('%Y', Transaction.created_at) == str(year)
    ).group_by(func.strftime('%m', Transaction.created_at)).order_by(
        func.strftime('%m', Transaction.created_at).desc()
    )
    
    return query.all()


def get_payment_method_stats(start_date=None, end_date=None):
    """Get transaction statistics by payment method"""
    if not start_date:
        start_date = date.today() - timedelta(days=30)
    if not end_date:
        end_date = date.today()
    
    query = db.session.query(
        PaymentMethod.name,
        func.count(Transaction.id).label('count'),
        func.sum(Transaction.amount).label('total')
    ).join(Transaction).filter(
        Transaction.status == 'completed',
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).group_by(PaymentMethod.name)
    
    return query.all()


def get_user_payments(user_id, start_date=None, end_date=None):
    """Get all payments for a specific user"""
    if not start_date:
        start_date = date.today() - timedelta(days=365)
    if not end_date:
        end_date = date.today()
    
    query = Transaction.query.filter(
        Transaction.user_id == user_id,
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).order_by(desc(Transaction.created_at))
    
    return query.all()


def get_pending_payments():
    """Get all pending/unpaid invoices"""
    return Invoice.query.filter(
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).order_by(desc(Invoice.due_date)).all()


def get_transaction_summary(start_date=None, end_date=None):
    """Get transaction summary statistics"""
    if not start_date:
        start_date = date.today() - timedelta(days=30)
    if not end_date:
        end_date = date.today()
    
    completed = db.session.query(func.count(Transaction.id), func.sum(Transaction.amount)).filter(
        Transaction.status == 'completed',
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).first()
    
    failed = db.session.query(func.count(Transaction.id), func.sum(Transaction.amount)).filter(
        Transaction.status == 'failed',
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).first()
    
    pending = db.session.query(func.count(Transaction.id), func.sum(Transaction.amount)).filter(
        Transaction.status == 'pending',
        func.date(Transaction.created_at) >= start_date,
        func.date(Transaction.created_at) <= end_date
    ).first()
    
    return {
        'completed_count': completed[0] or 0,
        'completed_amount': float(completed[1] or 0),
        'failed_count': failed[0] or 0,
        'failed_amount': float(failed[1] or 0),
        'pending_count': pending[0] or 0,
        'pending_amount': float(pending[1] or 0),
    }


@reports_bp.route('/')
@login_required
def index():
    """Reports index"""
    if current_user.is_member():
        return render_template('reports/member_reports.html')
    else:
        return render_template('reports/admin_reports.html')


@reports_bp.route('/daily')
@login_required
def daily_revenue():
    """Daily revenue report"""
    if current_user.is_member():
        return render_template('errors/403.html'), 403
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    data = get_daily_revenue(start_date, end_date)
    
    return render_template('reports/daily_revenue.html', data=data,
                         start_date=start_date, end_date=end_date)


@reports_bp.route('/monthly')
@login_required
def monthly_revenue():
    """Monthly revenue report"""
    if current_user.is_member():
        return render_template('errors/403.html'), 403
    
    year = request.args.get('year', date.today().year, type=int)
    data = get_monthly_revenue(year)
    
    return render_template('reports/monthly_revenue.html', data=data, year=year)


@reports_bp.route('/payment-methods')
@login_required
def payment_methods():
    """Payment method statistics"""
    if current_user.is_member():
        return render_template('errors/403.html'), 403
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    data = get_payment_method_stats(start_date, end_date)
    
    return render_template('reports/payment_methods.html', data=data)


@reports_bp.route('/user-payments/<user_id>')
@login_required
def user_payments(user_id):
    """User payment history report"""
    
    # Check access
    if current_user.is_member() and current_user.id != user_id:
        return render_template('errors/403.html'), 403
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    user = User.query.get_or_404(user_id)
    data = get_user_payments(user_id, start_date, end_date)
    
    return render_template('reports/user_payments.html', user=user, data=data,
                         start_date=start_date, end_date=end_date)


@reports_bp.route('/pending-payments')
@login_required
def pending_payments():
    """Pending payments report"""
    if current_user.is_member():
        return render_template('errors/403.html'), 403
    
    data = get_pending_payments()
    
    return render_template('reports/pending_payments.html', data=data)


@reports_bp.route('/transaction-summary')
@login_required
def transaction_summary():
    """Transaction summary report"""
    if current_user.is_member():
        return render_template('errors/403.html'), 403
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    summary = get_transaction_summary(start_date, end_date)
    
    return render_template('reports/transaction_summary.html', summary=summary,
                         start_date=start_date, end_date=end_date)


@reports_bp.route('/api/daily/<start_date>/<end_date>')
@login_required
def api_daily_revenue(start_date, end_date):
    """API endpoint for daily revenue"""
    if current_user.is_member():
        return jsonify({'error': 'Access denied'}), 403
    
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    data = get_daily_revenue(start, end)
    
    return jsonify({
        'data': [{
            'date': str(d[0]),
            'count': d[1],
            'total': str(d[2])
        } for d in data]
    })
