from datetime import date, timedelta
from app.models import db, Driver, User, SupplierProfile
from app.services.demo_accounts import ensure_demo_accounts


def test_every_seeded_driver_has_working_portal_login(app, client):
    with app.app_context():
        ensure_demo_accounts()
        supplier = SupplierProfile.query.first()
        for index in range(30, 33):
            d = Driver(
                supplier_id=supplier.id,
                name=f"Demo Driver {index}",
                id_number=f"99123177{index:05d}",
                phone=f"08255501{index:02d}",
                license_code="EC",
                license_expiry=date.today() + timedelta(days=365),
                pdp_expiry=date.today() + timedelta(days=300),
                status="Available",
                vetting_status="Vetted",
            )
            db.session.add(d)
        db.session.commit()
        ensure_demo_accounts()
        drivers = Driver.query.filter_by(supplier_id=supplier.id).all()
        credentials = [(d.user.email, d.id) for d in drivers]
        assert all(d.user_id and d.user and d.user.role == "driver" for d in drivers)

    for email, _ in credentials:
        response = client.post('/auth/login', data={'email': email, 'password': 'driver123'}, follow_redirects=False)
        assert response.status_code in (302, 303)
        assert '/driver' in response.headers['Location'] or '/tms/driver' in response.headers['Location']
        client.get('/auth/logout')


def test_driver_login_page_displays_email(app, client):
    with app.app_context():
        ensure_demo_accounts()
    client.post('/auth/login', data={'email':'supplier1@movement.com','password':'supplier123'})
    response = client.get('/supplier/driver-logins')
    assert response.status_code == 200
    assert b'driver1@movement.com' in response.data
    assert b'driver123' in response.data
