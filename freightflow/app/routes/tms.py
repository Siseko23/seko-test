import os, secrets, math, json
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app, send_from_directory
from flask_login import login_required, current_user
from app.services.storage import save_upload
from app.services.access_control import has_permission
from app.services.google_maps import geocode_address, route_distance_km
from app.services.trip_assignment import build_assignment_analysis, build_assignment_candidates
from app.services.single_company_workflow import start_job, mark_collected, start_transit
from app.models import (
    db, Booking, ShipperProfile, SupplierProfile, Driver, Vehicle, Trailer,
    FleetAssignment, ShipmentIntelligence, TrackingSession, TrackingPoint,
    CollectionEvidence, CreditApplication, CreditDocument, CustomerPayment,
    Invoice, PurchaseOrder, BookingStatusEvent, Complaint, OperationsTask, User, utcnow,
    ComplianceDocument, MaintenanceRecord, Notification, BookingDraft, BookingCargoItem
)

tms_bp = Blueprint("tms", __name__, url_prefix="/tms")


def _customer_profile():
    return current_user.shipper_profile if current_user.is_authenticated else None


def _operations_allowed(permission="operations.view"):
    return current_user.is_authenticated and has_permission(permission)


def _driver():
    return current_user.driver_profile if current_user.is_authenticated else None


def _save_upload(file, folder):
    return save_upload(file, folder)


def _recommend_trailer(weight_kg, volume_m3, cargo_type):
    cargo = (cargo_type or "").lower()
    if "container" in cargo: return "Skeletal / Container Trailer"
    if "refriger" in cargo: return "Refrigerated Trailer"
    if "steel" in cargo or "machinery" in cargo: return "Flatbed"
    if weight_kg > 18000 or volume_m3 > 60: return "Superlink"
    if weight_kg > 8000 or volume_m3 > 35: return "Tautliner"
    return "8-Ton Rigid"


def _single_company_supplier():
    """Return the single logistics-company profile used by Operations TMS mode."""
    profile = getattr(current_user, "supplier_profile", None)
    if profile:
        return profile
    supplier_id = getattr(current_user, "supplier_id", None)
    if supplier_id:
        found = SupplierProfile.query.get(supplier_id)
        if found:
            return found
    return SupplierProfile.query.order_by(SupplierProfile.id.asc()).first()


def _booking_is_financially_cleared(booking):
    if booking.status in (
        "Awaiting Operations Review", "Accepted - Awaiting Assignment", "Driver Assigned",
        "Ready for Collection", "Navigating to Collection", "Collected", "In Transit",
        "Approaching Destination", "Delivered", "Closed",
        # Old multi-supplier marketplace flow reaches the same "cleared, ready to
        # assign" point under different status names — recognise those too.
        "Pending Dispatch", "Confirmed",
    ):
        return True
    invoice = booking.invoice
    if not invoice:
        return False
    return invoice.status in ("Paid", "Posted to Account")


@tms_bp.route("/uploads/<path:filename>")
@login_required
def protected_upload(filename):
    # Customers may access their workflow pages; internal operators need document permission.
    if current_user.role not in ("shipper", "driver") and not has_permission("documents.view"):
        return ("Forbidden", 403)
    return send_from_directory(current_app.config["UPLOAD_ROOT"], filename, as_attachment=False)


@tms_bp.route("/")
@login_required
def home():
    if current_user.role == "shipper": return redirect(url_for("tms.customer_dashboard"))
    if current_user.role == "driver": return redirect(url_for("driver.app_home"))
    return redirect(url_for("tms.control_tower"))


@tms_bp.route("/customer")
@login_required
def customer_dashboard():
    profile = _customer_profile()
    if not profile: return ("Customer access required", 403)
    bookings = profile.bookings.order_by(Booking.created_at.desc()).limit(20).all()
    credit = CreditApplication.query.filter_by(shipper_id=profile.id).order_by(CreditApplication.submitted_at.desc()).first()
    return render_template("tms/customer_dashboard.html", bookings=bookings, credit=credit)


