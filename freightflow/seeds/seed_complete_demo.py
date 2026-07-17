"""Create a complete, presentation-ready FreightFlow Operations demo database.

Run from the project root:
    python seeds/seed_complete_demo.py

This first runs the original full seed, then fills every newer TMS module with
realistic, linked demo records. It intentionally resets the SQLite database.
"""
from __future__ import annotations

import os
import secrets
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from seeds.seed import seed_all
from app import create_app
from app.models import (
    db, User, ShipperProfile, SupplierProfile, Driver, Vehicle, Booking, Invoice,
    PurchaseOrder, BookingStatusEvent, DeliveryEvidence, DeliveryEvidenceFile,
    Notification, Complaint, ComplaintMessage, Trailer, FleetAssignment,
    MaintenanceRecord, ShipmentIntelligence, TrackingSession, TrackingPoint,
    CollectionEvidence, CreditApplication, CreditDocument, CustomerPayment,
    OperationsTask, PODToken, GITInsurance, AdminAccount, ComplianceDocument,
)

app = create_app("development")
UPLOAD_DIR = ROOT / "app" / "static" / "demo_evidence"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def ensure_demo_file(name: str, content: str) -> str:
    path = UPLOAD_DIR / name
    path.write_text(content, encoding="utf-8")
    return str(path.relative_to(ROOT / "app" / "static")).replace("\\", "/")


def get_user(email: str) -> User:
    user = User.query.filter_by(email=email).first()
    if not user:
        raise RuntimeError(f"Required seeded user missing: {email}")
    return user


def create_internal_operator(email: str, first: str, last: str, department: str) -> User:
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(email=email, role="admin", first_name=first, last_name=last,
                    is_active=True, is_verified=True)
        user.set_password("operator123")
        db.session.add(user)
        db.session.flush()
    acct = AdminAccount.query.filter_by(user_id=user.id).first()
    if not acct:
        db.session.add(AdminAccount(user_id=user.id, department=department))
    return user


def add_status_timeline(booking: Booking, statuses: list[tuple[str, str, int]], actor="FreightFlow Demo"):
    for status, note, hours_ago in statuses:
        db.session.add(BookingStatusEvent(
            booking_id=booking.id, status=status, note=note, actor=actor,
            created_at=datetime.utcnow() - timedelta(hours=hours_ago),
        ))


