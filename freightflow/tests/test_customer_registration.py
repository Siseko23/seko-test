import os
import tempfile


def test_customer_self_registration(monkeypatch):
    db_file = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
    db_file.close()
    monkeypatch.setenv('DATABASE_URL', f"sqlite:///{db_file.name}")

    # Import after DATABASE_URL has been set because config is loaded at import time.
    from app import create_app
    from app.models import User, ShipperProfile

    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()

    response = client.post('/auth/register', data={
        'first_name': 'Lindiwe',
        'last_name': 'Khumalo',
        'email': 'lindiwe.customer@example.com',
        'phone': '0820000000',
        'password': 'StrongPass123',
        'confirm_password': 'StrongPass123',
        'account_type': 'Business',
        'company_name': 'Khumalo Manufacturing',
        'vat_number': '4123456789',
        'industry': 'Manufacturing',
        'address': '1 Test Road',
        'city': 'Durban',
        'province': 'KwaZulu-Natal',
        'finance_contact_name': 'Accounts Team',
        'finance_contact_email': 'accounts@example.com',
        # Attempted privilege escalation must be ignored.
        'role': 'admin',
    }, follow_redirects=False)

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/shipper/')

    with app.app_context():
        user = User.query.filter_by(email='lindiwe.customer@example.com').one()
        profile = ShipperProfile.query.filter_by(user_id=user.id).one()
        assert user.role == 'shipper'
        assert user.is_verified is True
        assert user.check_password('StrongPass123')
        assert profile.company_name == 'Khumalo Manufacturing'
        assert profile.finance_contact_email == 'accounts@example.com'

    assert client.get('/shipper/').status_code == 200
    os.unlink(db_file.name)
