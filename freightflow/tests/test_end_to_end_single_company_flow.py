import io
import os
import tempfile
from datetime import date, timedelta

import pytest


@pytest.fixture()
def app(monkeypatch):
    dbfile = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
    dbfile.close()
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{dbfile.name}')
    monkeypatch.setenv('DEMO_MODE', 'false')
    from app import create_app
    from app.models import (
        db, User, ShipperProfile, SupplierProfile, Driver, Vehicle, Trailer,
        Booking, ShipmentIntelligence, CollectionEvidence, Invoice,
    )
    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, UPLOAD_ROOT=tempfile.mkdtemp())
    with app.app_context():
        db.drop_all(); db.create_all()
        ops_u = User(email='ops@flow.test', role='supplier', first_name='Ops', last_name='Manager'); ops_u.set_password('pass')
        cust_u = User(email='customer@flow.test', role='shipper', first_name='Customer'); cust_u.set_password('pass')
        drv_u = User(email='driver@flow.test', role='driver', first_name='Driver'); drv_u.set_password('pass')
        db.session.add_all([ops_u, cust_u, drv_u]); db.session.flush()
        supplier = SupplierProfile(user_id=ops_u.id, company_name='FreightFlow Operations', status='Active', base_city='Durban')
        shipper = ShipperProfile(user_id=cust_u.id, company_name='Flow Customer')
        db.session.add_all([supplier, shipper]); db.session.flush()
        vehicle = Vehicle(supplier_id=supplier.id, reg_number='FLOW-001', vehicle_type='Horse', payload_ton=34, cbm=120, availability='Available')
        trailer = Trailer(supplier_id=supplier.id, asset_number='TRL-SUP-001', reg_number='TRL001', trailer_type='Superlink', payload_ton=34, cbm=100, status='Available')
        driver = Driver(user_id=drv_u.id, supplier_id=supplier.id, name='Flow Driver', status='Active')
        db.session.add_all([vehicle, trailer, driver]); db.session.flush()
        booking = Booking(
            ref='FFN-FLOW-001', shipper_id=shipper.id,
            collection_address='Johannesburg, South Africa', collection_city='Johannesburg', collection_lat=-26.2041, collection_lng=28.0473,
            delivery_address='Durban, South Africa', delivery_city='Durban', delivery_lat=-29.8587, delivery_lng=31.0218,
            route='Johannesburg -> Durban', distance_km=570, route_duration_minutes=480,
            commodity='Pallets', pieces=10, total_weight_kg=4000, vehicle_type_req='Superlink',
            collection_date=date.today()+timedelta(days=2), delivery_date=date.today()+timedelta(days=3),
            quoted_value=18000, status='Awaiting Payment',
        )
        db.session.add(booking); db.session.flush()
        db.session.add(ShipmentIntelligence(booking_id=booking.id, length_m=1.2, width_m=1.0, height_m=1.5, quantity=10, volume_m3=18, volumetric_weight_kg=4500, actual_weight_kg=4000, chargeable_weight_kg=4500, recommended_trailer='Superlink', recommended_price=18000))
        db.session.add(CollectionEvidence(booking_id=booking.id, qr_token='FLOW-QR'))
        db.session.add(Invoice(booking_id=booking.id, invoice_number='INV-FLOW-001', amount=15652.17, vat_amount=2347.83, total_amount=18000, status='Unpaid', due_date=date.today()))
        db.session.commit()
    yield app
    os.unlink(dbfile.name)


def login(client, email):
    return client.post('/auth/login', data={'email': email, 'password': 'pass'}, follow_redirects=False)


