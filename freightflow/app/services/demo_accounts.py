"""Create/repair the built-in demo accounts without deleting existing demo data."""
from datetime import date, timedelta

from app.models import (
    db, User, ShipperProfile, SupplierProfile, AdminProfile, AdminAccount,
    Driver, Vehicle, Trailer, Booking, CollectionEvidence, FleetAssignment
)


def _ensure_user(email: str, password: str, role: str, first_name: str, last_name: str) -> User:
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(
            email=email,
            role=role,
            first_name=first_name,
            last_name=last_name,
            is_active=True,
            is_verified=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
    else:
        user.role = role
        user.first_name = user.first_name or first_name
        user.last_name = user.last_name or last_name
        user.is_active = True
        user.is_verified = True

    # Always repair the documented demo password for existing copied databases.
    if user.password_hash and not user.check_password(password):
        user.set_password(password)
    db.session.flush()
    return user


def _ensure_operator(email: str, department: str, first_name: str, last_name: str) -> User:
    user = _ensure_user(email, "operator123", "admin", first_name, last_name)
    if user.admin_profile is None:
        db.session.add(AdminProfile(user_id=user.id, department=department.title(), access_level="Standard"))
    account = user.admin_account
    if account is None:
        db.session.add(AdminAccount(user_id=user.id, department=department, is_active=True))
    else:
        account.department = department
        account.is_active = True
    db.session.flush()
    return user




def _ensure_all_driver_portal_accounts(supplier: SupplierProfile) -> list[tuple[Driver, User]]:
    """Create or repair one email/password portal account per driver.

    Demo accounts use the deterministic address driver<ID>@movement.com and the
    shared documented password driver123. Existing linked accounts are retained
    when possible, but their role/password/profile link are repaired.
    """
    repaired = []
    for driver in Driver.query.filter_by(supplier_id=supplier.id).order_by(Driver.id).all():
        target_email = f"driver{driver.id}@movement.com"
        user = driver.user
        if user is None:
            user = User.query.filter_by(email=target_email).first()
            if user is not None and user.driver_profile not in (None, driver):
                target_email = f"driver{driver.id}.{supplier.id}@movement.com"
                user = User.query.filter_by(email=target_email).first()
            if user is None:
                parts = (driver.name or f"Driver {driver.id}").split()
                user = _ensure_user(
                    target_email, "driver123", "driver",
                    parts[0], " ".join(parts[1:]) or "Driver"
                )
            driver.user_id = user.id
        else:
            user.role = "driver"
            user.is_active = True
            user.is_verified = True
            if not user.check_password("driver123"):
                user.set_password("driver123")
            # Normalize demo-generated addresses while preserving a genuine
            # custom address entered by an operator.
            if user.email.startswith(("supplier1.driver", "driver")):
                conflict = User.query.filter(User.email == target_email, User.id != user.id).first()
                if conflict is None:
                    user.email = target_email
        driver.pin = driver.pin or "1234"
        repaired.append((driver, user))
    db.session.flush()
    return repaired


def ensure_demo_accounts() -> None:
    """Ensure all credentials printed on the login page are usable.

    This is additive and idempotent: it never drops tables or deletes customer
    data. It also repairs incomplete profiles left by older ZIP builds.
    """
    try:
        admin = _ensure_user(
            "admin@movement.com", "admin1234", "admin", "Company", "Administrator"
        )
        if admin.admin_profile is None:
            db.session.add(AdminProfile(
                user_id=admin.id,
                department="Management",
                access_level="Super",
            ))

        customer = _ensure_user(
            "shipper1@movement.com", "shipper123", "shipper", "Demo", "Customer"
        )
        if customer.shipper_profile is None:
            customer_profile = ShipperProfile(
                user_id=customer.id,
                account_type="Business",
                company_name="Ubuntu Manufacturing",
                vat_number="4123456789",
                industry="Manufacturing",
                address="1 Demo Park",
                city="Durban",
                province="KwaZulu-Natal",
                finance_contact_name="Demo Customer",
                finance_contact_email=customer.email,
                credit_limit=250000,
                credit_used=45000,
            )
            db.session.add(customer_profile)
            db.session.flush()

        operations = _ensure_user(
            "supplier1@movement.com", "supplier123", "supplier", "Operations", "Manager"
        )
        supplier = operations.supplier_profile
        if supplier is None:
            supplier = SupplierProfile(
                user_id=operations.id,
                company_name="FreightFlow Logistics",
                reg_number="2026/123456/07",
                vat_number="4987654321",
                base_city="Durban",
                operating_region="South Africa",
                status="Active",
                score=4.8,
                bank_name="First National Bank",
                bank_account="62123456789",
                bank_branch="250655",
                account_holder="FreightFlow Logistics",
                acceptance_rate=98.0,
            )
            db.session.add(supplier)
            db.session.flush()
        else:
            supplier.status = "Active"

        _ensure_operator("dispatcher@movement.com", "dispatch", "Demo", "Dispatcher")
        _ensure_operator("fleet.manager@movement.com", "fleet", "Demo", "Fleet Manager")
        _ensure_operator("maintenance@movement.com", "maintenance", "Demo", "Maintenance")
        _ensure_operator("credit@movement.com", "credit", "Demo", "Credit Controller")
        _ensure_operator("management@movement.com", "management", "Demo", "Management")

        driver_user = _ensure_user(
            "driver1@movement.com", "driver123", "driver", "Thabo", "Maseko"
        )
        driver = (Driver.query.filter_by(user_id=driver_user.id).first()
                  or Driver.query.filter_by(id_number="9001015009087").first())
        if driver is None:
            driver = Driver(
                user_id=driver_user.id,
                supplier_id=supplier.id,
                name="Thabo Maseko",
                id_number="9001015009087",
                license_code="EC",
                license_expiry=date.today() + timedelta(days=365),
                pdp_expiry=date.today() + timedelta(days=300),
                phone="+27 82 555 0101",
                pin="1234",
                status="Active",
                vetting_status="Vetted",
                criminal_clearance_status="Cleared",
                rating=4.8,
            )
            db.session.add(driver)
        else:
            driver.user_id = driver_user.id
            driver.supplier_id = supplier.id
            driver.status = "Active"

        db.session.flush()
        customer_profile = ShipperProfile.query.filter_by(user_id=customer.id).first()
        driver = Driver.query.filter_by(user_id=driver_user.id).first()
        vehicle = Vehicle.query.filter_by(reg_number="ND 123-456").first()
        if vehicle is None:
            vehicle = Vehicle(supplier_id=supplier.id, reg_number="ND 123-456", vehicle_type="Horse", payload_ton=34, cbm=120, year=2023, availability="On Trip")
            db.session.add(vehicle); db.session.flush()
        if driver.assigned_vehicle_id is None:
            driver.assigned_vehicle_id = vehicle.id

        # Phase 1 assignment baseline: guarantee at least one genuinely usable
        # driver + horse + Superlink combination for a newly paid demo booking.
        reserve_user = _ensure_user(
            "driver2@movement.com", "driver123", "driver", "Sipho", "Dlamini"
        )
        reserve_driver = (Driver.query.filter_by(user_id=reserve_user.id).first()
                          or Driver.query.filter_by(id_number="9102025009088").first())
        if reserve_driver is None:
            reserve_driver = Driver(
                user_id=reserve_user.id, supplier_id=supplier.id, name="Sipho Dlamini",
                id_number="9102025009088", license_code="EC",
                license_expiry=date.today() + timedelta(days=500),
                pdp_expiry=date.today() + timedelta(days=420), phone="+27 82 555 0102",
                pin="1234", status="Available", vetting_status="Vetted",
                criminal_clearance_status="Cleared", rating=4.7,
            )
            db.session.add(reserve_driver)
        else:
            reserve_driver.user_id = reserve_user.id
            reserve_driver.supplier_id = supplier.id
            reserve_driver.status = "Available"
            reserve_driver.vetting_status = "Vetted"
            reserve_driver.license_expiry = reserve_driver.license_expiry or date.today() + timedelta(days=500)
            reserve_driver.pdp_expiry = reserve_driver.pdp_expiry or date.today() + timedelta(days=420)

        reserve_vehicle = Vehicle.query.filter_by(reg_number="ND 456-789").first()
        if reserve_vehicle is None:
            reserve_vehicle = Vehicle(
                supplier_id=supplier.id, reg_number="ND 456-789", vehicle_type="Horse",
                payload_ton=36, cbm=0, year=2024,
                roadworthy_expiry=date.today() + timedelta(days=360), availability="Available",
            )
            db.session.add(reserve_vehicle)
        else:
            reserve_vehicle.supplier_id = supplier.id
            reserve_vehicle.availability = "Available"
            reserve_vehicle.roadworthy_expiry = reserve_vehicle.roadworthy_expiry or date.today() + timedelta(days=360)

        reserve_trailer = Trailer.query.filter_by(supplier_id=supplier.id, asset_number="TRL-SUP-001").first()
        if reserve_trailer is None:
            reserve_trailer = Trailer(
                supplier_id=supplier.id, asset_number="TRL-SUP-001", reg_number="ND 987-654",
                trailer_type="Superlink", payload_ton=34, cbm=110, status="Available",
                current_city=supplier.base_city or "Durban",
                roadworthy_expiry=date.today() + timedelta(days=330),
                licence_expiry=date.today() + timedelta(days=330),
                next_service_date=date.today() + timedelta(days=90),
            )
            db.session.add(reserve_trailer)
        else:
            reserve_trailer.status = "Available"
            reserve_trailer.roadworthy_expiry = reserve_trailer.roadworthy_expiry or date.today() + timedelta(days=330)

        booking = Booking.query.filter_by(ref="FFN-2026-DEMO").first()
        if booking is None:
            booking = Booking(
                ref="FFN-2026-DEMO", shipper_id=customer_profile.id, supplier_id=supplier.id,
                driver_id=driver.id, vehicle_id=vehicle.id, collection_address="1 Demo Park",
                collection_city="Durban", delivery_address="20 Main Road", delivery_city="Johannesburg",
                route="Durban → Johannesburg", distance_km=588, commodity="Pallets", pieces=18,
                weight_per_item_kg=800, total_weight_kg=14400, vehicle_type_req="Superlink",
                collection_contact="Demo Warehouse", collection_phone="0315550100",
                delivery_contact="Demo Receiver", delivery_phone="0115550100",
                quoted_value=24560, status="Driver Assigned", collection_date=date.today(),
                delivery_date=date.today()+timedelta(days=1), collection_lat=-29.8587, collection_lng=31.0218,
                delivery_lat=-26.2041, delivery_lng=28.0473,
            )
            db.session.add(booking); db.session.flush()
            db.session.add(CollectionEvidence(booking_id=booking.id, qr_token="FFN-DEMO-QR-001"))

        _ensure_all_driver_portal_accounts(supplier)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
