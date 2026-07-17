"""
Auth blueprint: /register  /login  /logout  /verify
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from datetime import datetime, timezone

from app.models import db, User, ShipperProfile, SupplierProfile, AdminProfile, Driver
from app.services.notifications import push_notification
from app.services.audit import log_action

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

ROLE_DASHBOARDS = {
    "shipper":  "shipper.dashboard",
    "supplier": "tms.control_tower",
    "driver":   "driver.app_home",
    "admin":    "tms.control_tower",
}

# ── Register ──────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Public self-registration for customers only.

    Internal Operations, Driver and Company Admin accounts must be created by
    an authorised company administrator. This prevents privilege escalation
    through the public registration form.
    """
    if current_user.is_authenticated:
        return redirect(_role_home())

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        phone = request.form.get("phone", "").strip()
        account_type = request.form.get("account_type", "Business").strip()
        company_name = request.form.get("company_name", "").strip()
        vat_number = request.form.get("vat_number", "").strip()
        industry = request.form.get("industry", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        province = request.form.get("province", "").strip()
        finance_contact_name = request.form.get("finance_contact_name", "").strip()
        finance_contact_email = request.form.get("finance_contact_email", "").strip().lower()

        # Public registration is intentionally customer-only.
        role = "shipper"

        if not first_name or not last_name:
            flash("First name and last name are required.", "error")
            return render_template("auth/register.html")
        if not email or not password:
            flash("Email and password are required.", "error")
            return render_template("auth/register.html")
        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("auth/register.html")
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("auth/register.html")
        if account_type not in ("Business", "Individual"):
            flash("Invalid account type.", "error")
            return render_template("auth/register.html")
        if account_type == "Business" and not company_name:
            flash("Company or trading name is required for business accounts.", "error")
            return render_template("auth/register.html")
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "error")
            return render_template("auth/register.html")

        try:
            user = User(
                email=email,
                role=role,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                # Demo mode: customer accounts are activated immediately.
                is_verified=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            profile = ShipperProfile(
                user_id=user.id,
                account_type=account_type,
                company_name=company_name or f"{first_name} {last_name}",
                vat_number=vat_number,
                industry=industry,
                address=address,
                city=city,
                province=province,
                finance_contact_name=finance_contact_name or f"{first_name} {last_name}",
                finance_contact_email=finance_contact_email or email,
            )
            db.session.add(profile)
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("We could not create your account. Please try again.", "error")
            return render_template("auth/register.html")

        push_notification(
            user.id,
            "Welcome to FreightFlow Operations",
            "Your customer account is ready. You can now request transport, track jobs and manage documents.",
            type="success",
        )
        log_action(user.id, "REGISTER", "User", str(user.id), "Role: customer")

        login_user(user)
        flash(f"Welcome, {user.full_name}! Your customer account has been created.", "success")
        return redirect(url_for("shipper.dashboard"))

    return render_template("auth/register.html")


# ── Login ─────────────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated and request.method == "GET":
        return redirect(_role_home())

    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "error")
            log_action(None, "LOGIN_FAIL", "User", email, "Bad credentials")
            return render_template("login.html")

        if not user.is_active:
            flash("Your account has been suspended. Contact support@movement.com.", "error")
            return render_template("login.html")

        # If already logged in as a different account, clear that session first
        # so switching accounts works correctly instead of silently no-op'ing.
        if current_user.is_authenticated and current_user.id != user.id:
            logout_user()

        user.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.commit()
        login_user(user, remember=remember)
        log_action(user.id, "LOGIN", "User", str(user.id))

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(_role_home())

    return render_template("login.html")



