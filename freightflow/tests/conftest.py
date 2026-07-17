import pytest
from app import create_app
from app.models import db
from app.services.demo_accounts import ensure_demo_accounts

@pytest.fixture()
def app():
    app = create_app("development")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.create_all()
        ensure_demo_accounts()
    return app

@pytest.fixture()
def client(app):
    return app.test_client()
