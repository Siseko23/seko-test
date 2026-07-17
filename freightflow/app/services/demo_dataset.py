"""Phase 10.1 presentation dataset and authentication repair.

This module is additive/idempotent. It converts the bundled multi-supplier seed
into the single-company Operations demo expected by the UI and guarantees
stable, documented login credentials for every persona.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.models import (
    db, User, ShipperProfile, SupplierProfile, AdminProfile, AdminAccount,
    Driver, Vehicle, Trailer,
)

CUSTOMERS = [
    ("shipper1@movement.com", "Ubuntu", "Retail Group", "Ubuntu Retail Group", "Retail"),
    ("shipper2@movement.com", "Cape", "Fresh Produce", "Cape Fresh Produce", "Agriculture"),
    ("shipper3@movement.com", "JHB", "Steel Materials", "JHB Steel & Materials", "Manufacturing"),
    ("shipper4@movement.com", "Ntombi", "Dlamini", "Ntombi Dlamini Trading", "Trading"),
    ("shipper5@movement.com", "Savannah", "Mining Supplies", "Savannah Mining Supplies", "Mining"),
    ("shipper6@movement.com", "Lucky", "Sithole", "Lucky Sithole Transport", "Transport"),
    ("shipper7@movement.com", "BuildMax", "Construction", "BuildMax Construction", "Construction"),
    ("shipper8@movement.com", "Mzansi", "Cold Chain", "Mzansi Cold Chain Foods", "Food & Beverage"),
    ("shipper9@movement.com", "Eastern Cape", "Auto Parts", "Eastern Cape Auto Parts", "Automotive"),
    ("shipper10@movement.com", "Highveld", "Industrial Supply", "Highveld Industrial Supply", "Industrial"),
]

OPERATORS = [
    ("ops.manager@movement.com", "operations", "Ayanda", "Mthembu"),
    ("dispatcher@movement.com", "dispatch", "Sibusiso", "Khumalo"),
    ("fleet.manager@movement.com", "fleet", "Nokuthula", "Dlamini"),
    ("maintenance@movement.com", "maintenance", "Bongani", "Cele"),
    ("compliance@movement.com", "compliance", "Priya", "Naidoo"),
    ("finance@movement.com", "finance", "Lerato", "Mokoena"),
    ("credit@movement.com", "credit", "Nomusa", "Zulu"),
    ("complaints@movement.com", "support", "Thandi", "Mkhize"),
    ("management@movement.com", "management", "Mandla", "Nkosi"),
]


def _user(email: str, password: str, role: str, first: str, last: str, shared_hash: str | None = None) -> User:
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(email=email, role=role, first_name=first, last_name=last,
                    is_active=True, is_verified=True)
        db.session.add(user)
        db.session.flush()
    user.role = role
    user.first_name = first
    user.last_name = last
    user.is_active = True
    user.is_verified = True
    if shared_hash is not None:
        user.password_hash = shared_hash
    elif not user.password_hash or not user.check_password(password):
        user.set_password(password)
    return user


def ensure_presentation_dataset() -> None:
    """Guarantee the downloadable demo is populated and all logins work."""
    company_user = _user("supplier1@movement.com", "supplier123", "supplier", "Operations", "Manager")
    company = company_user.supplier_profile
    if company is None:
        company = SupplierProfile(
            user_id=company_user.id, company_name="FreightFlow Logistics (Pty) Ltd",
            reg_number="2026/123456/07", vat_number="4987654321", base_city="Durban",
            operating_region="South Africa", status="Active", score=4.8,
        )
        db.session.add(company)
        db.session.flush()
    company.company_name = "FreightFlow Logistics (Pty) Ltd"
    company.base_city = "Durban"
    company.operating_region = "South Africa"
    company.status = "Active"

    admin = _user("admin@movement.com", "admin1234", "admin", "Company", "Administrator")
    if admin.admin_profile is None:
        db.session.add(AdminProfile(user_id=admin.id, department="Management", access_level="Super"))

    customer_seed = _user(CUSTOMERS[0][0], "shipper123", "shipper", CUSTOMERS[0][1], CUSTOMERS[0][2])
    customer_hash = customer_seed.password_hash
    for email, first, last, company_name, industry in CUSTOMERS:
        user = _user(email, "shipper123", "shipper", first, last, customer_hash)
        profile = user.shipper_profile
        if profile is None:
            profile = ShipperProfile(user_id=user.id, account_type="Business")
            db.session.add(profile)
        profile.company_name = company_name
        profile.industry = industry
        profile.city = profile.city or "Durban"
        profile.province = profile.province or "KwaZulu-Natal"
        profile.finance_contact_name = profile.finance_contact_name or f"{first} {last}"
        profile.finance_contact_email = profile.finance_contact_email or email
        if not profile.credit_limit:
            profile.credit_limit = 250000 if email.endswith("1@movement.com") else 100000

    operator_seed = _user(OPERATORS[0][0], "operator123", "admin", OPERATORS[0][2], OPERATORS[0][3])
    operator_hash = operator_seed.password_hash
    for email, department, first, last in OPERATORS:
        user = _user(email, "operator123", "admin", first, last, operator_hash)
        if user.admin_profile is None:
            db.session.add(AdminProfile(user_id=user.id, department=department.title(), access_level="Standard"))
        account = user.admin_account
        if account is None:
            account = AdminAccount(user_id=user.id, department=department, is_active=True)
            db.session.add(account)
        else:
            account.department = department
            account.is_active = True

    # The product is a single-company TMS: all seeded operational assets belong
    # to the one Operations company, while legacy supplier rows remain only for
    # database compatibility.
    Driver.query.update({Driver.supplier_id: company.id}, synchronize_session=False)
    Vehicle.query.update({Vehicle.supplier_id: company.id}, synchronize_session=False)
    Trailer.query.update({Trailer.supplier_id: company.id}, synchronize_session=False)
    db.session.flush()

    drivers = Driver.query.filter_by(supplier_id=company.id).order_by(Driver.id).all()
    driver_seed = _user("driver1@movement.com", "driver123", "driver", "Demo", "Driver")
    driver_hash = driver_seed.password_hash
    for index, driver in enumerate(drivers, start=1):
        target_email = f"driver{index}@movement.com"
        linked = driver.user
        target = User.query.filter_by(email=target_email).first()

        if target is not None and target.driver_profile not in (None, driver):
            # Free deterministic address from a legacy linkage. That old driver
            # will receive its own deterministic account later in this loop.
            target.email = f"legacy-driver-user-{target.id}@movement.invalid"
            db.session.flush()
            target = None

        if linked is None:
            linked = target
        if linked is None:
            parts = (driver.name or f"Driver {index}").split()
            linked = User(email=target_email, role="driver", first_name=parts[0],
                          last_name=" ".join(parts[1:]) or "Driver",
                          is_active=True, is_verified=True)
            linked.password_hash = driver_hash
            db.session.add(linked)
            db.session.flush()

        conflict = User.query.filter(User.email == target_email, User.id != linked.id).first()
        if conflict is not None:
            conflict.email = f"legacy-driver-user-{conflict.id}@movement.invalid"
            db.session.flush()
        linked.email = target_email
        linked.role = "driver"
        linked.is_active = True
        linked.is_verified = True
        linked.password_hash = driver_hash
        driver.user_id = linked.id
        driver.supplier_id = company.id
        driver.pin = driver.pin or "1234"
        driver.status = driver.status or "Available"
        driver.license_expiry = driver.license_expiry or date.today() + timedelta(days=365)
        driver.pdp_expiry = driver.pdp_expiry or date.today() + timedelta(days=300)

    db.session.commit()
