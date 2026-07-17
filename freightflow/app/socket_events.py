from flask import request
from flask_login import current_user
from app import socketio
from app.models import db, Booking, TrackingSession, TrackingPoint, utcnow

@socketio.on("join_operations")
def join_operations():
    from flask_socketio import join_room
    if current_user.is_authenticated and current_user.role in ("supplier","admin"):
        join_room("operations")

@socketio.on("driver_location")
def driver_location(data):
    if not current_user.is_authenticated or current_user.role != "driver":
        return {"ok": False, "error": "forbidden"}
    ref=(data or {}).get("booking_ref")
    booking=Booking.query.filter_by(ref=ref, driver_id=current_user.driver_profile.id).first()
    if not booking:
        return {"ok": False, "error": "booking not found"}
    session=TrackingSession.query.filter_by(booking_id=booking.id,status="Active").first()
    if not session:
        return {"ok": False, "error": "tracking not started"}
    try:
        lat=float(data["lat"]); lng=float(data["lng"])
        speed=float(data.get("speed") or 0); heading=float(data.get("heading") or 0)
    except (KeyError,TypeError,ValueError):
        return {"ok":False,"error":"invalid coordinates"}
    session.last_lat=lat; session.last_lng=lng; session.last_speed_kph=speed
    session.last_heading=heading; session.last_accuracy_m=float(data.get("accuracy") or 0); session.last_seen_at=utcnow()
    booking.gps_lat=lat; booking.gps_lng=lng; booking.gps_updated_at=utcnow()
    db.session.add(TrackingPoint(session_id=session.id,lat=lat,lng=lng,speed_kph=speed,heading=heading,accuracy_m=session.last_accuracy_m))
    db.session.commit()
    payload={"booking":booking.ref,"lat":lat,"lng":lng,"speed":speed,"heading":heading,"stage":session.stage,"last_seen":session.last_seen_at.isoformat()}
    socketio.emit("fleet_location",payload,to="operations")
    return {"ok":True}
