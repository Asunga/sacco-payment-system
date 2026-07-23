"""
Administration Routes
Handles user management, payment method configuration, and system administration
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app.models import db, User, PaymentMethod, Transaction, Invoice, AuditLog
from datetime import datetime
from sqlalchemy import desc

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    """Decorator to check if user is admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('Access denied. Administrator privileges required.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function


def log_audit(action, table_name, record_id, description):
    """Log audit trail"""
    try:
        log = AuditLog(
            user_id=current_user.id,
            action=action,
            table_name=table_name,
            record_id=record_id,
            description=description,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"Audit logging failed: {str(e)}")


@admin_bp.route('/')
@login_required
@admin_required
def index():
    """Admin dashboard"""
    
    total_users = User.query.count()
    total_members = User.query.filter_by(role='member').count()
    total_transactions = Transaction.query.count()
    pending_invoices = Invoice.query.filter(
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).count()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         total_members=total_members,
                         total_transactions=total_transactions,
                         pending_invoices=pending_invoices)


@admin_bp.route('/users')
@login_required
@admin_required
def manage_users():
    """Manage users"""
    
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    role = request.args.get('role', '')
    
    query = User.query
    
    if search:
        query = query.filter(
            (User.email.ilike(f'%{search}%')) |
            (User.full_name.ilike(f'%{search}%')) |
            (User.sacco_id.ilike(f'%{search}%'))
        )
    
    if role:
        query = query.filter_by(role=role)
    
    users = query.order_by(desc(User.created_at)).paginate(
        page=page, per_page=20
    )
    
    return render_template('admin/manage_users.html', users=users, search=search, role=role)


@admin_bp.route('/users/<user_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    """Edit user"""
    
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            user.full_name = request.form.get('full_name', user.full_name)
            user.phone = request.form.get('phone', user.phone)
            user.sacco_id = request.form.get('sacco_id', user.sacco_id)
            user.role = request.form.get('role', user.role)
            user.is_active = request.form.get('is_active') == 'on'
            user.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            log_audit('USER_UPDATE', 'users', user_id, 
                     f'Updated user: {user.full_name}')
            
            flash(f'User {user.full_name} updated successfully', 'success')
            return redirect(url_for('admin.manage_users'))
        
        except Exception as e:
            db.session.rollback()
            flash(f'Failed to update user: {str(e)}', 'danger')
    
    return render_template('admin/edit_user.html', user=user)


@admin_bp.route('/users/<user_id>/disable', methods=['POST'])
@login_required
@admin_required
def disable_user(user_id):
    """Disable user account"""
    
    user = User.query.get_or_404(user_id)
    
    try:
        user.is_active = False
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_audit('USER_DISABLE', 'users', user_id, 
                 f'Disabled user account: {user.full_name}')
        
        flash(f'User {user.full_name} has been disabled', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Failed to disable user: {str(e)}', 'danger')
    
    return redirect(url_for('admin.manage_users'))


@admin_bp.route('/users/<user_id>/enable', methods=['POST'])
@login_required
@admin_required
def enable_user(user_id):
    """Enable user account"""
    
    user = User.query.get_or_404(user_id)
    
    try:
        user.is_active = True
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_audit('USER_ENABLE', 'users', user_id,
                 f'Enabled user account: {user.full_name}')
        
        flash(f'User {user.full_name} has been enabled', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Failed to enable user: {str(e)}', 'danger')
    
    return redirect(url_for('admin.manage_users'))


@admin_bp.route('/payment-methods')
@login_required
@admin_required
def payment_methods():
    """Manage payment methods"""
    
    methods = PaymentMethod.query.order_by(PaymentMethod.name).all()
    
    return render_template('admin/payment_methods.html', methods=methods)


@admin_bp.route('/payment-methods/<method_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_payment_method(method_id):
    """Toggle payment method active status"""
    
    method = PaymentMethod.query.get_or_404(method_id)
    
    try:
        method.is_active = not method.is_active
        method.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_audit('PAYMENT_METHOD_UPDATE', 'payment_methods', str(method_id),
                 f'Toggled payment method: {method.name} - Active: {method.is_active}')
        
        flash(f'Payment method {method.name} updated', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Failed to update payment method: {str(e)}', 'danger')
    
    return redirect(url_for('admin.payment_methods'))


@admin_bp.route('/transactions')
@login_required
@admin_required
def transactions():
    """View all transactions"""
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    
    query = Transaction.query
    
    if status:
        query = query.filter_by(status=status)
    
    transactions = query.order_by(desc(Transaction.created_at)).paginate(
        page=page, per_page=20
    )
    
    return render_template('admin/transactions.html', transactions=transactions, status=status)


@admin_bp.route('/invoices')
@login_required
@admin_required
def invoices():
    """View all invoices"""
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    
    query = Invoice.query
    
    if status:
        query = query.filter_by(status=status)
    
    invoices = query.order_by(desc(Invoice.created_at)).paginate(
        page=page, per_page=20
    )
    
    return render_template('admin/invoices.html', invoices=invoices, status=status)


@admin_bp.route('/audit-logs')
@login_required
@admin_required
def audit_logs():
    """View audit logs"""
    
    page = request.args.get('page', 1, type=int)
    action = request.args.get('action', '')
    
    query = AuditLog.query
    
    if action:
        query = query.filter_by(action=action)
    
    logs = query.order_by(desc(AuditLog.created_at)).paginate(
        page=page, per_page=50
    )
    
    return render_template('admin/audit_logs.html', logs=logs, action=action)


@admin_bp.route('/api/record-cash-payment', methods=['POST'])
@login_required
def api_record_cash_payment():
    """API endpoint to record cash payment (admin/accountant only)"""
    
    if not current_user.is_admin() and not current_user.is_accountant():
        return jsonify({'error': 'Access denied'}), 403
    
    data = request.get_json()
    
    user_id = data.get('user_id')
    amount = data.get('amount')
    invoice_id = data.get('invoice_id')
    
    if not user_id or not amount:
        return jsonify({'error': 'Missing required fields'}), 400
    
    try:
        amount = float(amount)
        
        if amount <= 0:
            return jsonify({'error': 'Amount must be positive'}), 400
        
        # Check user exists
        user = User.query.get_or_404(user_id)
        
        # Generate transaction reference
        reference = f"CASH-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        # Create transaction
        transaction = Transaction(
            reference=reference,
            user_id=user_id,
            payment_method_id=PaymentMethod.query.filter_by(code='cash').first().id,
            invoice_id=invoice_id,
            amount=amount,
            status='completed',
            completed_at=datetime.utcnow(),
            description=f'Cash payment by {current_user.full_name}'
        )
        
        # Update invoice if provided
        if invoice_id:
            invoice = Invoice.query.get(invoice_id)
            if invoice:
                invoice.status = 'paid'
                invoice.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.commit()
        
        log_audit('CASH_PAYMENT_RECORDED', 'transactions', transaction.id,
                 f'Cash payment recorded for {user.full_name}: ${amount}')
        
        return jsonify({
            'success': True,
            'transaction_id': transaction.id,
            'reference': transaction.reference
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