@tms_bp.route("/customer/book", methods=["GET", "POST"])
@login_required
def book_transport():
    profile = _customer_profile()
    if not profile: return ("Customer access required", 403)

    draft_id = request.args.get("draft_id", type=int) or request.form.get("draft_id", type=int)
    rebook_ref = request.args.get("rebook")
    initial_data = {}
    draft = None
    if draft_id:
        draft = BookingDraft.query.filter_by(id=draft_id, shipper_id=profile.id).first_or_404()
        try: initial_data = json.loads(draft.payload_json or "{}")
        except (TypeError, ValueError): initial_data = {}
    elif rebook_ref:
        source = Booking.query.filter_by(ref=rebook_ref, shipper_id=profile.id).first_or_404()
        items = [{
            "cargo_type": i.cargo_type, "description": i.description, "packaging_type": i.packaging_type,
            "quantity": i.quantity, "length_cm": i.length_cm, "width_cm": i.width_cm,
            "height_cm": i.height_cm, "actual_weight_kg": i.actual_weight_kg,
            "stackable": i.stackable, "fragile": i.fragile, "dangerous_goods": i.dangerous_goods,
            "un_number": i.un_number, "dangerous_goods_class": i.dangerous_goods_class,
        } for i in source.cargo_items]
        if not items:
            intel=source.shipment_intelligence
            items=[{"cargo_type":source.commodity or "General Freight","description":source.commodity or "",
                    "packaging_type":"Pallets","quantity":source.pieces or 1,
                    "length_cm":(intel.length_m*100 if intel else 120),"width_cm":(intel.width_m*100 if intel else 100),
                    "height_cm":(intel.height_m*100 if intel else 100),"actual_weight_kg":source.total_weight_kg or 0}]
        initial_data={"cargo_items":items,"collection_address":source.collection_address,"collection_city":source.collection_city,
                      "collection_lat":source.collection_lat,"collection_lng":source.collection_lng,"collection_place_id":source.collection_place_id,
                      "delivery_address":source.delivery_address,"delivery_city":source.delivery_city,"delivery_lat":source.delivery_lat,
                      "delivery_lng":source.delivery_lng,"delivery_place_id":source.delivery_place_id,
                      "collection_contact":source.collection_contact,"collection_phone":source.collection_phone,
                      "delivery_contact":source.delivery_contact,"delivery_phone":source.delivery_phone,
                      "notes":source.notes or ""}

    if request.method == "POST":
        try:
            items = json.loads(request.form.get("cargo_items_json") or "[]")
        except ValueError:
            items = []
        if not items:
            items=[{"cargo_type":request.form.get("cargo_type") or "General Freight",
                    "description":request.form.get("cargo_description") or "",
                    "packaging_type":request.form.get("packaging_type") or "Pallets",
                    "quantity":request.form.get("quantity") or 1,"length_cm":request.form.get("length_cm") or 0,
                    "width_cm":request.form.get("width_cm") or 0,"height_cm":request.form.get("height_cm") or 0,
                    "actual_weight_kg":request.form.get("actual_weight_kg") or 0}]
        clean=[]; total_qty=0; total_actual=0.0; total_volume=0.0; total_volumetric=0.0
        cargo_types=[]
        for raw in items:
            try:
                q=max(int(raw.get("quantity") or 1),1); lc=max(float(raw.get("length_cm") or 0),0)
                wc=max(float(raw.get("width_cm") or 0),0); hc=max(float(raw.get("height_cm") or 0),0)
                actual=max(float(raw.get("actual_weight_kg") or 0),0)
            except (TypeError,ValueError):
                continue
            if actual <= 0 or lc <= 0 or wc <= 0 or hc <= 0: continue
            volume=round(q*lc*wc*hc/1_000_000,3); volumetric=round(q*lc*wc*hc/4000,2)
            item={**raw,"quantity":q,"length_cm":lc,"width_cm":wc,"height_cm":hc,
                  "actual_weight_kg":actual,"volume_m3":volume,"volumetric_weight_kg":volumetric,
                  "chargeable_weight_kg":max(actual,volumetric)}
            clean.append(item); total_qty+=q; total_actual+=actual; total_volume+=volume; total_volumetric+=volumetric
            cargo_types.append(str(raw.get("cargo_type") or "General Freight"))
        if not clean:
            flash("Add at least one complete cargo line item.","danger")
            return render_template("tms/booking_wizard.html", initial_data=initial_data, drafts=BookingDraft.query.filter_by(shipper_id=profile.id).all(), draft=draft),400
        chargeable=max(total_actual,total_volumetric)
        def _float_or_none(name):
            try:
                value=request.form.get(name); return float(value) if value not in (None,"") else None
            except (TypeError,ValueError): return None
        collection_lat=_float_or_none("collection_lat"); collection_lng=_float_or_none("collection_lng")
        delivery_lat=_float_or_none("delivery_lat"); delivery_lng=_float_or_none("delivery_lng")
        collection_address=(request.form.get("collection_address") or "").strip(); delivery_address=(request.form.get("delivery_address") or "").strip()
        if collection_lat is None or collection_lng is None:
            geo=geocode_address(collection_address,request.form.get("collection_city") or "")
            if geo.get("ok"): collection_address=geo["formatted_address"]; collection_lat=geo["lat"]; collection_lng=geo["lng"]
        if delivery_lat is None or delivery_lng is None:
            geo=geocode_address(delivery_address,request.form.get("delivery_city") or "")
            if geo.get("ok"): delivery_address=geo["formatted_address"]; delivery_lat=geo["lat"]; delivery_lng=geo["lng"]
        distance=float(request.form.get("distance_km") or 0); duration_minutes=int(float(request.form.get("route_duration_minutes") or 0))
        if distance<=0:
            result=route_distance_km(collection_address,delivery_address)
            if result.get("ok"): distance=result["distance_km"]; duration_minutes=result["duration_minutes"]
        if distance<=0:
            flash("Select valid Google pickup and drop-off addresses.","danger")
            return render_template("tms/booking_wizard.html", initial_data=initial_data, drafts=BookingDraft.query.filter_by(shipper_id=profile.id).all(), draft=draft),400
        combined_type=", ".join(dict.fromkeys(cargo_types)); refrigerated=request.form.get("refrigerated")=="1" or any("refriger" in x.lower() for x in cargo_types)
        dangerous=request.form.get("dangerous_goods")=="1" or any(bool(i.get("dangerous_goods")) for i in clean)
        vehicle_requirement=_recommend_trailer(total_actual,total_volume,combined_type)
        if refrigerated: vehicle_requirement="Refrigerated Trailer"
        elif any("container" in x.lower() for x in cargo_types): vehicle_requirement="Skeletal / Container Trailer"
        elif any(any(t in x.lower() for t in ("machinery","steel","vehicle")) for x in cargo_types): vehicle_requirement="Flatbed / Lowbed"
        fuel=round(distance*.38,1); tolls=round(distance*2.2,2); cost=round(fuel*24.5+tolls+chargeable*.12,2); price=round(cost*1.28,2)
        booking=Booking(shipper_id=profile.id,collection_address=collection_address,collection_city=request.form.get("collection_city"),
            collection_lat=collection_lat,collection_lng=collection_lng,collection_place_id=request.form.get("collection_place_id"),
            delivery_address=delivery_address,delivery_city=request.form.get("delivery_city"),delivery_lat=delivery_lat,delivery_lng=delivery_lng,
            delivery_place_id=request.form.get("delivery_place_id"),route_duration_minutes=duration_minutes,
            collection_time=datetime.strptime(request.form.get("collection_time"),"%H:%M").time() if request.form.get("collection_time") else None,
            route=f"{request.form.get('collection_city')} -> {request.form.get('delivery_city')}",distance_km=distance,
            commodity=combined_type,pieces=total_qty,total_weight_kg=round(total_actual,2),weight_per_item_kg=round(total_actual/total_qty,2),
            vehicle_type_req=vehicle_requirement,collection_contact=request.form.get("collection_contact"),collection_phone=request.form.get("collection_phone"),
            delivery_contact=request.form.get("delivery_contact"),delivery_phone=request.form.get("delivery_phone"),
            collection_date=datetime.strptime(request.form.get("collection_date"),"%Y-%m-%d").date(),
            delivery_date=datetime.strptime(request.form.get("delivery_date"),"%Y-%m-%d").date(),quoted_value=price,status="Awaiting Payment",
            notes=request.form.get("notes"),is_fragile=request.form.get("is_fragile")=="1")
        booking.generate_ref(); db.session.add(booking); db.session.flush()
        for item in clean:
            db.session.add(BookingCargoItem(booking_id=booking.id,cargo_type=item.get("cargo_type"),description=item.get("description"),
                packaging_type=item.get("packaging_type"),quantity=item["quantity"],length_cm=item["length_cm"],width_cm=item["width_cm"],
                height_cm=item["height_cm"],actual_weight_kg=item["actual_weight_kg"],volume_m3=item["volume_m3"],
                volumetric_weight_kg=item["volumetric_weight_kg"],chargeable_weight_kg=item["chargeable_weight_kg"],
                stackable=bool(item.get("stackable")),fragile=bool(item.get("fragile")),dangerous_goods=bool(item.get("dangerous_goods")),
                un_number=item.get("un_number"),dangerous_goods_class=item.get("dangerous_goods_class")))
        representative=max(clean,key=lambda i:i["chargeable_weight_kg"])
        db.session.add(ShipmentIntelligence(booking_id=booking.id,length_m=representative["length_cm"]/100,width_m=representative["width_cm"]/100,
            height_m=representative["height_cm"]/100,quantity=total_qty,volume_m3=round(total_volume,3),volumetric_weight_kg=round(total_volumetric,2),
            actual_weight_kg=round(total_actual,2),chargeable_weight_kg=round(chargeable,2),recommended_trailer=vehicle_requirement,
            estimated_fuel_l=fuel,estimated_tolls=tolls,estimated_cost=cost,recommended_price=price))
        db.session.add(CollectionEvidence(booking_id=booking.id,qr_token=secrets.token_urlsafe(24)))
        db.session.add(Invoice(booking_id=booking.id,invoice_number=f"INV-{datetime.utcnow().year}-{booking.id:05d}",amount=round(price/1.15,2),vat_amount=round(price-price/1.15,2),total_amount=price,status="Unpaid",due_date=datetime.utcnow().date()))
        db.session.add(BookingStatusEvent(booking_id=booking.id,status="Quote Reviewed",note="Customer reviewed the calculated transport quote.",actor="Customer"))
        if draft: db.session.delete(draft)
        db.session.commit(); flash(f"Quote prepared for {booking.ref}.","success")
        return redirect(url_for("tms.booking_checkout",ref=booking.ref))
    drafts=BookingDraft.query.filter_by(shipper_id=profile.id).order_by(BookingDraft.updated_at.desc()).all()
    return render_template("tms/booking_wizard.html",initial_data=initial_data,drafts=drafts,draft=draft)


