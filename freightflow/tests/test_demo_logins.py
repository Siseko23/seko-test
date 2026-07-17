import pytest
from app import create_app
from app.models import db, User
from app.services.demo_accounts import ensure_demo_accounts

@pytest.fixture()
def app(tmp_path):
    app = create_app("development")
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path/'test.db'}")
    with app.app_context():
        db.drop_all(); db.create_all(); ensure_demo_accounts()
    yield app

@pytest.mark.parametrize("email,password,role", [
    ("admin@movement.com", "admin1234", "admin"),
    ("shipper1@movement.com", "shipper123", "shipper"),
    ("supplier1@movement.com", "supplier123", "supplier"),
    ("driver1@movement.com", "driver123", "driver"),
])
def test_demo_account_credentials(app, email, password, role):
    with app.app_context():
        user = User.query.filter_by(email=email).one()
        assert user.role == role
        assert user.is_active
        assert user.check_password(password)
