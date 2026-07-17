from app.models import Booking, User


def login_customer(client):
    return client.post('/auth/login', data={
        'email': 'shipper1@movement.com',
        'password': 'shipper123',
    }, follow_redirects=False)


def test_tracking_requires_login(client):
    response = client.get('/shipper/tracking')
    assert response.status_code in (302, 401)


def test_tracking_index_and_detail_render(client, app):
    assert login_customer(client).status_code == 302
    index = client.get('/shipper/tracking')
    assert index.status_code == 200
    assert b'Track your shipments' in index.data
    with app.app_context():
        user = User.query.filter_by(email='shipper1@movement.com').first()
        booking = user.shipper_profile.bookings.order_by(Booking.created_at.desc()).first()
        assert booking is not None
        ref = booking.ref
    detail = client.get(f'/shipper/tracking/{ref}')
    assert detail.status_code == 200
    assert ref.encode() in detail.data
    assert b'Shipment timeline' in detail.data
    api = client.get(f'/shipper/api/tracking/{ref}')
    assert api.status_code == 200
    payload = api.get_json()
    assert payload['ref'] == ref
    assert 'speed' not in payload
    assert 'heading' not in payload
    assert 'stage' in payload


def test_legacy_tracking_alias_redirects(client, app):
    login_customer(client)
    with app.app_context():
        user = User.query.filter_by(email='shipper1@movement.com').first()
        ref = user.shipper_profile.bookings.first().ref
    response = client.get(f'/shipper/booking/{ref}/track', follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['Location'].endswith(f'/shipper/tracking/{ref}')