# ── Demo Mode ────────────────────────────────────────────────────────────────
@auth_bp.route("/demo/<role>")
def demo_login(role):
    """One-click login, available only when DEMO_MODE is explicitly enabled."""
    from flask import current_app
    if not current_app.config.get("DEMO_MODE", False):
        flash("One-click demo login is disabled. Use the provided credentials.", "warning")
        return redirect(url_for("auth.login"))
    demo_accounts = {
        "shipper":  ("shipper1@movement.com", "shipper123"),
        "supplier": ("supplier1@movement.com", "supplier123"),
        "driver":   ("driver1@movement.com", "driver123"),
        "admin":    ("admin@movement.com", "admin1234"),
    }
    if role not in demo_accounts:
        flash("Unknown demo role.", "error")
        return redirect(url_for("auth.login"))
    email, _password = demo_accounts[role]
    user = User.query.filter_by(email=email).first()
    if not user:
        flash(f"Demo {role} account is not available in this database. Run the seed script or use manual login.", "error")
        return redirect(url_for("auth.login"))
    if current_user.is_authenticated:
        logout_user()
    user.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()
    login_user(user)
    flash(f"Demo mode: signed in as {role}.", "success")
    return redirect(_role_home())


# ── Logout ────────────────────────────────────────────────────────────────────

@auth_bp.route("/logout")
@login_required
def logout():
    log_action(current_user.id, "LOGOUT", "User", str(current_user.id))
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


# ── Profile / change password ─────────────────────────────────────────────────

@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "update_name":
            current_user.first_name = request.form.get("first_name", "").strip()
            current_user.last_name  = request.form.get("last_name", "").strip()
            current_user.phone      = request.form.get("phone", "").strip()
            db.session.commit()
            flash("Profile updated.", "success")
        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw     = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "error")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "error")
            elif len(new_pw) < 8:
                flash("Password must be at least 8 characters.", "error")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password changed successfully.", "success")

    # Redirect to the role-specific profile page rather than rendering shipper template
    if current_user.role == 'shipper':
        return redirect(url_for('shipper.profile'))
    elif current_user.role == 'supplier':
        return redirect(url_for('supplier.profile'))
    elif current_user.role == 'driver':
        return redirect(url_for('driver.app_home'))
    elif current_user.role == 'admin':
        return redirect(url_for('admin.dashboard'))
    return redirect(url_for('public.index'))


# ── Helper ────────────────────────────────────────────────────────────────────

def _role_home():
    return url_for(ROLE_DASHBOARDS.get(current_user.role, "public.index"))

@auth_bp.route('/demo-credentials')
def demo_credentials():
    """Display documented demo accounts in development or explicit demo mode."""
    from flask import current_app, abort
    if not (current_app.debug or current_app.config.get('DEMO_MODE', False)):
        abort(404)

    customers = [
        {'label': f'Customer {i}', 'email': f'shipper{i}@movement.com', 'password': 'shipper123'}
        for i in range(1, 11)
    ]
    operators = [
        {'label': 'Operations Manager', 'email': 'ops.manager@movement.com', 'password': 'operator123'},
        {'label': 'Dispatch', 'email': 'dispatcher@movement.com', 'password': 'operator123'},
        {'label': 'Fleet', 'email': 'fleet.manager@movement.com', 'password': 'operator123'},
        {'label': 'Maintenance', 'email': 'maintenance@movement.com', 'password': 'operator123'},
        {'label': 'Compliance', 'email': 'compliance@movement.com', 'password': 'operator123'},
        {'label': 'Finance', 'email': 'finance@movement.com', 'password': 'operator123'},
        {'label': 'Credit Control', 'email': 'credit@movement.com', 'password': 'operator123'},
        {'label': 'Complaints', 'email': 'complaints@movement.com', 'password': 'operator123'},
        {'label': 'Management', 'email': 'management@movement.com', 'password': 'operator123'},
    ]
    drivers = [
        {'label': f'Driver {i}', 'email': f'driver{i}@movement.com', 'password': 'driver123'}
        for i in range(1, Driver.query.count() + 1)
    ]
    primary = [
        {'label': 'Company Admin', 'email': 'admin@movement.com', 'password': 'admin1234'},
        {'label': 'Operations Owner', 'email': 'supplier1@movement.com', 'password': 'supplier123'},
        {'label': 'Main Customer', 'email': 'shipper1@movement.com', 'password': 'shipper123'},
        {'label': 'Main Driver', 'email': 'driver1@movement.com', 'password': 'driver123'},
    ]
    return render_template('auth/demo_credentials.html', primary=primary, customers=customers,
                           operators=operators, drivers=drivers)
