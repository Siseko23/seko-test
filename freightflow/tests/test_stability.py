import io, os, tempfile
import pytest

@pytest.fixture()
def app(monkeypatch):
    dbfile=tempfile.NamedTemporaryFile(suffix='.db',delete=False); dbfile.close()
    monkeypatch.setenv('DATABASE_URL',f'sqlite:///{dbfile.name}')
    monkeypatch.setenv('CELERY_BROKER_URL','')
    monkeypatch.setenv('CELERY_RESULT_BACKEND','')
    monkeypatch.setenv('DEMO_MODE','false')
    from app import create_app
    from app.models import db
    from app.services.demo_accounts import ensure_demo_accounts
    app=create_app('development'); app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context(): db.drop_all(); db.create_all(); ensure_demo_accounts()
    yield app
    os.unlink(dbfile.name)

def login(c,email,pw):
    return c.post('/auth/login',data={'email':email,'password':pw},follow_redirects=False)

def test_public_and_demo_security(app):
    c=app.test_client()
    assert c.get('/').status_code==200
    assert c.get('/auth/login').status_code==200
    assert c.get('/auth/demo/admin').status_code==302
    with c.session_transaction() as s:
        flashes=s.get('_flashes',[])
        assert any('disabled' in msg.lower() for _,msg in flashes)

def test_demo_credentials_and_core_routes(app):
    cases=[
      ('supplier1@movement.com','supplier123',['/tms/operations','/tms/operations/live-map','/supplier/capacity','/supplier/route-planner']),
      ('shipper1@movement.com','shipper123',['/tms/customer','/tms/customer/book','/tms/customer/credit']),
      ('driver1@movement.com','driver123',['/driver/app']),
      ('admin@movement.com','admin1234',['/tms/operations','/tms/finance/credit']),
    ]
    for email,pw,paths in cases:
        c=app.test_client(); assert login(c,email,pw).status_code==302
        for path in paths: assert c.get(path).status_code==200, path

def test_customer_registration_and_duplicate(app):
    c=app.test_client(); data=dict(first_name='New',last_name='Customer',email='new@example.com',password='password123',confirm_password='password123',account_type='Business',company_name='NewCo')
    r=c.post('/auth/register',data=data,follow_redirects=False); assert r.status_code==302
    c.get('/auth/logout')
    r=c.post('/auth/register',data=data,follow_redirects=True); assert b'already exists' in r.data

def test_live_tracking_api_permissions(app):
    c=app.test_client(); login(c,'shipper1@movement.com','shipper123')
    assert c.get('/tms/api/live-fleet').status_code==403
    c=app.test_client(); login(c,'supplier1@movement.com','supplier123')
    assert c.get('/tms/api/live-fleet').status_code==200

def test_simulation_bypass_disabled(app):
    c=app.test_client(); r=c.post('/api/driver/simulate-scan',json={'ref':'X','event':'collect'})
    assert r.status_code==404
