from datetime import datetime, timedelta

from app import create_app
from app.models import (
    db, User, ShipperProfile, SupplierProfile, Booking, Invoice,
    CustomerPayment, OperationsTask,
)


def _login(client, email, password):
    return client.post('/auth/login', data={'email': email, 'password': password}, follow_redirects=False)


def _make_app(tmp_path, monkeypatch):
    db_path = tmp_path / 'simplified_payment.db'
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{db_path}')
    monkeypatch.setenv('UPLOAD_ROOT', str(tmp_path / 'uploads'))
    app = create_app('default')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return app


def test_eft_releases_booking_directly_to_operations(tmp_path, monkeypatch):
    app = _make_app(tmp_path, monkeypatch)
    with app.app_context():
        db.drop_all(); db.create_all()
        customer = User(email='customer@test.local', first_name='Demo', last_name='Customer', role='shipper', is_active=True, is_verified=True)
        customer.set_password('customer123')
        operator = User(email='operations@test.local', first_name='Operations', last_name='Manager', role='supplier', is_active=True, is_verified=True)
        operator.set_password('operator123')
        db.session.add_all([customer, operator]); db.session.flush()
        shipper = ShipperProfile(user_id=customer.id, company_name='Demo Customer')
        supplier = SupplierProfile(user_id=operator.id, company_name='FreightFlow Operations', status='Active')
        db.session.add_all([shipper, supplier]); db.session.flush()
        booking = Booking(
            shipper_id=shipper.id,
            collection_address='Durban', delivery_address='Johannesburg',
            collection_city='Durban', delivery_city='Johannesburg',
            route='Durban -> Johannesburg',
            collection_date=datetime.utcnow().date()+timedelta(days=2),
            delivery_date=datetime.utcnow().date()+timedelta(days=3),
            total_weight_kg=1000, pieces=2, status='Awaiting Payment', quoted_value=10000,
        )
        booking.generate_ref(); db.session.add(booking); db.session.flush()
        invoice = Invoice(booking_id=booking.id, invoice_number='INV-DEMO-1', amount=8695.65, vat_amount=1304.35, total_amount=10000, status='Unpaid')
        db.session.add(invoice); db.session.commit(); ref=booking.ref; invoice_id=invoice.id

    customer_client = app.test_client()
    assert _login(customer_client, 'customer@test.local', 'customer123').status_code == 302
    response = customer_client.post(
        f'/tms/customer/booking/{ref}/checkout',
        data={'payment_method':'EFT', 'bank_reference':ref},
        follow_redirects=False,
    )
    assert response.status_code == 302

    with app.app_context():
        booking = Booking.query.filter_by(ref=ref).first()
        payment = CustomerPayment.query.filter_by(invoice_id=invoice_id).first()
        assert booking.status == 'Awaiting Operations Review'
        assert booking.invoice.status == 'Paid'
        assert payment.status == 'Verified'
        assert payment.proof_filename in (None, '')
        assert OperationsTask.query.filter_by(booking_id=booking.id, department='operations', status='Open').count() == 1

    operations_client = app.test_client()
    assert _login(operations_client, 'operations@test.local', 'operator123').status_code == 302
    dispatch = operations_client.get('/supplier/dispatch')
    assert dispatch.status_code == 200
    assert ref.encode() in dispatch.data
    assert b'Review &amp; Assign' in dispatch.data or b'Review & Assign' in dispatch.data


def test_approved_credit_releases_booking_directly(tmp_path, monkeypatch):
    app = _make_app(tmp_path, monkeypatch)
    with app.app_context():
        db.drop_all(); db.create_all()
        customer = User(email='credit@test.local', first_name='Credit', last_name='Customer', role='shipper', is_active=True, is_verified=True)
        customer.set_password('customer123')
        operator = User(email='ops-credit@test.local', first_name='Operations', last_name='Manager', role='supplier', is_active=True, is_verified=True)
        operator.set_password('operator123')
        db.session.add_all([customer, operator]); db.session.flush()
        shipper = ShipperProfile(user_id=customer.id, company_name='Credit Customer', credit_limit=50000, credit_used=0)
        supplier = SupplierProfile(user_id=operator.id, company_name='FreightFlow Operations', status='Active')
        db.session.add_all([shipper, supplier]); db.session.flush()
        from app.models import CreditApplication
        credit = CreditApplication(shipper_id=shipper.id, reference='CR-DEMO-1', requested_limit=50000, approved_limit=50000, status='Approved', reviewed_at=datetime.utcnow())
        db.session.add(credit)
        booking = Booking(shipper_id=shipper.id, collection_address='A', delivery_address='B', route='A -> B', collection_date=datetime.utcnow().date()+timedelta(days=1), delivery_date=datetime.utcnow().date()+timedelta(days=2), status='Awaiting Payment', total_weight_kg=100, pieces=1)
        booking.generate_ref(); db.session.add(booking); db.session.flush()
        invoice = Invoice(booking_id=booking.id, invoice_number='INV-CREDIT-1', total_amount=5000, status='Unpaid')
        db.session.add(invoice); db.session.commit(); ref=booking.ref

    client = app.test_client(); _login(client, 'credit@test.local', 'customer123')
    response = client.post(f'/tms/customer/booking/{ref}/checkout', data={'payment_method':'30 Day'}, follow_redirects=False)
    assert response.status_code == 302
    with app.app_context():
        booking = Booking.query.filter_by(ref=ref).first()
        assert booking.status == 'Awaiting Operations Review'
        assert booking.invoice.status == 'Posted to Account'
        assert booking.shipper.credit_used == 5000