@tms_bp.route("/customer/booking/drafts")
@login_required
def booking_drafts():
    profile=_customer_profile()
    if not profile:return ("Customer access required",403)
    drafts=BookingDraft.query.filter_by(shipper_id=profile.id).order_by(BookingDraft.updated_at.desc()).all()
    return render_template("tms/booking_drafts.html",drafts=drafts)


@tms_bp.route("/api/customer/booking/drafts",methods=["POST"])
@login_required
def save_booking_draft():
    profile=_customer_profile()
    if not profile:return jsonify({"ok":False,"error":"Customer access required"}),403
    body=request.get_json(silent=True) or {}; draft_id=body.get("id")
    draft=BookingDraft.query.filter_by(id=draft_id,shipper_id=profile.id).first() if draft_id else BookingDraft(shipper_id=profile.id)
    if not draft: return jsonify({"ok":False,"error":"Draft not found"}),404
    draft.name=(body.get("name") or body.get("payload",{}).get("cargo_items",[{}])[0].get("description") or "Untitled booking")[:120]
    draft.current_step=max(1,min(int(body.get("current_step") or 1),4)); draft.payload_json=json.dumps(body.get("payload") or {})
    db.session.add(draft); db.session.commit()
    return jsonify({"ok":True,"id":draft.id,"updated_at":draft.updated_at.isoformat()})


@tms_bp.route("/api/customer/booking/drafts/<int:draft_id>",methods=["DELETE"])
@login_required
def delete_booking_draft(draft_id):
    profile=_customer_profile(); draft=BookingDraft.query.filter_by(id=draft_id,shipper_id=profile.id if profile else None).first_or_404()
    db.session.delete(draft); db.session.commit(); return jsonify({"ok":True})


@tms_bp.route("/customer/booking/<ref>/checkout", methods=["GET", "POST"])
@login_required
def booking_checkout(ref):
    profile = _customer_profile()
    booking = Booking.query.filter_by(ref=ref).first_or_404()
    if not profile or booking.shipper_id != profile.id:
        return ("Forbidden", 403)
    invoice = booking.invoice
    if not invoice:
        return ("Booking quote invoice missing", 409)
    approved_credit = CreditApplication.query.filter_by(shipper_id=profile.id, status="Approved").order_by(CreditApplication.reviewed_at.desc()).first()
    available_credit = max((profile.credit_limit or 0) - (profile.credit_used or 0), 0)
    if request.method == "POST":
        method = request.form.get("payment_method")
        if method == "30 Day":
            if not approved_credit:
                flash("Your 30-day account is not approved yet. Apply for credit or use EFT.", "danger")
                return redirect(url_for("tms.credit_application"))
            if available_credit < invoice.total_amount:
                flash("Insufficient available credit for this booking. Use EFT or contact Credit Control.", "danger")
                return redirect(request.url)
            profile.credit_used = (profile.credit_used or 0) + invoice.total_amount
            invoice.status = "Posted to Account"
            invoice.due_date = (datetime.utcnow() + timedelta(days=30)).date()
            payment_status = "Posted to Account"
            payment_reference = f"ACC-{booking.ref}"
        elif method == "EFT":
            # Demo workflow: choosing EFT and confirming the bank reference secures
            # the booking immediately. Proof-of-payment and Finance verification
            # remain available in the codebase for a future production workflow,
            # but are deliberately not required in this single-company demo.
            bank_reference = (request.form.get("bank_reference") or booking.ref).strip()
            payment_reference = bank_reference or booking.ref
            invoice.status = "Paid"
            invoice.paid_at = utcnow()
            payment_status = "Verified"
        else:
            flash("Choose EFT or an approved 30-day account.", "danger")
            return redirect(request.url)

        existing = CustomerPayment.query.filter_by(invoice_id=invoice.id).first()
        if not existing:
            existing = CustomerPayment(
                invoice_id=invoice.id, payment_method=method, amount=invoice.total_amount,
                reference=f"PAY-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{booking.id}",
            )
            db.session.add(existing)
        existing.payment_method = method
        existing.amount = invoice.total_amount
        existing.status = payment_status
        existing.received_at = utcnow()
        existing.verified_at = utcnow() if payment_status in ("Verified", "Posted to Account") else None
        existing.verified_by_user_id = current_user.id if payment_status in ("Verified", "Posted to Account") else None
        if method == "EFT":
            existing.reference = payment_reference

        booking.status = "Awaiting Operations Review"
        booking.confirmed_at = utcnow()
        db.session.add(BookingStatusEvent(
            booking_id=booking.id,
            status="Payment Secured",
            note=f"{method} selected and booking released to Operations.",
            actor="Customer",
        ))
        open_task = OperationsTask.query.filter_by(
            booking_id=booking.id,
            department="operations",
            status="Open",
        ).first()
        if not open_task:
            db.session.add(OperationsTask(
                booking_id=booking.id,
                department="operations",
                title=f"Accept and assign booking {booking.ref}",
                priority="High",
            ))
        flash(f"Booking {booking.ref} is confirmed and now awaiting Operations acceptance and assignment.", "success")
        db.session.commit()
        return redirect(url_for("tms.customer_dashboard"))
    return render_template("tms/booking_checkout.html", booking=booking, invoice=invoice, approved_credit=approved_credit, available_credit=available_credit)


