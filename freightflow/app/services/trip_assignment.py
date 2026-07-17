from __future__ import annotations

from collections import Counter
from datetime import datetime, time, timedelta
from math import asin, cos, radians, sin, sqrt

from app.models import Booking, Driver, FleetAssignment, MaintenanceRecord, Trailer, Vehicle

ACTIVE_STATUSES = {
    "Driver Assigned", "Ready for Collection", "Navigating to Collection",
    "Collected", "In Transit", "Approaching Destination"
}
CLOSED_STATUSES = {"Delivered", "Closed", "Cancelled", "Rejected"}


def _haversine_km(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return round(2 * r * asin(sqrt(a)), 1)


def _pickup_at(booking):
    collection_date = booking.collection_date or datetime.utcnow().date()
    return datetime.combine(collection_date, booking.collection_time or time(8, 0))


def _type_match(required, asset_type, commodity, notes=""):
    required = (required or "").lower()
    asset = (asset_type or "").lower()
    cargo = (commodity or "").lower()
    requirements = (notes or "").lower()
    if "refriger" in required or "refriger" in cargo or "refrigerated" in requirements:
        return "refriger" in asset
    if "skeletal" in required or "container" in required or "container" in cargo:
        return "skeletal" in asset or "container" in asset
    if "flatbed" in required or "steel" in cargo or "machinery" in cargo:
        return any(x in asset for x in ("flatbed", "lowbed"))
    if "vehicle" in cargo:
        return any(x in asset for x in ("car carrier", "lowbed", "flatbed"))
    if "superlink" in required:
        return "superlink" in asset
    if "tautliner" in required:
        return any(x in asset for x in ("tautliner", "curtain", "superlink"))
    return True


def _dimension_fit(asset_type, length_m, width_m, height_m):
    asset = (asset_type or "").lower()
    if not all(v and v > 0 for v in (length_m, width_m, height_m)):
        return True
    if any(x in asset for x in ("lowbed", "flatbed")):
        limits = (13.5, 3.2, 4.2)
    elif any(x in asset for x in ("superlink", "tautliner", "curtain", "refriger")):
        limits = (13.5, 2.5, 2.9)
    elif any(x in asset for x in ("skeletal", "container")):
        limits = (12.2, 2.5, 2.9)
    elif "8-ton" in asset or "8 ton" in asset:
        limits = (8.0, 2.45, 2.7)
    elif any(x in asset for x in ("5-ton", "5 ton", "4-ton", "4 ton")):
        limits = (6.5, 2.4, 2.6)
    elif any(x in asset for x in ("bakkie", "ldv", "van")):
        limits = (3.2, 1.8, 1.9)
    else:
        limits = (13.5, 2.5, 3.0)
    return length_m <= limits[0] and width_m <= limits[1] and height_m <= limits[2]


def _maintenance_reason(supplier_id, pickup_date, vehicle_id=None, trailer_id=None):
    query = MaintenanceRecord.query.filter_by(supplier_id=supplier_id)
    query = query.filter_by(vehicle_id=vehicle_id) if vehicle_id else query.filter_by(trailer_id=trailer_id)
    records = query.all()
    hard_states = {"In Progress", "Awaiting Parts", "Blocked", "Unsafe - Blocked", "Unsafe", "Out of Service"}
    for record in records:
        if record.status in hard_states:
            return f"{record.asset_kind or 'Asset'} maintenance status: {record.status}"
        if record.status == "Scheduled" and record.scheduled_date and record.scheduled_date <= pickup_date and not record.completed_date:
            return f"Maintenance scheduled for {record.scheduled_date:%d %b %Y}"
    return None


def _candidate_reasons(booking, supplier, driver, vehicle, trailer, weight, volume, length, width, height, pickup_at):
    asset_type = (trailer.trailer_type if trailer else vehicle.vehicle_type) or ""
    payload_kg = float((trailer.payload_ton if trailer else vehicle.payload_ton) or 0) * 1000
    cbm = float((trailer.cbm if trailer else vehicle.cbm) or 0)
    reasons = []
    if driver.license_expiry and driver.license_expiry < booking.collection_date:
        reasons.append("Driver licence expires before pickup")
    if driver.pdp_expiry and driver.pdp_expiry < booking.collection_date:
        reasons.append("Driver PrDP expires before pickup")
    if driver.vetting_status == "Rejected":
        reasons.append("Driver vetting failed")
    if driver.status not in ("Active", "Available", "Reserved"):
        reasons.append(f"Driver status is {driver.status}")
    if payload_kg and weight > payload_kg:
        reasons.append(f"Payload short by {round(weight - payload_kg):,} kg")
    if cbm and volume > cbm:
        reasons.append(f"Volume short by {round(volume - cbm, 1)} m³")
    if not _type_match(booking.vehicle_type_req, asset_type, booking.commodity, booking.notes):
        reasons.append("Trailer/body type does not match cargo")
    if not _dimension_fit(asset_type, length, width, height):
        reasons.append("Cargo dimensions exceed the loading envelope")
    vehicle_maintenance = _maintenance_reason(supplier.id, pickup_at.date(), vehicle_id=vehicle.id)
    if vehicle_maintenance:
        reasons.append(vehicle_maintenance)
    if trailer:
        trailer_maintenance = _maintenance_reason(supplier.id, pickup_at.date(), trailer_id=trailer.id)
        if trailer_maintenance:
            reasons.append(trailer_maintenance)
    if vehicle.roadworthy_expiry and vehicle.roadworthy_expiry < booking.collection_date:
        reasons.append("Vehicle roadworthy expires before pickup")
    if trailer and trailer.roadworthy_expiry and trailer.roadworthy_expiry < booking.collection_date:
        reasons.append("Trailer roadworthy expires before pickup")
    return reasons, payload_kg, cbm, asset_type


def build_assignment_analysis(booking, supplier, radius_km=200):
    """Return eligible and rejected driver/vehicle/trailer combinations.

    This deliberately evaluates combinations instead of silently dropping assets,
    so Job Oversight can explain exactly why a paid job cannot be assigned.
    """
    intel = booking.intelligence
    weight = float((intel.actual_weight_kg if intel else booking.total_weight_kg) or 0)
    volume = float((intel.volume_m3 if intel else 0) or 0)
    length = float((intel.length_m if intel else 0) or 0)
    width = float((intel.width_m if intel else 0) or 0)
    height = float((intel.height_m if intel else 0) or 0)
    pickup_at = _pickup_at(booking)
    eligible, rejected = [], []

    assignments = FleetAssignment.query.filter_by(supplier_id=supplier.id).all()
    active = [a for a in assignments if a.booking and a.booking.status in ACTIVE_STATUSES and a.booking_id != booking.id]
    # Reserved chained trips are future work, not the vehicle's current position source.
    current_active = [a for a in active if (a.chain_status or "Active") != "Reserved"]
    reserved_future = [a for a in active if (a.chain_status or "") == "Reserved"]
    active_by_vehicle = {a.vehicle_id: a for a in current_active}
    active_driver_ids = {a.driver_id for a in current_active if a.driver_id}
    active_trailer_ids = {a.trailer_id for a in current_active if a.trailer_id}
    reserved_vehicle_ids = {a.vehicle_id for a in reserved_future}

    # Older demo data may have active Booking links without a FleetAssignment.
    # Include those direct links so a driver or vehicle cannot be double-booked.
    active_bookings = Booking.query.filter(
        Booking.supplier_id == supplier.id,
        Booking.id != booking.id,
        Booking.status.in_(ACTIVE_STATUSES),
    ).all()
    active_driver_ids.update(b.driver_id for b in active_bookings if b.driver_id)
    directly_active_vehicle_ids = {b.vehicle_id for b in active_bookings if b.vehicle_id}

    vehicles = Vehicle.query.filter_by(supplier_id=supplier.id).order_by(Vehicle.reg_number).all()
    trailers = Trailer.query.filter_by(supplier_id=supplier.id).order_by(Trailer.asset_number).all()
    drivers = Driver.query.filter_by(supplier_id=supplier.id).order_by(Driver.name).all()

    for vehicle in vehicles:
        current = active_by_vehicle.get(vehicle.id)
        is_future = current is not None

        if vehicle.id in reserved_vehicle_ids and not is_future:
            rejected.append({"vehicle": vehicle, "trailer": None, "driver": None,
                             "reasons": ["Vehicle already has a reserved future trip"], "is_return_trip": True})
            continue

        if is_future:
            if current.next_booking_id and current.next_booking_id != booking.id:
                rejected.append({"vehicle": vehicle, "trailer": current.trailer, "driver": current.driver,
                                 "reasons": ["Vehicle already has a chained next trip"], "is_return_trip": True})
                continue
            available_at = current.available_at or current.eta_at
            distance = _haversine_km(current.dropoff_lat, current.dropoff_lng, booking.collection_lat, booking.collection_lng)
            if distance is None:
                distance = 0 if (current.projected_city or "").strip().lower() == (booking.collection_city or "").strip().lower() else 999
            base_reasons = []
            if not available_at:
                base_reasons.append("Current trip has no projected availability time")
            elif available_at > pickup_at:
                base_reasons.append(f"Arrives after pickup ({available_at:%d %b %H:%M})")
            if distance > radius_km:
                base_reasons.append(f"Projected drop-off is {distance:.0f} km from pickup (limit {radius_km} km)")
            driver_options = [current.driver] if current.driver else []
            trailer_options = [current.trailer] if current.trailer else [None]
        else:
            available_at = datetime.utcnow()
            distance = 0
            base_reasons = []
            if vehicle.id in directly_active_vehicle_ids:
                base_reasons.append("Vehicle is already linked to an active booking")
            if vehicle.availability not in ("Available", "Reserved"):
                base_reasons.append(f"Vehicle status is {vehicle.availability}")
            driver_options = [d for d in drivers if d.id not in active_driver_ids]
            vtype = (vehicle.vehicle_type or "").lower()
            if any(x in vtype for x in ("rigid", "bakkie", "ldv", "van")):
                trailer_options = [None]
            else:
                trailer_options = [t for t in trailers if t.id not in active_trailer_ids]
                if not trailer_options:
                    trailer_options = [None]

        if not driver_options:
            rejected.append({"vehicle": vehicle, "trailer": None, "driver": None,
                             "reasons": base_reasons + ["No unassigned driver is available"], "is_return_trip": is_future})
            continue

        for driver in driver_options:
            for trailer in trailer_options:
                reasons = list(base_reasons)
                if not is_future and trailer and trailer.status not in ("Available", "Reserved"):
                    reasons.append(f"Trailer status is {trailer.status}")
                combo_reasons, payload_kg, cbm, asset_type = _candidate_reasons(
                    booking, supplier, driver, vehicle, trailer, weight, volume, length, width, height, pickup_at
                )
                reasons.extend(combo_reasons)
                if not trailer and not any(x in (vehicle.vehicle_type or "").lower() for x in ("rigid", "bakkie", "ldv", "van")):
                    reasons.append("Horse requires a compatible trailer")

                record = {
                    "token": f"{vehicle.id}:{trailer.id if trailer else 0}:{driver.id}:{current.id if current else 0}",
                    "vehicle": vehicle, "trailer": trailer, "driver": driver,
                    "source_assignment": current, "is_return_trip": is_future,
                    "available_at": available_at, "distance_km": distance,
                    "payload_kg": payload_kg, "cbm": cbm, "projected_city": current.projected_city if current else (booking.collection_city or "Depot"),
                    "asset_type": asset_type,
                }
                if reasons:
                    record["reasons"] = list(dict.fromkeys(reasons))
                    rejected.append(record)
                    continue

                weight_util = round(weight / payload_kg * 100, 1) if payload_kg else 0
                volume_util = round(volume / cbm * 100, 1) if cbm else 0
                idle_hours = max((pickup_at - available_at).total_seconds() / 3600, 0) if available_at else 0
                score = 100 - min(distance / 4, 35) - min(idle_hours / 24, 10)
                score -= abs(75 - weight_util) * 0.08 if weight_util else 3
                score -= abs(75 - volume_util) * 0.06 if volume_util else 3
                if is_future:
                    score += 8
                record.update({"weight_util": weight_util, "volume_util": volume_util, "score": max(1, min(99, round(score)))})
                eligible.append(record)

    eligible = sorted(eligible, key=lambda c: (-c["score"], c["distance_km"], c["vehicle"].reg_number))
    rejected = sorted(rejected, key=lambda c: (len(c.get("reasons", [])), c["vehicle"].reg_number if c.get("vehicle") else ""))
    reason_counts = Counter(reason for item in rejected for reason in item.get("reasons", []))
    return {
        "eligible": eligible,
        "rejected": rejected,
        "reason_counts": reason_counts.most_common(8),
        "fleet_counts": {"vehicles": len(vehicles), "trailers": len(trailers), "drivers": len(drivers)},
    }


def build_assignment_candidates(booking, supplier, radius_km=200):
    return build_assignment_analysis(booking, supplier, radius_km=radius_km)["eligible"]
