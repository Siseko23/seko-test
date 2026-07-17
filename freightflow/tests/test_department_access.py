"""Company accounts (supplier or admin/operator) now share a single role
with full access — the old per-department restrictions were removed."""
from app import create_app


def login(client, email, password="operator123"):
    return client.post("/auth/login", data={"email": email, "password": password}, follow_redirects=False)


def test_operator_accounts_have_full_company_access():
    app = create_app("development")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    response = login(client, "dispatcher@movement.com")
    assert response.status_code == 302
    # every former "department" area is reachable by any operator now
    assert client.get("/supplier/route-planner").status_code == 200
    assert client.get("/supplier/invoices", follow_redirects=False).status_code == 200
    assert client.get("/admin/admins", follow_redirects=False).status_code == 200


def test_fleet_operator_has_full_company_access():
    app = create_app("development")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    login(client, "fleet.manager@movement.com")
    assert client.get("/supplier/fleet").status_code == 200
    assert client.get("/supplier/drivers").status_code == 200
    assert client.get("/admin/payouts", follow_redirects=False).status_code == 200


def test_operator_login_lands_on_control_tower():
    app = create_app("development")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    response = login(client, "dispatcher@movement.com")
    assert response.headers.get("Location") == "/tms/operations"