@tms_bp.route("/customer/credit", methods=["GET", "POST"])
@login_required
def credit_application():
    profile = _customer_profile()
    if not profile: return ("Customer access required", 403)
    app = CreditApplication.query.filter_by(shipper_id=profile.id).order_by(CreditApplication.submitted_at.desc()).first()
    if request.method == "POST":
        app = CreditApplication(shipper_id=profile.id, reference=f"CR-{datetime.utcnow().year}-{secrets.randbelow(99999):05d}", requested_limit=float(request.form.get("requested_limit") or 0))
        db.session.add(app); db.session.flush()
        for field, label in [("cipc","CIPC Registration"),("vat","VAT Certificate"),("tax","Tax Compliance"),("address","Proof of Address"),("bank","Bank Confirmation"),("director_id","Director ID"),("statements","Bank Statements")]:
            path = _save_upload(request.files.get(field), "credit_documents")
            if path: db.session.add(CreditDocument(application_id=app.id, document_type=label, filename=path))
        db.session.add(OperationsTask(department="credit", title=f"Review credit application {app.reference}", priority="High"))
        db.session.commit(); flash("30-day account application submitted.", "success")
        return redirect(url_for("tms.credit_application"))
    return render_template("tms/credit_application.html", application=app)


@tms_bp.route("/operations")
@login_required
def control_tower():
    if not _operations_allowed("operations.view"): return ("Operations access required", 403)
    bookings = Booking.query.filter(Booking.status.notin_(["Awaiting Payment", "Payment Verification Pending"])).order_by(Booking.created_at.desc()).limit(30).all()
    active = Booking.query.filter(Booking.status.in_(["Driver Assigned","Collected","In Transit","Approaching Destination"])).all()
    vehicles = Vehicle.query.all(); trailers = Trailer.query.all(); drivers = Driver.query.all()
    sessions = TrackingSession.query.filter_by(status="Active").all()
    inbox_items = _build_operations_inbox()
    tasks = inbox_items[:12]
    complaints = Complaint.query.filter(Complaint.status.notin_(["Resolved","Closed"])).count()
    return render_template("tms/control_tower.html", bookings=bookings, active=active, vehicles=vehicles, trailers=trailers, drivers=drivers, sessions=sessions, tasks=tasks, complaints=complaints)


def _inbox_item(key, category, title, detail, priority="Medium", url="#", created_at=None, due_at=None, booking=None, source="system"):
    return {
        "key": key,
        "category": category,
        "title": title,
        "detail": detail,
        "priority": priority,
        "url": url,
        "created_at": created_at or utcnow(),
        "due_at": due_at,
        "booking": booking,
        "source": source,
    }