def test_payment_to_assignment_to_delivery(app):
    from app.models import db, Booking, FleetAssignment, TrackingSession, CustomerPayment
    from app.services.trip_assignment import build_assignment_candidates

    customer = app.test_client(); login(customer, 'customer@flow.test')
    response = customer.post('/tms/customer/booking/FFN-FLOW-001/checkout', data={
        'payment_method': 'EFT', 'bank_reference': 'BANK-FLOW-001',
    }, follow_redirects=False)
    assert response.status_code == 302
    with app.app_context():
        booking = Booking.query.filter_by(ref='FFN-FLOW-001').one()
        assert booking.status == 'Awaiting Operations Review'
        assert booking.invoice.status == 'Paid'
        payment = CustomerPayment.query.filter_by(invoice_id=booking.invoice.id).one()
        assert payment.status == 'Verified'

    ops = app.test_client(); login(ops, 'ops@flow.test')
    with app.app_context():
        booking = Booking.query.filter_by(ref='FFN-FLOW-001').one()
        candidates = build_assignment_candidates(booking, booking.shipper.user.supplier_profile if getattr(booking.shipper.user, 'supplier_profile', None) else __import__('app.models', fromlist=['SupplierProfile']).SupplierProfile.query.first())
        assert candidates
        token = candidates[0]['token']
    response = ops.post('/tms/operations/booking/FFN-FLOW-001', data={'action':'accept_assign','candidate_token':token}, follow_redirects=False)
    assert response.status_code == 302
    with app.app_context():
        booking = Booking.query.filter_by(ref='FFN-FLOW-001').one()
        assert booking.status == 'Driver Assigned'
        assert booking.driver_id and booking.vehicle_id
        assert FleetAssignment.query.filter_by(booking_id=booking.id).first() is not None

    driver = app.test_client(); login(driver, 'driver@flow.test')
    assert driver.post('/driver/app/job/FFN-FLOW-001/start', follow_redirects=False).status_code == 302
    with app.app_context():
        assert Booking.query.filter_by(ref='FFN-FLOW-001').one().status == 'Navigating to Collection'
        assert TrackingSession.query.filter_by(status='Active').first() is not None

    collect_data = {
        'qr_token':'FLOW-QR', 'cargo_count':'10', 'cargo_condition':'Good',
        'evidence_method':'Both', 'signatory_name':'Warehouse Manager',
        'waybill_photo': (io.BytesIO(b'waybill'), 'waybill.jpg'),
        'customer_signature': (io.BytesIO(b'customer-signature'), 'customer.png'),
        'driver_signature': (io.BytesIO(b'driver-signature'), 'driver.png'),
        'loading_photo': (io.BytesIO(b'loading'), 'loading.jpg'),
    }
    assert driver.post('/driver/app/job/FFN-FLOW-001/collect', data=collect_data, content_type='multipart/form-data', follow_redirects=False).status_code == 302
    with app.app_context(): assert Booking.query.filter_by(ref='FFN-FLOW-001').one().status == 'Collected'

    assert driver.post('/driver/app/job/FFN-FLOW-001/transit', follow_redirects=False).status_code == 302
    with app.app_context(): assert Booking.query.filter_by(ref='FFN-FLOW-001').one().status == 'In Transit'

    delivery_data = {
        'pod_recipient_name':'Receiver', 'pod_note':'Received in good order',
        'delivery_lat':'-29.8587', 'delivery_lng':'31.0218',
        'pod_photo': (io.BytesIO(b'pod'), 'pod.jpg'),
        'receiver_signature': (io.BytesIO(b'receiver'), 'receiver.png'),
        'driver_signature': (io.BytesIO(b'driver'), 'driver.png'),
    }
    assert driver.post('/driver/app/job/FFN-FLOW-001/deliver', data=delivery_data, content_type='multipart/form-data', follow_redirects=False).status_code == 302
    with app.app_context():
        booking = Booking.query.filter_by(ref='FFN-FLOW-001').one()
        assert booking.status == 'Delivered'
        assert booking.delivery_evidence is not None
        session = TrackingSession.query.filter_by(booking_id=booking.id).first()
        assert session.status == 'Completed'
        assert session.stage == 'Delivered'
        assignment = FleetAssignment.query.filter_by(booking_id=booking.id).first()
        assert assignment.chain_status == 'Completed'
        assert booking.vehicle.availability == 'Available'
        if assignment.trailer:
            assert assignment.trailer.status == 'Available'

    customer = app.test_client(); login(customer, 'customer@flow.test')
    assert customer.get('/customer/tracking/FFN-FLOW-001', follow_redirects=True).status_code == 200
    documents = customer.get('/customer/documents', follow_redirects=True)
    assert documents.status_code == 200
    assert b'FFN-FLOW-001' in documents.data

def test_reserved_return_trip_activates_after_delivery(app):
    from app.models import db, Booking, FleetAssignment, SupplierProfile, Driver, Vehicle, Trailer, ShipperProfile
    from app.services.single_company_workflow import finalize_delivery
    with app.app_context():
        supplier=SupplierProfile.query.first(); shipper=ShipperProfile.query.first(); driver=Driver.query.first(); vehicle=Vehicle.query.first(); trailer=Trailer.query.first()
        source=Booking(ref='FFN-SOURCE-001',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Durban',delivery_city='Johannesburg',status='Delivered')
        nxt=Booking(ref='FFN-RETURN-001',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Johannesburg',delivery_city='Durban',status='Driver Assigned')
        db.session.add_all([source,nxt]); db.session.flush()
        a1=FleetAssignment(supplier_id=supplier.id,booking_id=source.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,next_booking_id=nxt.id,return_load_status='Required',chain_status='Active',sequence_number=1)
        a2=FleetAssignment(supplier_id=supplier.id,booking_id=nxt.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,origin_city='Johannesburg',destination_city='Durban',previous_assignment_id=a1.id,sequence_number=2,is_return_trip=True,chain_status='Reserved')
        db.session.add_all([a1,a2]); db.session.flush()
        activated=finalize_delivery(source,driver,'Test')
        db.session.commit()
        assert activated.id == nxt.id
        assert nxt.status == 'Driver Assigned'
        assert a1.return_load_status == 'Secured'
        assert a1.chain_status == 'Completed'
        assert a2.chain_status == 'Active'
        assert vehicle.availability == 'Reserved'
        assert trailer.status == 'Reserved'
