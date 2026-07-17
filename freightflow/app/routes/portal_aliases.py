from flask import Blueprint, current_app, abort
from flask_login import login_required
from app.services.access_control import endpoint_permission, has_permission

portal_aliases_bp = Blueprint('portal_aliases', __name__)

def _redirect(endpoint, **values):
    required = endpoint_permission(endpoint)
    if required and not has_permission(required):
        abort(403)
    return current_app.view_functions[endpoint](**values)

# Canonical customer URLs
@portal_aliases_bp.get('/customer')
@login_required
def customer_root(): return _redirect('tms.customer_dashboard')
@portal_aliases_bp.get('/customer/dashboard')
@login_required
def customer_dashboard(): return _redirect('tms.customer_dashboard')
@portal_aliases_bp.route('/customer/book', methods=['GET','POST'])
@login_required
def customer_book(): return _redirect('tms.book_transport')
@portal_aliases_bp.get('/customer/bookings')
@login_required
def customer_bookings(): return _redirect('shipper.bookings')
@portal_aliases_bp.get('/customer/bookings/<ref>')
@login_required
def customer_booking_detail(ref): return _redirect('shipper.booking_detail', ref=ref)
@portal_aliases_bp.get('/customer/tracking')
@login_required
def customer_tracking(): return _redirect('shipper.tracking_index')
@portal_aliases_bp.get('/customer/tracking/<ref>')
@login_required
def customer_tracking_detail(ref): return _redirect('shipper.tracking_detail', ref=ref)
@portal_aliases_bp.get('/customer/documents')
@login_required
def customer_documents(): return _redirect('shipper.documents_center')
@portal_aliases_bp.get('/customer/invoices')
@login_required
def customer_invoices(): return _redirect('shipper.invoices')
@portal_aliases_bp.route('/customer/credit', methods=['GET','POST'])
@login_required
def customer_credit(): return _redirect('tms.credit_application')
@portal_aliases_bp.get('/customer/complaints')
@login_required
def customer_complaints(): return _redirect('shipper.complaints')
@portal_aliases_bp.route('/customer/profile', methods=['GET','POST'])
@login_required
def customer_profile(): return _redirect('shipper.profile')
@portal_aliases_bp.get('/customer/booking/drafts')
@login_required
def customer_drafts(): return _redirect('tms.booking_drafts')

# Canonical operations URLs
@portal_aliases_bp.get('/operations')
@login_required
def operations_root(): return _redirect('tms.control_tower')
@portal_aliases_bp.get('/operations/control-tower')
@login_required
def operations_control_tower(): return _redirect('tms.control_tower')
@portal_aliases_bp.get('/operations/inbox')
@login_required
def operations_inbox(): return _redirect('tms.operations_inbox')
@portal_aliases_bp.get('/operations/jobs')
@login_required
def operations_jobs(): return _redirect('supplier.bookings')
@portal_aliases_bp.get('/operations/jobs/<ref>')
@login_required
def operations_job(ref): return _redirect('tms.operations_booking', ref=ref)
@portal_aliases_bp.get('/operations/dispatch')
@login_required
def operations_dispatch(): return _redirect('supplier.dispatch')
@portal_aliases_bp.get('/operations/capacity')
@login_required
def operations_capacity(): return _redirect('supplier.capacity')
@portal_aliases_bp.get('/operations/live-fleet')
@login_required
def operations_live_fleet(): return _redirect('tms.live_map')
@portal_aliases_bp.get('/operations/route-planner')
@login_required
def operations_route_planner(): return _redirect('supplier.route_planner')
@portal_aliases_bp.get('/operations/return-loads')
@login_required
def operations_return_loads(): return _redirect('supplier.return_loads')
@portal_aliases_bp.get('/operations/fleet')
@login_required
def operations_fleet(): return _redirect('supplier.fleet')
@portal_aliases_bp.route('/operations/trailers', methods=['GET','POST'])
@login_required
def operations_trailers(): return _redirect('supplier.trailers')
@portal_aliases_bp.get('/operations/drivers')
@login_required
def operations_drivers(): return _redirect('supplier.drivers')
@portal_aliases_bp.route('/operations/maintenance', methods=['GET','POST'])
@login_required
def operations_maintenance(): return _redirect('supplier.maintenance')
@portal_aliases_bp.get('/operations/compliance')
@login_required
def operations_compliance(): return _redirect('supplier.compliance')
@portal_aliases_bp.get('/operations/documents')
@login_required
def operations_documents(): return _redirect('supplier.documents')
@portal_aliases_bp.get('/operations/finance')
@login_required
def operations_finance(): return _redirect('supplier.invoices')
@portal_aliases_bp.get('/operations/finance/payments')
@login_required
def operations_finance_payments(): return _redirect('tms.finance_payments')
@portal_aliases_bp.get('/operations/credit-control')
@login_required
def operations_credit_control(): return _redirect('tms.credit_queue')
@portal_aliases_bp.get('/operations/complaints')
@login_required
def operations_complaints(): return _redirect('supplier.complaints')
@portal_aliases_bp.get('/operations/reports')
@login_required
def operations_reports(): return _redirect('supplier.reports')
@portal_aliases_bp.route('/operations/settings', methods=['GET','POST'])
@login_required
def operations_settings(): return _redirect('supplier.profile')
@portal_aliases_bp.get('/operations/fleet-timeline')
@login_required
def operations_fleet_timeline(): return _redirect('tms.fleet_timeline')