def _build_operations_inbox():
    """Build one actionable command queue from operational workflow records.

    OperationsTask remains the persisted task source. Additional items are
    derived from live records so overdue PODs, stale GPS, payment checks,
    return-load risk, complaints and compliance do not disappear merely
    because a task row was never created.
    """
    now = utcnow()
    today = now.date()
    items = []

    # Persisted task rows created by booking/payment/credit workflows.
    for task in OperationsTask.query.filter_by(status="Open").all():
        booking = task.booking
        if booking:
            target = url_for("tms.operations_booking", ref=booking.ref)
        elif task.department == "credit":
            target = url_for("tms.credit_queue")
        else:
            target = url_for("tms.control_tower")
        items.append(_inbox_item(
            f"task-{task.id}", task.department.title(), task.title,
            f"Created {task.created_at.strftime('%d %b %Y %H:%M') if task.created_at else 'recently'}",
            task.priority or "Medium", target, task.created_at, task.due_at,
            booking, "task",
        ))

    # Financially cleared jobs that still need Operations acceptance/assignment.
    review_statuses = ["Awaiting Operations Review", "Accepted - Awaiting Assignment", "Pending Dispatch", "Confirmed"]
    for booking in Booking.query.filter(Booking.status.in_(review_statuses)).all():
        if any(i["booking"] and i["booking"].id == booking.id for i in items):
            continue
        priority = "Critical" if booking.collection_date and booking.collection_date <= today else "High"
        items.append(_inbox_item(
            f"booking-review-{booking.id}", "Operations",
            f"Review and assign paid booking {booking.ref}",
            f"{booking.shipper.company_name} · {booking.route or 'Route pending'} · collection {booking.collection_date or 'TBC'}",
            priority, url_for("tms.operations_booking", ref=booking.ref), booking.created_at,
            datetime.combine(booking.collection_date, datetime.min.time()) if booking.collection_date else None,
            booking, "booking",
        ))

    # Driver delays and stale tracking sessions.
    for session in TrackingSession.query.filter_by(status="Active").all():
        booking = session.booking
        age_minutes = ((now - session.last_seen_at).total_seconds() / 60) if session.last_seen_at else None
        stale = age_minutes is None or age_minutes >= 15
        delayed = booking.delivery_date and booking.delivery_date < today and booking.status != "Delivered"
        if stale or delayed:
            reason = "No recent GPS update" if stale else "Delivery deadline has passed"
            if stale and age_minutes is not None:
                reason = f"GPS has been stale for {int(age_minutes)} minutes"
            items.append(_inbox_item(
                f"tracking-{session.id}", "Dispatch", f"Driver exception on {booking.ref}",
                f"{reason} · {booking.route or ''}", "Critical" if delayed else "High",
                url_for("tms.live_map"), session.last_seen_at or session.started_at, None, booking, "tracking",
            ))

    # Delivered jobs with incomplete POD/evidence.
    delivered = Booking.query.filter(Booking.status.in_(["Delivered", "Closed"])).all()
    for booking in delivered:
        evidence = booking.delivery_evidence
        missing = not evidence or not booking.pod_signed
        if missing:
            items.append(_inbox_item(
                f"pod-{booking.id}", "Documents", f"POD missing for {booking.ref}",
                f"Delivered {booking.delivered_at.strftime('%d %b %Y %H:%M') if booking.delivered_at else 'without a completed evidence pack'}",
                "High", f"/supplier/booking/{booking.ref}/documents", booking.delivered_at or booking.created_at,
                None, booking, "pod",
            ))

    # EFT proofs awaiting Finance verification.
    for payment in CustomerPayment.query.filter_by(status="Awaiting Verification").all():
        booking = payment.invoice.booking
        items.append(_inbox_item(
            f"payment-{payment.id}", "Finance", f"Verify EFT payment {payment.reference}",
            f"{booking.shipper.company_name} · {booking.ref} · R {payment.amount:,.2f}",
            "High", url_for("tms.finance_payments"), payment.created_at, None, booking, "payment",
        ))

    # Return-load risk: active/assigned trips finishing without a chained job.
    risk_statuses = ["Driver Assigned", "Navigating to Collection", "Collected", "In Transit", "Approaching Destination"]
    for booking in Booking.query.filter(Booking.status.in_(risk_statuses)).all():
        assignment = booking.fleet_assignment
        if not assignment or assignment.next_booking_id:
            continue
        eta = assignment.eta_at or (datetime.combine(booking.delivery_date, datetime.min.time()) if booking.delivery_date else None)
        if eta and eta <= now + timedelta(days=2):
            vehicle_name = assignment.vehicle.reg_number if assignment.vehicle else "Assigned horse"
            items.append(_inbox_item(
                f"return-risk-{assignment.id}", "Return Loads", f"Return load required for {vehicle_name}",
                f"Expected in {assignment.destination_city or booking.delivery_city or 'destination'} on {eta.strftime('%d %b %H:%M')}",
                "High" if eta <= now + timedelta(hours=24) else "Medium",
                "/supplier/return-loads", assignment.created_at, eta, booking, "return_load",
            ))

    # Open complaints and claims.
    for complaint in Complaint.query.filter(Complaint.status.notin_(["Resolved", "Closed"])).all():
        priority = "Critical" if complaint.priority == "Critical" else "High" if complaint.priority == "Urgent" else "Medium"
        items.append(_inbox_item(
            f"complaint-{complaint.id}", "Complaints", f"{complaint.category}: {complaint.ref}",
            f"{complaint.shipper.company_name} · {complaint.status}", priority,
            f"/supplier/complaints/{complaint.ref}", complaint.created_at, None, complaint.booking, "complaint",
        ))

    # Compliance documents requiring attention.
    for doc in ComplianceDocument.query.all():
        days = doc.days_to_expiry
        needs_action = doc.status in ("Pending review", "Rejected", "Awaiting re-upload") or (days is not None and days <= 30)
        if not needs_action:
            continue
        if days is not None and days < 0:
            detail = f"Expired {abs(days)} days ago"
            priority = "Critical"
        elif days is not None and days <= 7:
            detail = f"Expires in {days} days"
            priority = "Critical"
        elif days is not None and days <= 30:
            detail = f"Expires in {days} days"
            priority = "High"
        else:
            detail = doc.status
            priority = "High" if doc.status == "Rejected" else "Medium"
        items.append(_inbox_item(
            f"compliance-{doc.id}", "Compliance", f"Compliance action: {doc.name}", detail,
            priority, "/supplier/compliance", doc.uploaded_at,
            datetime.combine(doc.expiry_date, datetime.min.time()) if doc.expiry_date else None,
            None, "compliance",
        ))

    # Maintenance records due or currently blocking assets.
    for record in MaintenanceRecord.query.all():
        active_block = record.status in ("In Progress", "Under Maintenance", "Unsafe", "Blocked", "Awaiting Parts")
        due_soon = record.status == "Scheduled" and record.scheduled_date and record.scheduled_date <= today + timedelta(days=7)
        if not (active_block or due_soon):
            continue
        asset = record.vehicle.reg_number if getattr(record, "vehicle", None) else (record.trailer.asset_number if getattr(record, "trailer", None) else record.asset_kind)
        items.append(_inbox_item(
            f"maintenance-{record.id}", "Fleet", f"Maintenance attention: {asset}",
            f"{record.maintenance_type} · {record.status}", "High" if active_block else "Medium",
            "/supplier/maintenance", record.created_at,
            datetime.combine(record.scheduled_date, datetime.min.time()) if record.scheduled_date else None,
            None, "maintenance",
        ))

    priority_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    items.sort(key=lambda item: (priority_order.get(item["priority"], 2), item["due_at"] or datetime.max, -(item["created_at"].timestamp() if item["created_at"] else 0)))
    return items


@tms_bp.route("/operations/inbox")
@login_required
def operations_inbox():
    if not _operations_allowed("operations.view"):
        return ("Operations access required", 403)
    category = (request.args.get("category") or "All").strip()
    priority = (request.args.get("priority") or "All").strip()
    query = (request.args.get("q") or "").strip().lower()
    items = _build_operations_inbox()
    if category != "All":
        items = [item for item in items if item["category"].lower() == category.lower()]
    if priority != "All":
        items = [item for item in items if item["priority"].lower() == priority.lower()]
    if query:
        items = [item for item in items if query in (item["title"] + " " + item["detail"]).lower()]
    all_items = _build_operations_inbox()
    today = utcnow().date()
    categories = ["All", "Operations", "Dispatch", "Finance", "Return Loads", "Documents", "Complaints", "Compliance", "Fleet", "Credit"]
    counts = {name: len(all_items) if name == "All" else sum(1 for item in all_items if item["category"] == name) for name in categories}
    summary = {
        "critical": sum(1 for item in all_items if item["priority"] == "Critical"),
        "high": sum(1 for item in all_items if item["priority"] == "High"),
        "due_today": sum(1 for item in all_items if item["due_at"] and item["due_at"].date() <= today),
        "total": len(all_items),
    }
    return render_template("tms/operations_inbox.html", items=items, categories=categories, counts=counts,
                           active_category=category, active_priority=priority, query=request.args.get("q", ""), summary=summary)


