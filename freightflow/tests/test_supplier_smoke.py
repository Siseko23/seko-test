from app.models import Booking, User


def _login_supplier(client):
    response = client.post(
        "/auth/login",
        data={"email": "supplier1@movement.com", "password": "supplier123"},
        follow_redirects=False,
    )
    assert response.status_code in (302, 303)


def test_supplier_static_pages_render(client):
    _login_supplier(client)
    paths = [
        "/supplier/",
        "/supplier/bookings",
        "/supplier/dispatch",
        "/supplier/fleet",
        "/supplier/documents",
        "/supplier/capacity",
        "/supplier/route-planner",
        "/supplier/return-loads",
        "/supplier/trailers",
        "/supplier/maintenance",
    ]
    for path in paths:
        response = client.get(path, follow_redirects=False)
        assert response.status_code < 500, f"{path} returned {response.status_code}"


def test_supplier_booking_documents_render(client, app):
    _login_supplier(client)
    with app.app_context():
        user = User.query.filter_by(email="supplier1@movement.com").first()
        assert user is not None and user.supplier_profile is not None
        booking = Booking.query.filter_by(supplier_id=user.supplier_profile.id).first()
        assert booking is not None
        ref = booking.ref
    response = client.get(f"/supplier/booking/{ref}/documents", follow_redirects=False)
    assert response.status_code == 200
