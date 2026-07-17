from app import create_app

def _login(client,email,password):
    return client.post('/auth/login',data={'email':email,'password':password},follow_redirects=True)

def test_customer_canonical_routes_render():
    app=create_app('development'); app.config.update(TESTING=True,WTF_CSRF_ENABLED=False)
    c=app.test_client(); _login(c,'shipper1@movement.com','shipper123')
    for path in ['/customer/dashboard','/customer/book','/customer/bookings','/customer/tracking','/customer/documents','/customer/invoices','/customer/complaints','/customer/profile']:
        assert c.get(path, follow_redirects=True).status_code==200, path

def test_operations_canonical_routes_render():
    app=create_app('development'); app.config.update(TESTING=True,WTF_CSRF_ENABLED=False)
    c=app.test_client(); _login(c,'supplier1@movement.com','supplier123')
    for path in ['/operations/control-tower','/operations/inbox','/operations/jobs','/operations/dispatch','/operations/capacity','/operations/live-fleet','/operations/route-planner','/operations/return-loads','/operations/fleet','/operations/trailers','/operations/drivers','/operations/maintenance','/operations/compliance']:
        assert c.get(path, follow_redirects=True).status_code==200, path

def test_primary_navigation_uses_canonical_paths():
    app=create_app('development'); app.config.update(TESTING=True,WTF_CSRF_ENABLED=False)
    c=app.test_client(); _login(c,'shipper1@movement.com','shipper123')
    body=c.get('/customer/dashboard').data
    assert b'/customer/bookings' in body and b'/customer/tracking' in body and b'/customer/documents' in body
