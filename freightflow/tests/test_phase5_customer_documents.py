from app import create_app


def _login(client):
    return client.post('/auth/login', data={
        'email': 'shipper1@movement.com',
        'password': 'shipper123',
    }, follow_redirects=False)


def test_documents_centre_renders_and_filters():
    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    assert _login(client).status_code == 302

    response = client.get('/shipper/documents')
    assert response.status_code == 200
    assert b'Documents Centre' in response.data
    assert b'Waybill' in response.data
    assert b'Service Pack' in response.data

    response = client.get('/shipper/documents?type=invoice&status=available')
    assert response.status_code == 200
    assert b'Documents Centre' in response.data


def test_customer_sidebar_documents_link_exists():
    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    _login(client)
    response = client.get('/tms/customer')
    assert response.status_code == 200
    assert b'/customer/documents' in response.data
