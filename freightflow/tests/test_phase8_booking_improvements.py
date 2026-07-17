import json
from datetime import date, timedelta


def login_customer(client):
    return client.post('/auth/login', data={'email':'shipper1@movement.com','password':'shipper123'})


def test_phase8_booking_draft_roundtrip(app):
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client=app.test_client(); login_customer(client)
    payload={'cargo_items':[{'cargo_type':'Pallets','description':'Draft cargo','packaging_type':'Pallets','quantity':2,'length_cm':120,'width_cm':100,'height_cm':100,'actual_weight_kg':1200}]}
    response=client.post('/tms/api/customer/booking/drafts',json={'current_step':2,'payload':payload})
    assert response.status_code==200
    draft_id=response.get_json()['id']
    page=client.get(f'/tms/customer/book?draft_id={draft_id}')
    assert page.status_code==200 and b'Draft cargo' in page.data
    assert client.delete(f'/tms/api/customer/booking/drafts/{draft_id}').status_code==200


def test_phase8_multiline_booking(app):
    from app.models import db, Booking, BookingCargoItem, ShipmentIntelligence, CollectionEvidence, Invoice, BookingStatusEvent
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client=app.test_client(); login_customer(client)
    marker='phase8 automated test'
    items=[{'cargo_type':'Pallets','description':'Food pallets','packaging_type':'Pallets','quantity':4,'length_cm':120,'width_cm':100,'height_cm':100,'actual_weight_kg':1800},
           {'cargo_type':'Machinery','description':'Pump unit','packaging_type':'Crates','quantity':1,'length_cm':200,'width_cm':120,'height_cm':150,'actual_weight_kg':2500,'fragile':True}]
    response=client.post('/tms/customer/book',data={'cargo_items_json':json.dumps(items),'collection_address':'Durban','collection_city':'Durban','collection_lat':'-29.8587','collection_lng':'31.0218','collection_place_id':'pick','delivery_address':'Johannesburg','delivery_city':'Johannesburg','delivery_lat':'-26.2041','delivery_lng':'28.0473','delivery_place_id':'drop','distance_km':'570','route_duration_minutes':'600','collection_contact':'Test','collection_phone':'0800000000','delivery_contact':'Test2','delivery_phone':'0800000001','collection_date':str(date.today()+timedelta(days=5)),'collection_time':'08:00','delivery_date':str(date.today()+timedelta(days=6)),'notes':marker})
    assert response.status_code==302
    with app.app_context():
        booking=Booking.query.filter_by(notes=marker).order_by(Booking.id.desc()).first()
        assert booking and len(booking.cargo_items)==2 and booking.pieces==5 and booking.total_weight_kg==4300
        BookingStatusEvent.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
        ShipmentIntelligence.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
        CollectionEvidence.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
        Invoice.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
        db.session.delete(booking); db.session.commit()
