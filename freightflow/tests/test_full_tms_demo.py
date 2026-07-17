import os
os.environ.setdefault('DATABASE_URL','sqlite:////tmp/ffn_pytest.db')
from app import create_app
from app.models import db, User, ShipperProfile, SupplierProfile, Driver, Vehicle, Booking, CollectionEvidence

def setup_module():
    app=create_app('default')
    with app.app_context():
        db.drop_all(); db.create_all()
        sup_u=User(email='ops@test.com',role='supplier',first_name='Ops'); sup_u.set_password('pass')
        cust_u=User(email='customer@test.com',role='shipper',first_name='Customer'); cust_u.set_password('pass')
        drv_u=User(email='driver@test.com',role='driver',first_name='Driver'); drv_u.set_password('pass')
        db.session.add_all([sup_u,cust_u,drv_u]); db.session.flush()
        sup=SupplierProfile(user_id=sup_u.id,company_name='FreightFlow Logistics',status='Active')
        cust=ShipperProfile(user_id=cust_u.id,company_name='Demo Customer')
        db.session.add_all([sup,cust]); db.session.flush()
        vehicle=Vehicle(supplier_id=sup.id,reg_number='TEST-001',vehicle_type='Horse',payload_ton=34,cbm=120)
        driver=Driver(user_id=drv_u.id,supplier_id=sup.id,name='Demo Driver',status='Active')
        db.session.add_all([vehicle,driver]); db.session.flush()
        b=Booking(ref='FFN-TEST-001',shipper_id=cust.id,supplier_id=sup.id,driver_id=driver.id,vehicle_id=vehicle.id,route='Durban -> Johannesburg',collection_city='Durban',delivery_city='Johannesburg',collection_address='Durban Depot',delivery_address='JHB DC',pieces=10,total_weight_kg=3000,status='Driver Assigned')
        db.session.add(b); db.session.flush(); db.session.add(CollectionEvidence(booking_id=b.id,qr_token='TEST-QR-TOKEN')); db.session.commit()

def app_client():
    app=create_app('default'); app.config.update(TESTING=True,WTF_CSRF_ENABLED=False)
    return app.test_client()

def login(c,email):
    return c.post('/auth/login',data={'email':email,'password':'pass'})

def test_operations_pages():
    c=app_client(); login(c,'ops@test.com')
    assert c.get('/tms/operations').status_code==200
    assert c.get('/tms/operations/live-map').status_code==200
    assert c.get('/tms/finance/credit').status_code==200

def test_customer_booking_calculates_weight():
    c=app_client(); login(c,'customer@test.com')
    r=c.post('/tms/customer/book',data={'collection_address':'A','collection_city':'Durban','delivery_address':'B','delivery_city':'Johannesburg','collection_contact':'A','collection_phone':'1','delivery_contact':'B','delivery_phone':'2','cargo_type':'Pallets','quantity':'10','length_cm':'120','width_cm':'100','height_cm':'150','actual_weight_kg':'3200','distance_km':'588','collection_date':'2026-07-20','delivery_date':'2026-07-21'},follow_redirects=True)
    assert r.status_code==200
    with create_app('default').app_context():
        b=Booking.query.order_by(Booking.id.desc()).first()
        assert b.intelligence.volume_m3==18
        assert b.intelligence.volumetric_weight_kg==4500
        assert b.intelligence.chargeable_weight_kg==4500

def test_driver_tracking_start_and_location():
    c=app_client(); login(c,'driver@test.com')
    assert c.get('/tms/driver/job/FFN-TEST-001').status_code==302  # legacy shim -> redirects to driver.app_job
    assert c.get('/tms/driver/job/FFN-TEST-001', follow_redirects=True).status_code==200
    assert c.post('/tms/driver/job/FFN-TEST-001/start').status_code==200
    assert c.post('/tms/driver/job/FFN-TEST-001/location',json={'lat':-29.8,'lng':31.0,'speed':60,'heading':10,'accuracy':8}).status_code==200