@tms_bp.route("/operations/inbox/task/<int:task_id>/close", methods=["POST"])
@login_required
def close_operations_task(task_id):
    if not _operations_allowed("operations.view"):
        return ("Operations access required", 403)
    task = OperationsTask.query.get_or_404(task_id)
    task.status = "Closed"
    db.session.commit()
    flash("Inbox task closed.", "success")
    return redirect(request.referrer or url_for("tms.operations_inbox"))


@tms_bp.route("/operations/booking/<ref>", methods=["GET", "POST"])
@login_required
def operations_booking(ref):
    if not _operations_allowed("booking.review"):
        return ("Operations access required", 403)
    booking = Booking.query.filter_by(ref=ref).first_or_404()
    supplier = _single_company_supplier()
    if not _booking_is_financially_cleared(booking):
        return ("Payment or approved credit is required before Operations can accept this job.", 409)

    drivers = Driver.query.filter_by(supplier_id=supplier.id).order_by(Driver.name).all() if supplier else []
    vehicles = Vehicle.query.filter_by(supplier_id=supplier.id).order_by(Vehicle.reg_number).all() if supplier else []
    trailers = Trailer.query.filter_by(supplier_id=supplier.id).order_by(Trailer.asset_number).all() if supplier else []
    assignment_analysis = build_assignment_analysis(booking, supplier, radius_km=200) if supplier else {"eligible": [], "rejected": [], "reason_counts": [], "fleet_counts": {"vehicles": 0, "trailers": 0, "drivers": 0}}
    candidates = assignment_analysis["eligible"]

    if request.method == "POST":
        action = request.form.get("action")
        if action == "request_info":
            booking.status = "Information Requested"
            db.session.add(BookingStatusEvent(booking_id=booking.id, status=booking.status, note=request.form.get("decision_note") or "Operations requested more information.", actor=current_user.full_name))
        elif action == "reject":
            booking.status = "Rejected"
            db.session.add(BookingStatusEvent(booking_id=booking.id, status=booking.status, note=request.form.get("decision_note") or "Job rejected by Operations.", actor=current_user.full_name))
        elif action == "accept_assign":
            candidate_token=request.form.get("candidate_token") or ""
            candidate=next((c for c in build_assignment_candidates(booking, supplier, radius_km=200) if c["token"]==candidate_token), None)
            if not candidate:
                flash("Select a valid recommended assignment. Fleet conditions may have changed.", "danger")
                return redirect(request.url)
            driver=candidate["driver"]; vehicle=candidate["vehicle"]; trailer=candidate["trailer"]
            source_assignment=candidate["source_assignment"]
            booking.supplier_id=supplier.id
            booking.driver_id=driver.id
            booking.vehicle_id=vehicle.id
            booking.status="Driver Assigned"
            booking.supplier_accepted_at=utcnow()
            booking.driver_assigned_at=utcnow()
            booking.supplier_sla_status="Completed"

            assignment=FleetAssignment.query.filter_by(booking_id=booking.id).first()
            if not assignment:
                assignment=FleetAssignment(booking_id=booking.id,supplier_id=supplier.id,vehicle_id=vehicle.id,driver_id=driver.id)
                db.session.add(assignment)
            assignment.vehicle_id=vehicle.id; assignment.driver_id=driver.id
            assignment.trailer_id=trailer.id if trailer else None
            assignment.origin_city=booking.collection_city; assignment.destination_city=booking.delivery_city
            pickup_dt=datetime.combine(booking.collection_date, booking.collection_time or datetime.min.time()) if booking.collection_date else utcnow()
            assignment.depart_at=pickup_dt
            assignment.eta_at=datetime.combine(booking.delivery_date, datetime.min.time()) if booking.delivery_date else pickup_dt+timedelta(days=1)
            assignment.available_at=assignment.eta_at+timedelta(hours=1)
            assignment.projected_city=booking.delivery_city
            assignment.dropoff_lat=booking.delivery_lat; assignment.dropoff_lng=booking.delivery_lng
            if source_assignment:
                source_assignment.next_booking_id = booking.id
                source_assignment.return_load_status = "Secured"
                assignment.previous_assignment_id = source_assignment.id
                assignment.sequence_number = int(source_assignment.sequence_number or 1) + 1
                assignment.is_return_trip = True
                assignment.chain_status = "Reserved"
                booking.status = "Driver Assigned"
            else:
                assignment.previous_assignment_id = None
                assignment.sequence_number = 1
                assignment.is_return_trip = False
                assignment.chain_status = "Active"
                assignment.activated_at = utcnow()
                driver.status="Reserved"; driver.assigned_vehicle_id=vehicle.id
                vehicle.availability="Reserved"
                if trailer: trailer.status="Reserved"

            if not booking.purchase_order:
                po = PurchaseOrder(booking_id=booking.id, po_number=f"PO-{datetime.utcnow().year}-{booking.id:05d}", gross_amount=booking.quoted_value, platform_fee=0, net_payable=booking.quoted_value, status="Job Confirmed")
                db.session.add(po)
            db.session.add(BookingStatusEvent(booking_id=booking.id, status=booking.status, note=f"Operations accepted the job and assigned {driver.name}, {vehicle.reg_number}" + (f", {trailer.asset_number}" if trailer else "") + (" as a return trip." if source_assignment else "."), actor=current_user.full_name))
            for task in OperationsTask.query.filter_by(booking_id=booking.id, status="Open").all():
                task.status = "Closed"
            flash("Job accepted and resources assigned. The driver can now start the job.", "success")
        db.session.commit()
        return redirect(url_for("tms.operations_booking", ref=booking.ref))

    return render_template("tms/operations_booking.html", booking=booking, drivers=drivers, vehicles=vehicles, trailers=trailers, candidates=candidates, assignment_analysis=assignment_analysis)


@tms_bp.route("/operations/fleet-timeline")
@login_required
def fleet_timeline():
    if not _operations_allowed("fleet.view"):
        return ("Fleet access required", 403)
    supplier = _single_company_supplier()
    assignments = []
    if supplier:
        assignments = (FleetAssignment.query.filter_by(supplier_id=supplier.id)
                       .order_by(FleetAssignment.vehicle_id, FleetAssignment.sequence_number, FleetAssignment.depart_at)
                       .all())
    grouped = {}
    for assignment in assignments:
        grouped.setdefault(assignment.vehicle_id, {"vehicle": assignment.vehicle, "assignments": []})["assignments"].append(assignment)
    return render_template("tms/fleet_timeline.html", fleet_groups=list(grouped.values()))


