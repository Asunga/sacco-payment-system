"""
Main Entry Point for SACCO Payment System
Run this file to start the Flask application
"""

import os
from app import create_app, db
from app.models import User, PaymentMethod, Invoice, Transaction, Receipt

# Create Flask app
app = create_app(os.getenv('FLASK_ENV', 'development'))


@app.shell_context_processor
def make_shell_context():
    """Add models to Flask shell context"""
    return {
        'db': db,
        'User': User,
        'PaymentMethod': PaymentMethod,
        'Invoice': Invoice,
        'Transaction': Transaction,
        'Receipt': Receipt
    }


@app.before_request
def before_request():
    """Initialize database and default data on first run"""
    if not hasattr(app, '_initialized'):
        with app.app_context():
            db.create_all()
            
            # Create default payment methods if they don't exist
            if PaymentMethod.query.count() == 0:
                methods = [
                    PaymentMethod(name='Bank Transfer', code='bank_transfer', 
                                description='Direct bank transfer to SACCO account'),
                    PaymentMethod(name='Mobile Money', code='mobile_money',
                                description='Payment via mobile money service'),
                    PaymentMethod(name='Cash', code='cash',
                                description='Manual cash payment recorded by accountant')
                ]
                for method in methods:
                    db.session.add(method)
                db.session.commit()
                print("Default payment methods created")
            
            # Create default admin user if no admin exists
            if User.query.filter_by(role='admin').count() == 0:
                admin = User(
                    email='admin@sacco.local',
                    full_name='System Administrator',
                    phone='0700000000',
                    sacco_id='ADMIN001',
                    role='admin',
                    is_active=True
                )
                admin.set_password('Admin123!')
                db.session.add(admin)
                db.session.commit()
                print("Default admin user created - Email: admin@sacco.local, Password: Admin123!")
        
        app._initialized = True


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
