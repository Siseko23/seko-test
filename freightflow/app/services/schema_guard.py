from __future__ import annotations
from sqlalchemy import inspect, text
from app.models import db

BOOKING_COLUMNS = {
    "supplier_response_deadline":"DATETIME", "supplier_accepted_at":"DATETIME",
    "driver_assigned_at":"DATETIME", "supplier_sla_status":"VARCHAR(30) DEFAULT 'Not Started'",
    "location_access_requested":"BOOLEAN DEFAULT 0", "location_access_reason":"VARCHAR(200)",
    "location_access_status":"VARCHAR(20) DEFAULT 'Not Requested'", "location_access_approved_at":"DATETIME",
    "collection_lat":"FLOAT", "collection_lng":"FLOAT", "delivery_lat":"FLOAT", "delivery_lng":"FLOAT",
    "collection_place_id":"VARCHAR(180)", "delivery_place_id":"VARCHAR(180)",
    "route_duration_minutes":"INTEGER", "collection_time":"TIME",
}
FLEET_COLUMNS = {
    "dropoff_lat":"FLOAT", "dropoff_lng":"FLOAT", "next_booking_id":"INTEGER",
    "previous_assignment_id":"INTEGER", "sequence_number":"INTEGER DEFAULT 1",
    "is_return_trip":"BOOLEAN DEFAULT 0", "chain_status":"VARCHAR(20) DEFAULT 'Active'",
    "activated_at":"DATETIME", "completed_at":"DATETIME"
}
DRIVER_COLUMNS = {"assigned_vehicle_id":"INTEGER"}

def ensure_demo_schema(app):
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if not uri.startswith("sqlite"):
        return []
    changes=[]
    inspector=inspect(db.engine)
    for table, additions in (("bookings",BOOKING_COLUMNS),("fleet_assignments",FLEET_COLUMNS),("drivers",DRIVER_COLUMNS)):
        if not inspector.has_table(table):
            continue
        existing={c["name"] for c in inspector.get_columns(table)}
        with db.engine.begin() as conn:
            for name, sql_type in additions.items():
                if name not in existing:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {sql_type}'))
                    changes.append(f"{table}.{name}")
    # Normalize legacy rows after adding Phase 2 trip-chain columns.
    if inspector.has_table("fleet_assignments"):
        with db.engine.begin() as conn:
            conn.execute(text("UPDATE fleet_assignments SET sequence_number = 1 WHERE sequence_number IS NULL"))
            conn.execute(text("UPDATE fleet_assignments SET is_return_trip = 0 WHERE is_return_trip IS NULL"))
            conn.execute(text("UPDATE fleet_assignments SET chain_status = 'Active' WHERE chain_status IS NULL OR chain_status = ''"))
            links = conn.execute(text("SELECT id, next_booking_id, sequence_number FROM fleet_assignments WHERE next_booking_id IS NOT NULL")).fetchall()
            for source_id, next_booking_id, sequence_number in links:
                target = conn.execute(text("SELECT id FROM fleet_assignments WHERE booking_id = :booking_id"), {"booking_id": next_booking_id}).fetchone()
                if target:
                    conn.execute(text("""
                        UPDATE fleet_assignments
                        SET previous_assignment_id = :source_id,
                            sequence_number = :sequence_number,
                            is_return_trip = 1,
                            chain_status = CASE WHEN chain_status = 'Completed' THEN chain_status ELSE 'Reserved' END
                        WHERE id = :target_id
                    """), {"source_id": source_id, "sequence_number": int(sequence_number or 1) + 1, "target_id": target[0]})
    return changes