def seed_new_modules() -> None:
    with app.app_context():
        supplier = SupplierProfile.query.order_by(SupplierProfile.id).first()
        customers = ShipperProfile.query.order_by(ShipperProfile.id).all()
        bookings = Booking.query.order_by(Booking.id).all()
        drivers = Driver.query.filter_by(supplier_id=supplier.id).order_by(Driver.id).all()
        vehicles = Vehicle.query.filter_by(supplier_id=supplier.id).order_by(Vehicle.id).all()
        trailers = Trailer.query.filter_by(supplier_id=supplier.id).order_by(Trailer.id).all()
        admin = get_user("admin@movement.com")
        operations_user = get_user("supplier1@movement.com")

        # Department operators covering every internal department.
        operators = {
            "operations": create_internal_operator("ops.manager@movement.com", "Ayanda", "Mthembu", "operations"),
            "dispatch": create_internal_operator("dispatcher@movement.com", "Sibusiso", "Khumalo", "dispatch"),
            "fleet": create_internal_operator("fleet.manager@movement.com", "Nokuthula", "Dlamini", "fleet"),
            "maintenance": create_internal_operator("maintenance@movement.com", "Bongani", "Cele", "maintenance"),
            "compliance": create_internal_operator("compliance@movement.com", "Priya", "Naidoo", "compliance"),
            "finance": create_internal_operator("finance@movement.com", "Lerato", "Mokoena", "finance"),
            "credit": create_internal_operator("credit@movement.com", "Nomusa", "Zulu", "credit"),
            "support": create_internal_operator("complaints@movement.com", "Thandi", "Mkhize", "support"),
            "management": create_internal_operator("management@movement.com", "Mandla", "Nkosi", "management"),
        }
        db.session.flush()

        # Give every internal operator a populated command feed and explicit access
        # to the single company's complete fleet catalogue. Operators share the
        # first SupplierProfile through get_supplier(), so all powered units and
        # every trailer type appear in their permitted Fleet/Dispatch screens.
        operator_messages = [
            ("Fleet catalogue ready", "All powered-unit and trailer categories are available for planning and dispatch.", "success"),
            ("Capacity plan updated", "Current, six-hour and next-day fleet capacity has been recalculated.", "info"),
            ("Compliance attention", "Two fleet documents are approaching expiry and require review.", "warning"),
            ("Return-load opportunity", "A Johannesburg-area collection is available within the configured 200 km radius.", "info"),
        ]
        for department, operator in operators.items():
            for offset, (title, body, kind) in enumerate(operator_messages):
                if not Notification.query.filter_by(user_id=operator.id, title=title).first():
                    db.session.add(Notification(
                        user_id=operator.id, title=title, body=body, type=kind,
                        ref_type="system", created_at=datetime.utcnow() - timedelta(minutes=20 + offset * 45),
                        is_read=(offset == 3),
                    ))

        # Customer-specific activity feeds make the notification UI useful in demo mode.
        for customer in customers:
            customer_user = User.query.get(customer.user_id)
            if not customer_user:
                continue
            customer_notes = [
                ("Booking activity", "A recent transport request is available in your shipment history.", "info"),
                ("Document available", "A waybill or delivery document is ready to download.", "success"),
                ("Account reminder", "Review outstanding invoices and available credit from your account dashboard.", "warning"),
            ]
            for offset, (title, body, kind) in enumerate(customer_notes):
                if not Notification.query.filter_by(user_id=customer_user.id, title=title).first():
                    db.session.add(Notification(
                        user_id=customer_user.id, title=title, body=body, type=kind,
                        ref_type="system", created_at=datetime.utcnow() - timedelta(hours=offset + 1),
                        is_read=(offset == 2),
                    ))

        db.session.flush()

        # Shipment intelligence on all bookings: volume, volumetric weight, cost and price.
        for idx, booking in enumerate(bookings, start=1):
            if ShipmentIntelligence.query.filter_by(booking_id=booking.id).first():
                continue
            qty = max(booking.pieces or 1, 1)
            length = 1.2 if idx % 3 else 2.4
            width = 1.0 if idx % 2 else 1.2
            height = 1.1 + (idx % 4) * 0.15
            volume = round(length * width * height * qty, 2)
            actual = float(booking.total_weight_kg or booking.total_weight or 1000)
            volumetric = round(volume * 250, 2)
            chargeable = max(actual, volumetric)
            distance = float(booking.distance_km or 500)
            fuel = round(distance * 0.38, 1)
            tolls = round(max(250, distance * 1.75), 2)
            cost = round(fuel * 24.5 + tolls + 3200, 2)
            price = round(max(cost * 1.28, float(booking.quoted_value or 0)), 2)
            db.session.add(ShipmentIntelligence(
                booking_id=booking.id, length_m=length, width_m=width, height_m=height,
                quantity=qty, volume_m3=volume, volumetric_factor_kg_m3=250,
                volumetric_weight_kg=volumetric, actual_weight_kg=actual,
                chargeable_weight_kg=chargeable,
                recommended_trailer=booking.vehicle_type_req or "Superlink",
                estimated_fuel_l=fuel, estimated_tolls=tolls,
                estimated_cost=cost, recommended_price=price,
            ))

        # Fleet assignments and route positions for active/confirmed jobs.
        assignable = [b for b in bookings if b.status in (
            "In Transit", "Driver Assigned", "Confirmed", "Pending Dispatch", "Delivered"
        )][:12]
        for idx, booking in enumerate(assignable):
            if FleetAssignment.query.filter_by(booking_id=booking.id).first():
                continue
            vehicle = vehicles[idx % len(vehicles)]
            driver = drivers[idx % len(drivers)]
            trailer = trailers[idx % len(trailers)] if trailers else None
            depart = datetime.utcnow() - timedelta(hours=3 + idx)
            eta = datetime.utcnow() + timedelta(hours=5 + idx * 2)
            city = booking.delivery_city or "Johannesburg"
            coords = {
                "Johannesburg": (-26.2041, 28.0473), "Durban": (-29.8587, 31.0218),
                "Cape Town": (-33.9249, 18.4241), "Pretoria": (-25.7479, 28.2293),
                "Bloemfontein": (-29.0852, 26.1596), "Polokwane": (-23.9045, 29.4689),
                "Gqeberha": (-33.9608, 25.6022),
            }
            lat, lng = coords.get(city, (-26.2041, 28.0473))
            db.session.add(FleetAssignment(
                supplier_id=supplier.id, booking_id=booking.id,
                vehicle_id=vehicle.id, trailer_id=trailer.id if trailer else None,
                driver_id=driver.id, origin_city=booking.collection_city,
                destination_city=booking.delivery_city, depart_at=depart, eta_at=eta,
                available_at=eta + timedelta(hours=1), projected_city=city,
                return_load_status="Required" if idx % 3 else "Secured",
                dropoff_lat=lat, dropoff_lng=lng,
            ))
            vehicle.availability = "On Trip" if booking.status != "Delivered" else "Available"
            driver.status = "On Trip" if booking.status != "Delivered" else "Active"

        # Live tracking sessions and map trails for active jobs.
        active = [b for b in assignable if b.status in ("In Transit", "Driver Assigned")][:6]
        route_pairs = [
            ((-29.8587, 31.0218), (-26.2041, 28.0473)),
            ((-33.9249, 18.4241), (-33.9608, 25.6022)),
            ((-25.7479, 28.2293), (-29.8587, 31.0218)),
            ((-26.2041, 28.0473), (-29.0852, 26.1596)),
        ]
        for idx, booking in enumerate(active):
            assignment = FleetAssignment.query.filter_by(booking_id=booking.id).first()
            if not assignment or TrackingSession.query.filter_by(booking_id=booking.id, status="Active").first():
                continue
            start, end = route_pairs[idx % len(route_pairs)]
            progress = 0.25 + idx * 0.1
            last_lat = start[0] + (end[0] - start[0]) * progress
            last_lng = start[1] + (end[1] - start[1]) * progress
            session = TrackingSession(
                booking_id=booking.id, driver_id=assignment.driver_id, status="Active",
                stage="In Transit" if booking.status == "In Transit" else "To Collection",
                started_at=datetime.utcnow() - timedelta(hours=2 + idx),
                last_lat=last_lat, last_lng=last_lng, last_speed_kph=72 + idx,
                last_heading=315, last_accuracy_m=9, last_seen_at=datetime.utcnow(),
            )
            db.session.add(session)
            db.session.flush()
            for p in range(12):
                frac = progress * (p + 1) / 12
                db.session.add(TrackingPoint(
                    session_id=session.id,
                    lat=start[0] + (end[0] - start[0]) * frac,
                    lng=start[1] + (end[1] - start[1]) * frac,
                    speed_kph=65 + (p % 5) * 4, heading=315, accuracy_m=8 + p % 3,
                    captured_at=datetime.utcnow() - timedelta(minutes=(11 - p) * 10),
                ))

        # Collection QR, signatures/photos and POD evidence.
        evidence_bookings = bookings[:10]
        for idx, booking in enumerate(evidence_bookings):
            if not PODToken.query.filter_by(booking_id=booking.id).first():
                db.session.add(PODToken(
                    booking_id=booking.id, token=secrets.token_hex(24),
                    scanned=booking.status in ("In Transit", "Delivered"),
                    scanned_at=datetime.utcnow() - timedelta(hours=12) if booking.status in ("In Transit", "Delivered") else None,
                    scanned_by=drivers[idx % len(drivers)].name,
                ))
            if not CollectionEvidence.query.filter_by(booking_id=booking.id).first():
                digital = idx % 3 == 0
                photo = idx % 3 == 1
                method = "Both" if not digital and not photo else ("Digital Signature" if digital else "Photo")
                db.session.add(CollectionEvidence(
                    booking_id=booking.id, qr_token=secrets.token_hex(24),
                    qr_scanned_at=datetime.utcnow() - timedelta(hours=16),
                    cargo_count_confirmed=booking.pieces or 1, cargo_condition="Good",
                    evidence_method=method, customer_signatory_name="Warehouse Supervisor",
                    customer_signature_path=ensure_demo_file(f"collection_customer_sig_{booking.id}.txt", "DEMO DIGITAL CUSTOMER SIGNATURE") if method != "Photo" else None,
                    driver_signature_path=ensure_demo_file(f"collection_driver_sig_{booking.id}.txt", "DEMO DIGITAL DRIVER SIGNATURE") if method != "Photo" else None,
                    signed_waybill_photo_path=ensure_demo_file(f"signed_waybill_{booking.id}.txt", "DEMO PHOTO PLACEHOLDER: SIGNED PAPER WAYBILL") if method != "Digital Signature" else None,
                    loading_photo_path=ensure_demo_file(f"loading_photo_{booking.id}.txt", "DEMO PHOTO PLACEHOLDER: CARGO LOADED"),
                    collected_at=datetime.utcnow() - timedelta(hours=15), notes="Cargo count verified and loading completed.",
                ))

        delivered = [b for b in bookings if b.status == "Delivered"][:8]
        for idx, booking in enumerate(delivered):
            if DeliveryEvidence.query.filter_by(booking_id=booking.id).first():
                continue
            driver_user = User.query.filter_by(role="driver").first()
            ev = DeliveryEvidence(
                booking_id=booking.id, receiver_name=f"Receiver {idx+1}",
                delivery_notes="Delivered in good order. Seal and quantity verified.",
                latitude=-26.2041 + idx * 0.01, longitude=28.0473 + idx * 0.01,
                delivered_at=datetime.utcnow() - timedelta(days=idx + 1),
                completed_by_user_id=driver_user.id if driver_user else None,
            )
            db.session.add(ev)
            db.session.flush()
            for file_type, label in [
                ("pod", "Signed POD"), ("delivery_photo", "Delivery cargo photo"),
                ("receiver_signature", "Receiver signature"), ("driver_signature", "Driver signature"),
            ]:
                stored = f"demo_{file_type}_{booking.id}.txt"
                rel = ensure_demo_file(stored, f"DEMO EVIDENCE: {label} for {booking.ref}")
                db.session.add(DeliveryEvidenceFile(
                    evidence_id=ev.id, file_type=file_type, file_path=rel,
                    original_filename=stored, stored_filename=stored, mime_type="text/plain",
                ))

        # Insurance across active and delivered jobs.
        for idx, booking in enumerate(bookings[:12]):
            if GITInsurance.query.filter_by(booking_id=booking.id).first():
                continue
            policy = GITInsurance(
                booking_id=booking.id, cargo_value=75000 + idx * 25000,
                premium_rate=0.8, status="Claimed" if idx == 2 else "Active",
                expires_at=datetime.utcnow() + timedelta(days=30),
            )
            policy.calculate_premium(); policy.generate_policy_ref(); db.session.add(policy)

        # Credit applications in every workflow state, with complete document packs.
        credit_statuses = ["Submitted", "Under Review", "More Documents Requested", "Approved", "Rejected"]
        credit_types = ["CIPC Registration", "VAT Certificate", "Proof of Address", "Bank Confirmation", "Director ID", "3 Months Bank Statements", "Signed Credit Application"]
        for idx, customer in enumerate(customers[:5]):
            ref = f"CRD-2026-{idx+1:04d}"
            app_rec = CreditApplication.query.filter_by(reference=ref).first()
            if not app_rec:
                status = credit_statuses[idx]
                app_rec = CreditApplication(
                    shipper_id=customer.id, reference=ref, requested_limit=100000 + idx * 75000,
                    approved_limit=(125000 + idx * 50000) if status == "Approved" else 0,
                    payment_terms_days=30, status=status,
                    reviewer_notes="Demo credit assessment completed." if status in ("Approved", "Rejected") else "Awaiting document review.",
                    submitted_at=datetime.utcnow() - timedelta(days=idx + 2),
                    reviewed_at=datetime.utcnow() - timedelta(days=1) if status in ("Approved", "Rejected") else None,
                    reviewed_by_user_id=operators["credit"].id if status in ("Approved", "Rejected") else None,
                )
                db.session.add(app_rec); db.session.flush()
                for doc_idx, dtype in enumerate(credit_types):
                    filename = f"credit_{app_rec.id}_{doc_idx+1}.txt"
                    ensure_demo_file(filename, f"DEMO CREDIT DOCUMENT: {dtype}")
                    db.session.add(CreditDocument(
                        application_id=app_rec.id, document_type=dtype,
                        filename=filename, verified=status == "Approved",
                    ))

        # Customer invoices and both payment methods/statuses.
        invoices = Invoice.query.order_by(Invoice.id).all()
        payment_states = [
            ("EFT", "Awaiting Verification"), ("EFT", "Verified"),
            ("30 Day", "Outstanding"), ("30 Day", "Paid"),
        ]
        for idx, invoice in enumerate(invoices[:12]):
            if CustomerPayment.query.filter_by(invoice_id=invoice.id).first():
                continue
            method, status = payment_states[idx % len(payment_states)]
            ref = f"PAY-2026-{idx+1:05d}"
            proof = None
            if method == "EFT":
                proof = f"eft_proof_{invoice.id}.txt"
                ensure_demo_file(proof, f"DEMO EFT PROOF FOR {invoice.invoice_number}")
            paid = status in ("Verified", "Paid")
            db.session.add(CustomerPayment(
                invoice_id=invoice.id, payment_method=method,
                amount=invoice.total_amount or invoice.amount or 0, reference=ref,
                proof_filename=proof, status=status,
                received_at=datetime.utcnow() - timedelta(days=1) if paid else None,
                verified_at=datetime.utcnow() if paid else None,
                verified_by_user_id=operators["finance"].id if paid else None,
            ))
            if paid:
                invoice.status = "Paid"; invoice.paid_at = datetime.utcnow()

        # Maintenance jobs in every lifecycle state for horses and trailers.
        maint_states = ["Scheduled", "In Progress", "Completed", "Awaiting Parts", "Unsafe - Blocked"]
        for idx, vehicle in enumerate(vehicles[:8]):
            if not MaintenanceRecord.query.filter_by(vehicle_id=vehicle.id).first():
                state = maint_states[idx % len(maint_states)]
                db.session.add(MaintenanceRecord(
                    supplier_id=supplier.id, asset_kind="Horse", vehicle_id=vehicle.id,
                    maintenance_type=["Routine Service", "Brake Inspection", "Tyre Replacement", "Engine Diagnostics"][idx % 4],
                    status=state, scheduled_date=date.today() + timedelta(days=idx - 2),
                    completed_date=date.today() - timedelta(days=1) if state == "Completed" else None,
                    odometer_km=180000 + idx * 22000, next_service_km=200000 + idx * 22000,
                    notes="Demo workshop record with inspection checklist.",
                ))
                if state == "Unsafe - Blocked": vehicle.availability = "Maintenance"
        for idx, trailer in enumerate(trailers[:6]):
            if not MaintenanceRecord.query.filter_by(trailer_id=trailer.id).first():
                state = maint_states[(idx + 2) % len(maint_states)]
                db.session.add(MaintenanceRecord(
                    supplier_id=supplier.id, asset_kind="Trailer", trailer_id=trailer.id,
                    maintenance_type=["Brake Test", "Coupling Inspection", "Light Repair", "Suspension Service"][idx % 4],
                    status=state, scheduled_date=date.today() + timedelta(days=idx),
                    completed_date=date.today() if state == "Completed" else None,
                    notes="Demo trailer maintenance record.",
                ))
                if state == "Unsafe - Blocked": trailer.status = "Maintenance"

        # Complaints, claims and incidents in each stage.
        case_specs = [
            ("Late Delivery", "Medium", "Created"),
            ("Damaged Cargo", "High", "Assigned"),
            ("Missing Pallet", "Critical", "Investigating"),
            ("Billing Query", "Low", "Waiting for Customer"),
            ("Driver Conduct", "High", "Resolved"),
            ("Route Deviation", "Medium", "Closed"),
        ]
        for idx, (category, priority, status) in enumerate(case_specs):
            booking = bookings[idx % len(bookings)]
            customer = booking.shipper
            existing = Complaint.query.filter_by(booking_id=booking.id, category=category).first()
            if existing: continue
            complaint = Complaint(
                shipper_id=customer.id, booking_id=booking.id,
                supplier_id=booking.supplier_id or supplier.id,
                category=category, priority=priority,
                description=f"Demo {category.lower()} case linked to {booking.ref} with supporting evidence.",
                dispute_amount=8500 if "Cargo" in category or "Pallet" in category else 0,
                status=status, assigned_agent_id=operators["support"].id,
            )
            complaint.generate_ref(); db.session.add(complaint); db.session.flush()
            messages = [
                ("shipper", customer.company_name or "Customer", "Please investigate this issue and provide an update."),
                ("support", "Customer Service", "The case has been logged and linked evidence is under review."),
                ("operations", "Operations", "GPS, waybill and POD timeline supplied to the investigator."),
            ]
            for role, name, text in messages:
                db.session.add(ComplaintMessage(complaint_id=complaint.id, sender_role=role, sender_name=name, text=text))

        # Operations Inbox: every department receives actionable demo tasks.
        task_specs = [
            (None, "operations", "Review four new transport requests", "High", 2),
            (active[0].id if active else None, "dispatch", "Confirm horse, trailer and driver assignment", "Critical", 1),
            (None, "fleet", "Resolve capacity shortage for Superlink work", "High", 6),
            (None, "maintenance", "Complete brake inspection before dispatch", "Critical", 4),
            (None, "compliance", "Roadworthy certificate expires in 14 days", "High", 24),
            (None, "finance", "Verify EFT proof and release invoice receipt", "Medium", 8),
            (None, "credit", "Review 30-day account application", "High", 12),
            (None, "support", "Respond to critical missing-pallet complaint", "Critical", 2),
            (None, "management", "Review weekly fleet-utilisation report", "Low", 48),
        ]
        for booking_id, dept, title, priority, due_hours in task_specs:
            if not OperationsTask.query.filter_by(department=dept, title=title).first():
                db.session.add(OperationsTask(
                    booking_id=booking_id, department=dept, title=title,
                    priority=priority, status="Open", due_at=datetime.utcnow() + timedelta(hours=due_hours),
                ))

        # Compliance records for the single Operations fleet.
        for idx, vehicle in enumerate(vehicles[:6]):
            name = ["Roadworthy Certificate", "Insurance", "Operator Card"][idx % 3]
            if not ComplianceDocument.query.filter_by(supplier_id=supplier.id, name=f"{name} - {vehicle.reg_number}").first():
                db.session.add(ComplianceDocument(
                    supplier_id=supplier.id, name=f"{name} - {vehicle.reg_number}",
                    status=["Verified", "Pending review", "Awaiting re-upload"][idx % 3],
                    filename=f"fleet_compliance_{vehicle.id}.txt",
                    expiry_date=date.today() + timedelta(days=14 + idx * 30),
                    verified_at=datetime.utcnow() if idx % 3 == 0 else None,
                    verified_by_id=operators["compliance"].id if idx % 3 == 0 else None,
                ))

        # Status timelines for a representative set of jobs.
        for booking in bookings[:8]:
            if BookingStatusEvent.query.filter_by(booking_id=booking.id, actor="FreightFlow Demo Timeline").first():
                continue
            add_status_timeline(booking, [
                ("Request Submitted", "Customer submitted transport request.", 72),
                ("Operations Review", "Cargo and capacity reviewed.", 68),
                ("Quotation Sent", "Customer quotation issued.", 64),
                ("Customer Accepted", "Quotation accepted by customer.", 58),
                ("Vehicle Assigned", "Horse, trailer and driver assigned.", 48),
                ("Collected", "Cargo QR scanned and waybill confirmed.", 36),
                (booking.status, f"Current demo status: {booking.status}", 2),
            ], actor="FreightFlow Demo Timeline")

        # Notifications across all personas.
        notification_specs = [
            (operations_user, "New transport request", "A customer booking is waiting for Operations review.", "warning"),
            (operators["dispatch"], "Dispatch action required", "An accepted job is awaiting vehicle assignment.", "warning"),
            (operators["fleet"], "Capacity changed", "One horse is blocked for maintenance.", "info"),
            (operators["maintenance"], "Workshop job due", "Brake inspection must be completed today.", "error"),
            (operators["compliance"], "Certificate expiring", "A roadworthy certificate expires within 30 days.", "warning"),
            (operators["finance"], "EFT proof uploaded", "Customer payment requires verification.", "success"),
            (operators["credit"], "Credit application submitted", "A 30-day account application is ready for review.", "info"),
            (operators["support"], "Critical complaint", "A missing-pallet complaint requires immediate investigation.", "error"),
            (admin, "Demo dataset ready", "All FreightFlow modules now contain realistic dummy data.", "success"),
        ]
        for user, title, body, kind in notification_specs:
            if not Notification.query.filter_by(user_id=user.id, title=title).first():
                db.session.add(Notification(user_id=user.id, title=title, body=body, type=kind, ref_type="system"))

        db.session.commit()

        print("\nCOMPLETE OPERATIONS DEMO DATA CREATED")
        print("=" * 66)
        counts = {
            "Users": User.query.count(), "Customers": ShipperProfile.query.count(),
            "Operations companies": SupplierProfile.query.count(), "Drivers": Driver.query.count(),
            "Horses / vehicles": Vehicle.query.count(), "Trailers": Trailer.query.count(),
            "Bookings": Booking.query.count(), "Fleet assignments": FleetAssignment.query.count(),
            "Tracking sessions": TrackingSession.query.count(), "Tracking points": TrackingPoint.query.count(),
            "Shipment calculations": ShipmentIntelligence.query.count(),
            "Collection evidence": CollectionEvidence.query.count(), "Delivery evidence": DeliveryEvidence.query.count(),
            "Invoices": Invoice.query.count(), "Purchase orders": PurchaseOrder.query.count(),
            "Customer payments": CustomerPayment.query.count(), "Credit applications": CreditApplication.query.count(),
            "Credit documents": CreditDocument.query.count(), "Maintenance records": MaintenanceRecord.query.count(),
            "Complaints / claims": Complaint.query.count(), "Operations tasks": OperationsTask.query.count(),
            "Notifications": Notification.query.count(),
        }
        for label, count in counts.items(): print(f"  {label:28} {count}")
        print("=" * 66)
        print("Main logins:")
        print("  Operations   supplier1@movement.com / supplier123")
        print("  Customer     shipper1@movement.com  / shipper123")
        print("  Driver       driver1@movement.com   / driver123")
        print("  Admin        admin@movement.com     / admin1234")
        print("  Operators    use the listed department emails / operator123")


if __name__ == "__main__":
    seed_all()
    seed_new_modules()
