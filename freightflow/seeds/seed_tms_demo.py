"""Add the complete Operations-TMS demo layer after seeds/seed.py."""
import os, sys, secrets, random
from datetime import datetime, timedelta
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT); os.chdir(ROOT)
from app import create_app
from app.models import *
app=create_app('development')
with app.app_context():
    company=SupplierProfile.query.order_by(SupplierProfile.id).first()
    # Treat the first company as the single Operations company.
    if company:
        company.company_name='FreightFlow Logistics (Pty) Ltd'; company.base_city='Durban'; company.operating_region='South Africa'
    bookings=Booking.query.all()
    for i,b in enumerate(bookings):
        if company: b.supplier_id=company.id
        if not b.intelligence:
            qty=max(b.pieces or 1,1); actual=b.total_weight or random.randint(2500,26000); volume=round(max(8, min(120, actual/300)),2); volumetric=round(volume*250,2)
            db.session.add(ShipmentIntelligence(booking_id=b.id,length_m=1.2,width_m=1.0,height_m=round(volume/qty/1.2,2),quantity=qty,volume_m3=volume,volumetric_weight_kg=volumetric,actual_weight_kg=actual,chargeable_weight_kg=max(actual,volumetric),recommended_trailer=b.vehicle_type_req or ('Superlink' if actual>15000 else 'Tautliner'),estimated_fuel_l=round((b.distance_km or 500)*.38,1),estimated_tolls=round((b.distance_km or 500)*2.2,2),estimated_cost=round((b.quoted_value or 15000)*.72,2),recommended_price=b.quoted_value or 15000))
        if not b.collection_evidence:
            db.session.add(CollectionEvidence(booking_id=b.id,qr_token=secrets.token_urlsafe(24)))
    db.session.flush()
    # Operations inbox
    if OperationsTask.query.count()==0:
        sample=bookings[:8]
        titles=['Review customer quotation','Dispatch horse, trailer and driver','Truck arriving without a return load','Roadworthy expires within 14 days','EFT proof awaiting verification','High-priority damaged cargo complaint','30-day credit application awaiting review','POD uploaded - generate invoice']
        depts=['operations','dispatch','operations','compliance','finance','support','credit','finance']
        for n,(title,dept) in enumerate(zip(titles,depts)):
            db.session.add(OperationsTask(booking_id=sample[n].id if n<len(sample) else None,department=dept,title=title,priority='High' if n in (0,2,5) else 'Medium',due_at=datetime.utcnow()+timedelta(hours=n+1)))
    # Active GPS sessions for map
    active=[b for b in bookings if b.driver_id and b.status in ('Driver Assigned','Collected','In Transit','Approaching Destination')][:6]
    city_points={'Durban':(-29.8587,31.0218),'Johannesburg':(-26.2041,28.0473),'Cape Town':(-33.9249,18.4241),'Pretoria':(-25.7479,28.2293),'Bloemfontein':(-29.0852,26.1596),'Gqeberha':(-33.9608,25.6022)}
    for i,b in enumerate(active):
        if not TrackingSession.query.filter_by(booking_id=b.id,status='Active').first():
            start=city_points.get(b.collection_city,(-29.8587,31.0218)); end=city_points.get(b.delivery_city,(-26.2041,28.0473)); p=.25+i*.1
            s=TrackingSession(booking_id=b.id,driver_id=b.driver_id,stage='To Delivery' if b.status!='Driver Assigned' else 'To Collection',last_lat=start[0]+(end[0]-start[0])*p,last_lng=start[1]+(end[1]-start[1])*p,last_speed_kph=72+i*3,last_heading=20+i*15,last_accuracy_m=12,last_seen_at=datetime.utcnow())
            db.session.add(s); db.session.flush(); db.session.add(TrackingPoint(session_id=s.id,lat=s.last_lat,lng=s.last_lng,speed_kph=s.last_speed_kph,heading=s.last_heading,accuracy_m=12))
    # Credit application demo
    shipper=ShipperProfile.query.first()
    if shipper and not CreditApplication.query.filter_by(shipper_id=shipper.id).first():
        ca=CreditApplication(shipper_id=shipper.id,reference='CR-2026-00001',requested_limit=250000,status='Under Review')
        db.session.add(ca); db.session.flush()
        for dtype in ['CIPC Registration','VAT Certificate','Tax Compliance','Proof of Address','Bank Confirmation','Director ID','Bank Statements']:
            db.session.add(CreditDocument(application_id=ca.id,document_type=dtype,filename=f'credit_documents/demo_{dtype.lower().replace(" ","_")}.pdf'))
    # Ensure a driver has a clear active demo job
    driver=Driver.query.filter(Driver.user_id.isnot(None)).first()
    demo=next((b for b in bookings if b.driver_id==driver.id),None) if driver else None
    if driver and not demo:
        demo=bookings[0]; demo.driver_id=driver.id; demo.vehicle_id=driver.assigned_vehicle_id or (Vehicle.query.first().id if Vehicle.query.first() else None); demo.status='Driver Assigned'
    db.session.commit()
    print('TMS demo layer seeded:',len(bookings),'bookings,',TrackingSession.query.count(),'tracking sessions')
