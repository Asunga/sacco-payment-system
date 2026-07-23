"""
Payment Routes
Handles payment processing, receipts, and payment history
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.models import db, Transaction, PaymentMethod, Invoice, Receipt, User
from datetime import datetime
import uuid
from sqlalchemy import desc

payments_bp = Blueprint('payments', __name__, url_prefix='/payments')


def generate_transaction_reference():
    """Generate unique transaction reference"""
    return f"TXN-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"


def generate_receipt_number():
    """Generate unique receipt number"""
    return f"RCPT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"


@payments_bp.route('/make-payment', methods=['GET', 'POST'])
@login_required
def make_payment():
    """Make a new payment"""
    
    if request.method == 'POST':
        try:
            invoice_id = request.form.get('invoice_id')
            amount = float(request.form.get('amount', 0))
            payment_method_id = int(request.form.get('payment_method_id', 0))
            
            # Validation
            if amount <= 0:
                flash('Amount must be greater than 0', 'danger')
                return render_template('payments/make_payment.html', 
                                     invoices=get_member_invoices(),
                                     payment_methods=PaymentMethod.query.filter_by(is_active=True).all())
            
            if not payment_method_id:
                flash('Please select a payment method', 'danger')
                return render_template('payments/make_payment.html',
                                     invoices=get_member_invoices(),
                                     payment_methods=PaymentMethod.query.filter_by(is_active=True).all())
            
            payment_method = PaymentMethod.query.get(payment_method_id)
            if not payment_method or not payment_method.is_active:
                flash('Invalid payment method', 'danger')
                return render_template('payments/make_payment.html',
                                     invoices=get_member_invoices(),
                                     payment_methods=PaymentMethod.query.filter_by(is_active=True).all())
            
            # Create transaction
            transaction = Transaction(
                reference=generate_transaction_reference(),
                user_id=current_user.id,
                payment_method_id=payment_method_id,
                invoice_id=invoice_id,
                amount=amount,
                status='processing',
                description=f'Payment for invoice {invoice_id}'
            )
            
            db.session.add(transaction)
            db.session.flush()
            
            # Process payment (simulated)
            transaction.status = 'completed'
            transaction.completed_at = datetime.utcnow()
            
            # Generate receipt
            receipt = Receipt(
                receipt_no=generate_receipt_number(),
                transaction_id=transaction.id,
                user_id=current_user.id,
                amount=amount,
                payment_method=payment_method.name
            )
            
            # Update invoice if provided
            if invoice_id:
                invoice = Invoice.query.get(invoice_id)
                if invoice:
                    invoice.status = 'paid'
                    invoice.updated_at = datetime.utcnow()
            
            db.session.add(receipt)
            db.session.commit()
            
            flash(f'Payment successful! Receipt: {receipt.receipt_no}', 'success')
            return redirect(url_for('payments.payment_receipt', receipt_id=receipt.id))
        
        except Exception as e:
            db.session.rollback()
            flash(f'Payment failed: {str(e)}', 'danger')
    
    invoices = get_member_invoices()
    payment_methods = PaymentMethod.query.filter_by(is_active=True).all()
    
    return render_template('payments/make_payment.html',
                         invoices=invoices,
                         payment_methods=payment_methods)


def get_member_invoices():
    """Get unpaid invoices for current member"""
    return Invoice.query.filter(
        Invoice.user_id == current_user.id,
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).order_by(desc(Invoice.due_date)).all()


@payments_bp.route('/history')
@login_required
def payment_history():
    """View payment history"""
    
    if current_user.is_member():
        transactions = Transaction.query.filter_by(
            user_id=current_user.id
        ).order_by(desc(Transaction.created_at)).paginate(page=request.args.get('page', 1, type=int), per_page=20)
    else:
        # Accountants and admins can see all transactions
        transactions = Transaction.query.order_by(
            desc(Transaction.created_at)
        ).paginate(page=request.args.get('page', 1, type=int), per_page=20)
    
    return render_template('payments/payment_history.html', transactions=transactions)


@payments_bp.route('/receipt/<receipt_id>')
@login_required
def payment_receipt(receipt_id):
    """View payment receipt"""
    
    receipt = Receipt.query.get_or_404(receipt_id)
    
    # Check access - members can only see their own receipts
    if current_user.is_member() and receipt.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard.index'))
    
    return render_template('payments/receipt.html', receipt=receipt)


@payments_bp.route('/receipt/<receipt_id>/download')
@login_required
def download_receipt(receipt_id):
    """Download receipt as PDF"""
    
    receipt = Receipt.query.get_or_404(receipt_id)
    
    # Check access
    if current_user.is_member() and receipt.user_id != current_user.id:
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard.index'))
    
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from io import BytesIO
        from flask import send_file
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        styles = getSampleStyleSheet()
        
        # Document content
        elements = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#003366'),
            spaceAfter=30,
            alignment=1
        )
        elements.append(Paragraph('SACCO Payment Receipt', title_style))
        elements.append(Spacer(1, 0.3 * inch))
        
        # Receipt details
        receipt_data = [
            ['Receipt Number:', receipt.receipt_no],
            ['Transaction ID:', receipt.transaction_id],
            ['Date:', receipt.created_at.strftime('%Y-%m-%d %H:%M:%S')],
            ['Amount:', f'${receipt.amount}'],
            ['Payment Method:', receipt.payment_method],
            ['Member:', receipt.user.full_name],
            ['Email:', receipt.user.email],
        ]
        
        table = Table(receipt_data, colWidths=[2 * inch, 4 * inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 0.5 * inch))
        
        # Footer
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.grey,
            alignment=1
        )
        elements.append(Paragraph(
            'Thank you for your payment. This receipt is valid proof of transaction.',
            footer_style
        ))
        
        doc.build(elements)
        buffer.seek(0)
        
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'{receipt.receipt_no}.pdf'
        )
    
    except Exception as e:
        flash(f'Failed to generate PDF: {str(e)}', 'danger')
        return redirect(url_for('payments.payment_receipt', receipt_id=receipt_id))


@payments_bp.route('/api/invoices/<user_id>')
@login_required
def get_user_invoices(user_id):
    """API endpoint to get user invoices (AJAX)"""
    
    # Check access
    if current_user.is_member() and current_user.id != user_id:
        return jsonify({'error': 'Access denied'}), 403
    
    invoices = Invoice.query.filter(
        Invoice.user_id == user_id,
        Invoice.status.in_(['unpaid', 'partially_paid', 'overdue'])
    ).all()
    
    data = [{
        'id': inv.id,
        'invoice_no': inv.invoice_no,
        'amount': str(inv.amount),
        'due_date': inv.due_date.strftime('%Y-%m-%d'),
        'status': inv.status
    } for inv in invoices]
    
    return jsonify(data)


@payments_bp.route('/api/record-cash-payment', methods=['POST'])
@login_required
def record_cash_payment():
    """Record cash payment (accountant only)"""
    
    if not current_user.is_accountant() and not current_user.is_admin():
        return jsonify({'error': 'Access denied'}), 403
    
    try:
        data = request.get_json()
        
        user_id = data.get('user_id')
        amount = float(data.get('amount', 0))
        invoice_id = data.get('invoice_id')
        
        if amount <= 0:
            return jsonify({'error': 'Invalid amount'}), 400
        
        # Verify user exists
        user = User.query.get_or_404(user_id)
        
        # Create transaction
        transaction = Transaction(
            reference=generate_transaction_reference(),
            user_id=user_id,
            payment_method_id=PaymentMethod.query.filter_by(code='cash').first().id,
            invoice_id=invoice_id,
            amount=amount,
            status='completed',
            completed_at=datetime.utcnow(),
            description=f'Cash payment recorded by {current_user.full_name}'
        )
        
        # Generate receipt
        receipt = Receipt(
            receipt_no=generate_receipt_number(),
            transaction_id=transaction.id,
            user_id=user_id,
            amount=amount,
            payment_method='Cash'
        )
        
        # Update invoice if provided
        if invoice_id:
            invoice = Invoice.query.get(invoice_id)
            if invoice:
                invoice.status = 'paid'
                invoice.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.add(receipt)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'receipt_no': receipt.receipt_no,
            'transaction_id': transaction.id
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
