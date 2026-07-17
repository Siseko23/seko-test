"""Single-company FreightFlow lifecycle helpers.

This module keeps the modern TMS pages aligned with the proven v3 workflow:
payment -> operations acceptance/assignment -> driver collection -> transit ->
delivery evidence -> finance closeout -> next/return trip activation.
"""
from datetime import datetime

from app.models import (
    db, BookingStatusEvent, FleetAssignment, TrackingSession, utcnow
)
from app.services.notifications import push_notification

DRIVER_STARTABLE = {"Driver Assigned", "Ready for Collection"}
COLLECTABLE = DRIVER_STARTABLE | {"Navigating to Collection"}
TRANSITABLE = {"Collected"}
DELIVERABLE = {"In Transit", "Approaching Destination"}


def add_event(booking, status, note, actor="System", lat=None, lng=None):
    db.session.add(BookingStatusEvent(
        booking_id=booking.id, status=status, note=note, actor=actor,
        lat=lat, lng=lng,
    ))


def ensure_startable(booking):
    if booking.status not in DRIVER_STARTABLE:
        return False, f"Job cannot start while status is {booking.status}."
    if not booking.driver_id or not booking.vehicle_id:
        return False, "A driver and horse/vehicle must be assigned before the job starts."
    assignment = FleetAssignment.query.filter_by(booking_id=booking.id).first()
    if assignment and assignment.chain_status == "Reserved":
        predecessor = assignment.previous_assignment
        if predecessor and predecessor.chain_status != "Completed":
            previous_ref = predecessor.booking.ref if predecessor.booking else "the previous trip"
            return False, f"This upcoming trip is reserved after {previous_ref} and cannot start until that trip is delivered."
        assignment.chain_status = "Active"
        assignment.activated_at = utcnow()
    return True, ""


def start_job(booking, driver, actor):
    ok, reason = ensure_startable(booking)
    if not ok:
        return None, reason
    session = TrackingSession.query.filter_by(booking_id=booking.id, status="Active").first()
    if not session:
        session = TrackingSession(booking_id=booking.id, driver_id=driver.id, stage="To Collection")
        db.session.add(session)
    assignment = FleetAssignment.query.filter_by(booking_id=booking.id).first()
    if assignment:
        assignment.chain_status = "Active"
        assignment.activated_at = assignment.activated_at or utcnow()
    booking.status = "Navigating to Collection"
    add_event(booking, booking.status, "Driver started the assigned job and navigation to collection.", actor)
    push_notification(booking.shipper.user_id, f"Driver en route - {booking.ref}",
                      "Your assigned driver is travelling to the collection point.",
                      type="info", ref_type="booking", ref_id=booking.ref)
    return session, ""


def mark_collected(booking, driver, actor):
    if booking.status not in COLLECTABLE:
        return False, f"Collection cannot be confirmed while status is {booking.status}."
    booking.status = "Collected"
    booking.collected_at = utcnow()
    session = TrackingSession.query.filter_by(booking_id=booking.id, status="Active").first()
    if session:
        session.stage = "Collected"
    add_event(booking, "Collected", "Cargo QR, quantity, condition and collection evidence confirmed.", actor)
    push_notification(booking.shipper.user_id, f"Collected - {booking.ref}",
                      f"{driver.name} collected your shipment and completed the collection evidence.",
                      type="success", ref_type="booking", ref_id=booking.ref)
    return True, ""


def start_transit(booking, actor):
    if booking.status not in TRANSITABLE:
        return False, f"Transit cannot start while status is {booking.status}."
    booking.status = "In Transit"
    session = TrackingSession.query.filter_by(booking_id=booking.id, status="Active").first()
    if session:
        session.stage = "To Delivery"
    add_event(booking, "In Transit", "Driver departed collection and started the delivery leg.", actor)
    push_notification(booking.shipper.user_id, f"In transit - {booking.ref}",
                      "Your shipment is now travelling to the delivery point.",
                      type="info", ref_type="booking", ref_id=booking.ref)
    return True, ""


def _activate_reserved_next_trip(completed_booking, actor):
    source = FleetAssignment.query.filter_by(booking_id=completed_booking.id).first()
    if not source or not source.next_booking_id:
        return None
    next_booking = source.next_booking
    if not next_booking or next_booking.status not in {"Driver Assigned", "Ready for Collection"}:
        return None

    next_assignment = FleetAssignment.query.filter_by(booking_id=next_booking.id).first()
    if not next_assignment or next_assignment.chain_status not in {"Reserved", "Active"}:
        return None

    next_assignment.chain_status = "Active"
    next_assignment.activated_at = utcnow()
    next_booking.status = "Driver Assigned"
    next_booking.driver_assigned_at = next_booking.driver_assigned_at or utcnow()
    next_booking.supplier_sla_status = "Completed"
    source.return_load_status = "Secured"

    driver = next_assignment.driver
    vehicle = next_assignment.vehicle
    trailer = next_assignment.trailer
    if driver:
        driver.status = "Reserved"
        driver.assigned_vehicle_id = vehicle.id if vehicle else driver.assigned_vehicle_id
    if vehicle:
        vehicle.availability = "Reserved"
    if trailer:
        trailer.status = "Reserved"

    add_event(next_booking, "Driver Assigned",
              f"Upcoming trip automatically activated after completion of {completed_booking.ref}.", actor)
    if driver and driver.user_id:
        push_notification(driver.user_id, f"Next trip ready - {next_booking.ref}",
                          f"Your upcoming trip from {next_booking.collection_city} to {next_booking.delivery_city} is now active.",
                          type="success", ref_type="booking", ref_id=next_booking.ref)
    push_notification(next_booking.shipper.user_id, f"Vehicle ready - {next_booking.ref}",
                      "Operations activated the planned vehicle, trailer and driver for your shipment.",
                      type="success", ref_type="booking", ref_id=next_booking.ref)
    return next_booking

def finalize_delivery(booking, driver, actor):
    """Close tracking/resources and activate a chained return trip when present."""
    session = TrackingSession.query.filter_by(booking_id=booking.id, status="Active").first()
    if session:
        session.status = "Completed"
        session.stage = "Delivered"
        session.ended_at = utcnow()

    assignment = FleetAssignment.query.filter_by(booking_id=booking.id).first()
    if assignment:
        assignment.chain_status = "Completed"
        assignment.completed_at = utcnow()
    activated = _activate_reserved_next_trip(booking, actor)

    # Only release assets when they are not immediately reserved for the chained job.
    if not activated:
        driver.status = "Active"
        if booking.vehicle:
            booking.vehicle.availability = "Available"
        if assignment and assignment.trailer:
            assignment.trailer.status = "Available"
    return activated
