"""Department-aware access control for FreightFlow Operations."""
from functools import wraps
from flask import abort
from flask_login import current_user

DEPARTMENT_LABELS = {
    "superadmin": "Company Admin", "operations": "Operations", "dispatch": "Dispatch",
    "fleet": "Fleet", "maintenance": "Maintenance", "compliance": "Compliance",
    "finance": "Finance", "credit": "Credit Control", "support": "Customer Service / Complaints",
    "management": "Management / Reporting",
}

DEPARTMENT_PERMISSIONS = {
    "superadmin": {"*"},
    "operations": {"operations.view", "inbox.view", "jobs.view", "jobs.assign", "tracking.view", "documents.view", "return_loads.view", "fleet.view"},
    "dispatch": {"operations.view", "inbox.view", "jobs.view", "jobs.assign", "tracking.view", "return_loads.view", "fleet.view"},
    "fleet": {"fleet.view", "tracking.view", "operations.view"},
    "maintenance": {"maintenance.view", "fleet.view"},
    "compliance": {"compliance.view", "fleet.view"},
    "finance": {"finance.view", "payments.verify", "documents.view"},
    "credit": {"credit.view", "finance.view"},
    "support": {"complaints.view", "jobs.view", "documents.view"},
    "management": {"reports.view", "operations.view", "tracking.view", "fleet.view", "finance.view", "credit.view", "complaints.view", "documents.view", "inbox.view", "jobs.view"},
}

ENDPOINT_PERMISSIONS = {
    "tms.control_tower": "operations.view", "tms.operations_inbox": "inbox.view",
    "tms.operations_booking": "jobs.assign", "tms.live_map": "tracking.view", "tms.live_fleet_api": "tracking.view",
    "tms.fleet_timeline": "fleet.view", "tms.finance_payments": "finance.view", "tms.credit_queue": "credit.view",
    "supplier.bookings": "jobs.view", "supplier.dispatch": "jobs.assign", "supplier.capacity": "fleet.view",
    "supplier.route_planner": "tracking.view", "supplier.return_loads": "return_loads.view", "supplier.fleet": "fleet.view",
    "supplier.trailers": "fleet.view", "supplier.drivers": "fleet.view", "supplier.maintenance": "maintenance.view",
    "supplier.compliance": "compliance.view", "supplier.documents": "documents.view", "supplier.invoices": "finance.view",
    "supplier.complaints": "complaints.view", "supplier.reports": "reports.view", "supplier.profile": "operations.view",
    "admin.complaints": "complaints.view", "admin.reports": "reports.view",
}

def current_department():
    if not current_user.is_authenticated:
        return None
    if current_user.role == "supplier":
        return "superadmin"
    if current_user.role == "admin":
        account = getattr(current_user, "admin_account", None)
        if account and getattr(account, "is_active", True):
            return (account.department or "support").lower()
        profile = getattr(current_user, "admin_profile", None)
        if profile:
            return (profile.department or "support").lower().replace(" ", "_")
    return None

def has_permission(permission=None):
    if not current_user.is_authenticated or current_user.role not in ("supplier", "admin"):
        return False
    dept = current_department()
    allowed = DEPARTMENT_PERMISSIONS.get(dept, set())
    return "*" in allowed or permission is None or permission in allowed

def permission_required(permission=None, redirect_endpoint="auth.login"):
    def decorator(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            if not has_permission(permission):
                abort(403)
            return func(*args, **kwargs)
        return wrapped
    return decorator

def endpoint_permission(endpoint):
    return ENDPOINT_PERMISSIONS.get(endpoint)