@tms_bp.route("/operations/live-map")
@login_required
def live_map():
    if not _operations_allowed("tracking.view"): return ("Operations access required", 403)
    sessions = TrackingSession.query.filter_by(status="Active").all()
    return render_template("tms/live_map.html", sessions=sessions)


@tms_bp.route("/api/live-fleet")
@login_required
def live_fleet_api():
    if not _operations_allowed("tracking.view"): return jsonify(error="forbidden"), 403
    data=[]
    for s in TrackingSession.query.filter_by(status="Active").all():
        b=s.booking
        data.append(dict(session_id=s.id, booking=b.ref, truck=(b.vehicle.reg_number if b.vehicle else "Unassigned"), driver=s.driver.name, stage=s.stage, lat=s.last_lat, lng=s.last_lng, speed=s.last_speed_kph, heading=s.last_heading, last_seen=s.last_seen_at.isoformat() if s.last_seen_at else None, route=b.route))
    return jsonify(data)


@tms_bp.route("/driver/jobs")
@login_required
def driver_jobs():
    driver = _driver()
    if not driver: return ("Driver access required", 403)
    return redirect(url_for("driver.app_home"))


@tms_bp.route("/driver/job/<ref>")
@login_required
def driver_job(ref):
    driver = _driver(); booking=Booking.query.filter_by(ref=ref).first_or_404()
    if not driver or booking.driver_id != driver.id: return ("Driver access required", 403)
    return redirect(url_for("driver.app_job", ref=ref))


@tms_bp.route("/driver/job/<ref>/start", methods=["POST"])
@login_required
def start_tracking(ref):
    driver=_driver(); booking=Booking.query.filter_by(ref=ref).first_or_404()
    if not driver or booking.driver_id != driver.id: return ("Forbidden",403)
    session, reason = start_job(booking, driver, current_user.full_name)
    if not session:
        return jsonify(ok=False, error=reason), 409
    db.session.commit()
    return jsonify(ok=True, session_id=session.id, status=booking.status)


@tms_bp.route("/driver/job/<ref>/location", methods=["POST"])
@login_required
def location_update(ref):
    driver=_driver(); booking=Booking.query.filter_by(ref=ref).first_or_404()
    if not driver or booking.driver_id != driver.id: return jsonify(error="forbidden"),403
    payload=request.get_json(silent=True) or request.form
    session=TrackingSession.query.filter_by(booking_id=booking.id,status="Active").first()
    if not session: return jsonify(error="tracking not started"),409
    lat=float(payload.get("lat")); lng=float(payload.get("lng")); speed=float(payload.get("speed") or 0); heading=float(payload.get("heading") or 0)
    session.last_lat=lat; session.last_lng=lng; session.last_speed_kph=speed; session.last_heading=heading; session.last_accuracy_m=float(payload.get("accuracy") or 0); session.last_seen_at=utcnow()
    booking.gps_lat=lat; booking.gps_lng=lng; booking.gps_updated_at=utcnow()
    db.session.add(TrackingPoint(session_id=session.id,lat=lat,lng=lng,speed_kph=speed,heading=heading,accuracy_m=session.last_accuracy_m))
    db.session.commit(); return jsonify(ok=True)


@tms_bp.route("/driver/job/<ref>/collection", methods=["POST"])
@login_required
def collection_confirm(ref):
    driver=_driver(); booking=Booking.query.filter_by(ref=ref).first_or_404()
    if not driver or booking.driver_id != driver.id: return ("Forbidden",403)
    ev=booking.collection_evidence
    token=request.form.get("qr_token")
    if not ev or token != ev.qr_token:
        flash("Cargo QR code does not match this booking.", "danger"); return redirect(url_for("tms.driver_job",ref=ref))
    ev.qr_scanned_at=utcnow(); ev.cargo_count_confirmed=int(request.form.get("cargo_count") or booking.pieces or 0); ev.cargo_condition=request.form.get("cargo_condition"); ev.evidence_method=request.form.get("evidence_method"); ev.customer_signatory_name=request.form.get("signatory_name"); ev.notes=request.form.get("notes")
    ev.customer_signature_path=_save_upload(request.files.get("customer_signature"),"collection_evidence")
    ev.driver_signature_path=_save_upload(request.files.get("driver_signature"),"collection_evidence")
    ev.signed_waybill_photo_path=_save_upload(request.files.get("waybill_photo"),"collection_evidence")
    ev.loading_photo_path=_save_upload(request.files.get("loading_photo"),"collection_evidence")
    method=ev.evidence_method
    valid=(method=="Digital Signature" and ev.customer_signature_path) or (method=="Photo" and ev.signed_waybill_photo_path) or (method=="Both" and ev.customer_signature_path and ev.signed_waybill_photo_path)
    if not valid:
        db.session.rollback(); flash("Provide the evidence required for the selected method.","danger"); return redirect(url_for("tms.driver_job",ref=ref))
    ev.collected_at=utcnow()
    ok, reason = mark_collected(booking, driver, current_user.full_name)
    if not ok:
        db.session.rollback(); flash(reason, "danger"); return redirect(url_for("driver.app_job", ref=ref))
    db.session.commit(); flash("Cargo scanned and collection waybill confirmed. Depart when loading is complete.","success")
    return redirect(url_for("driver.app_job",ref=ref))


@tms_bp.route("/driver/job/<ref>/transit", methods=["POST"])
@login_required
def tms_start_transit(ref):
    driver=_driver(); booking=Booking.query.filter_by(ref=ref).first_or_404()
    if not driver or booking.driver_id != driver.id: return ("Forbidden",403)
    ok, reason = start_transit(booking, current_user.full_name)
    if not ok:
        flash(reason, "danger")
    else:
        db.session.commit(); flash("Delivery leg started.", "success")
    return redirect(url_for("driver.app_job", ref=ref))


@tms_bp.route("/finance/payments")
@login_required
def finance_payments():
    if not _operations_allowed("finance.view"):
        return ("Finance access required", 403)
    status = (request.args.get("status") or "Awaiting Verification").strip()
    query = CustomerPayment.query.order_by(CustomerPayment.created_at.desc())
    if status and status != "All":
        query = query.filter_by(status=status)
    payments = query.all()
    return render_template("tms/finance_payments.html", payments=payments, selected_status=status)


