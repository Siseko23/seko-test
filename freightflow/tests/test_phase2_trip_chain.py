from datetime import date, datetime, timedelta


def test_reserved_trip_is_visible_but_blocked_until_predecessor_completed(app):
    from app.models import db, Booking, FleetAssignment, SupplierProfile, ShipperProfile, Driver, Vehicle, Trailer
    from app.services.single_company_workflow import ensure_startable, finalize_delivery
    with app.app_context():
        supplier=SupplierProfile.query.first(); shipper=ShipperProfile.query.first(); driver=Driver.query.first(); vehicle=Vehicle.query.first(); trailer=Trailer.query.first()
        first=Booking(ref='P2-FIRST',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Durban',delivery_city='Johannesburg',collection_date=date.today(),delivery_date=date.today()+timedelta(days=1),status='In Transit')
        second=Booking(ref='P2-RETURN',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Johannesburg',delivery_city='Durban',collection_date=date.today()+timedelta(days=2),delivery_date=date.today()+timedelta(days=3),status='Driver Assigned')
        db.session.add_all([first,second]); db.session.flush()
        a1=FleetAssignment(supplier_id=supplier.id,booking_id=first.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,next_booking_id=second.id,sequence_number=1,chain_status='Active')
        db.session.add(a1); db.session.flush()
        a2=FleetAssignment(supplier_id=supplier.id,booking_id=second.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,previous_assignment_id=a1.id,sequence_number=2,is_return_trip=True,chain_status='Reserved')
        db.session.add(a2); db.session.commit()
        ok, reason = ensure_startable(second)
        assert not ok and 'cannot start' in reason
        first.status='Delivered'
        activated=finalize_delivery(first,driver,'Phase 2 test')
        db.session.commit()
        assert activated.id == second.id
        assert a1.chain_status == 'Completed'
        assert a2.chain_status == 'Active'
        ok, reason = ensure_startable(second)
        assert ok


def test_driver_home_splits_current_and_upcoming_jobs(app, client):
    from app.models import db, User, Booking, FleetAssignment, Driver, ShipperProfile, SupplierProfile, Vehicle, Trailer
    with app.app_context():
        driver_user=User.query.filter_by(role='driver').first(); driver=Driver.query.filter_by(user_id=driver_user.id).first()
        supplier=SupplierProfile.query.first(); shipper=ShipperProfile.query.first(); vehicle=Vehicle.query.first(); trailer=Trailer.query.first()
        current=Booking(ref='P2-CURRENT',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Durban',delivery_city='Johannesburg',status='In Transit')
        upcoming=Booking(ref='P2-UPCOMING',shipper_id=shipper.id,supplier_id=supplier.id,driver_id=driver.id,vehicle_id=vehicle.id,collection_city='Johannesburg',delivery_city='Durban',status='Driver Assigned')
        db.session.add_all([current,upcoming]); db.session.flush()
        a1=FleetAssignment(supplier_id=supplier.id,booking_id=current.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,next_booking_id=upcoming.id,sequence_number=1,chain_status='Active')
        db.session.add(a1); db.session.flush()
        db.session.add(FleetAssignment(supplier_id=supplier.id,booking_id=upcoming.id,vehicle_id=vehicle.id,trailer_id=trailer.id,driver_id=driver.id,previous_assignment_id=a1.id,sequence_number=2,is_return_trip=True,chain_status='Reserved'))
        db.session.commit()
        email=driver_user.email
    response=client.post('/auth/login',data={'email':email,'password':'driver123'},follow_redirects=True)
    if response.status_code == 200:
        page=client.get('/driver/app')
        assert page.status_code == 200
        assert b'Current jobs' in page.data
        assert b'Upcoming / return trips' in page.data