@tms_bp.route("/finance/payments/<int:payment_id>/<decision>", methods=["POST"])
@login_required
def finance_payment_decision(payment_id, decision):
    if not _operations_allowed("finance.verify"):
        return ("Finance access required", 403)
    payment = CustomerPayment.query.get_or_404(payment_id)
    invoice = payment.invoice
    booking = invoice.booking
    if payment.status != "Awaiting Verification":
        flash("This payment has already been reviewed.", "warning")
        return redirect(url_for("tms.finance_payments"))
    notes = (request.form.get("notes") or "").strip()
    if decision == "verify":
        payment.status = "Verified"
        payment.verified_at = utcnow()
        payment.verified_by_user_id = current_user.id
        invoice.status = "Paid"
        invoice.paid_at = utcnow()
        booking.status = "Awaiting Operations Review"
        booking.confirmed_at = utcnow()
        db.session.add(BookingStatusEvent(booking_id=booking.id, status="Payment Verified", note=notes or "Finance verified the EFT payment.", actor=current_user.full_name or current_user.email))
        db.session.add(OperationsTask(booking_id=booking.id, department="operations", title=f"Accept and assign paid booking {booking.ref}", priority="High"))
        if booking.shipper and booking.shipper.user:
            db.session.add(Notification(user_id=booking.shipper.user.id, title="Payment verified", body=f"Payment for {booking.ref} was verified. Operations will now review and assign your job.", type="success", ref_type="booking", ref_id=booking.ref))
        message = f"Payment {payment.reference} verified and booking released to Operations."
    elif decision == "reject":
        payment.status = "Rejected"
        payment.verified_at = utcnow()
        payment.verified_by_user_id = current_user.id
        invoice.status = "Unpaid"
        invoice.paid_at = None
        booking.status = "Awaiting Payment"
        db.session.add(BookingStatusEvent(booking_id=booking.id, status="Payment Rejected", note=notes or "Finance could not verify the EFT payment.", actor=current_user.full_name or current_user.email))
        if booking.shipper and booking.shipper.user:
            db.session.add(Notification(user_id=booking.shipper.user.id, title="Payment proof rejected", body=f"Finance could not verify payment for {booking.ref}. Please submit a new proof or contact Finance.", type="error", ref_type="booking", ref_id=booking.ref))
        message = f"Payment {payment.reference} rejected and booking returned to Awaiting Payment."
    else:
        return ("Invalid decision", 400)
    OperationsTask.query.filter_by(booking_id=booking.id, department="finance", status="Open").update({"status": "Closed"})
    db.session.commit()
    flash(message, "success" if decision == "verify" else "warning")
    return redirect(url_for("tms.finance_payments"))


@tms_bp.route("/finance/credit")
@login_required
def credit_queue():
    if not _operations_allowed("credit.view"): return ("Finance access required",403)
    apps=CreditApplication.query.order_by(CreditApplication.submitted_at.desc()).all()
    return render_template("tms/credit_queue.html", applications=apps)


@tms_bp.route("/finance/credit/<int:app_id>/<decision>", methods=["POST"])
@login_required
def credit_decision(app_id,decision):
    if not _operations_allowed("credit.approve"): return ("Finance access required",403)
    app=CreditApplication.query.get_or_404(app_id)
    if decision=="approve":
        app.status="Approved"; app.approved_limit=float(request.form.get("approved_limit") or app.requested_limit); app.shipper.credit_limit=app.approved_limit
    elif decision=="reject": app.status="Rejected"
    else: app.status="More Documents Requested"
    app.reviewer_notes=request.form.get("notes"); app.reviewed_at=utcnow(); app.reviewed_by_user_id=current_user.id
    db.session.commit(); flash("Credit application updated.","success"); return redirect(url_for("tms.credit_queue"))


@tms_bp.route("/customer/payment/<int:invoice_id>", methods=["GET","POST"])
@login_required
def customer_payment(invoice_id):
    profile=_customer_profile(); invoice=Invoice.query.get_or_404(invoice_id)
    if not profile or invoice.booking.shipper_id != profile.id: return ("Forbidden",403)
    if request.method=="POST":
        method=request.form.get("payment_method")
        if method=="30 Day":
            credit=CreditApplication.query.filter_by(shipper_id=profile.id,status="Approved").first()
            if not credit or profile.credit_limit-profile.credit_used < invoice.total_amount:
                flash("Insufficient approved credit. Use EFT or contact Finance.","danger"); return redirect(request.url)
            profile.credit_used += invoice.total_amount
            invoice.due_date=(datetime.utcnow()+timedelta(days=30)).date()
            invoice.status="Posted to Account"
            payment_status="Posted to Account"
            proof=None
        else:
            proof=None
            invoice.status="Paid"
            invoice.paid_at=utcnow()
            payment_status="Verified"
        p=CustomerPayment(invoice_id=invoice.id,payment_method=method,amount=invoice.total_amount,reference=f"PAY-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}",proof_filename=proof,status=payment_status,received_at=utcnow(),verified_at=utcnow(),verified_by_user_id=current_user.id)
        db.session.add(p)
        invoice.booking.status="Awaiting Operations Review"
        invoice.booking.confirmed_at=invoice.booking.confirmed_at or utcnow()
        db.session.add(BookingStatusEvent(booking_id=invoice.booking.id,status="Payment Secured",note=f"{method} selected. Booking released directly to Operations.",actor="Customer"))
        if not OperationsTask.query.filter_by(booking_id=invoice.booking.id,department="operations",status="Open").first():
            db.session.add(OperationsTask(booking_id=invoice.booking.id,department="operations",title=f"Accept and assign booking {invoice.booking.ref}",priority="High"))
        db.session.commit(); flash("Payment secured. Booking sent to Operations.","success"); return redirect(url_for("tms.customer_dashboard"))
    return render_template("tms/customer_payment.html",invoice=invoice)

@tms_bp.route('/driver/documents')
@login_required
def driver_documents():
    driver = _driver()
    if not driver:
        return ('Driver access required', 403)
    bookings = (Booking.query.filter_by(driver_id=driver.id)
                .order_by(Booking.created_at.desc()).limit(50).all())
    return render_template('tms/driver_documents.html', bookings=bookings, driver=driver)
