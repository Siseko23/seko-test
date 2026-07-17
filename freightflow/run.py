"""
FreightFlow Nexus - Entry Point

Commands:
  Run dev server:    python run.py
  Seed database:     python seeds/seed.py
  Run Celery worker: celery -A run.celery worker --loglevel=info
  Run Celery beat:   celery -A run.celery beat --loglevel=info
"""
import os
from app import create_app, socketio
from app.models import db

_env   = os.getenv("FLASK_ENV", "development")
app    = create_app("production" if _env == "production" else "development")

# Make Celery importable (only used if Redis is available)
try:
    from app.pipelines.celery_app import make_celery
    celery = make_celery(app)
except Exception:
    celery = None

# ── Auto-create tables if DB doesn't exist yet ─────────────────────────────
with app.app_context():
    db_path = app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "")
    if not os.path.exists(db_path):
        print("Settings  Database not found - creating tables...")
        db.create_all()
        print("OK Tables created. Run `python seeds/seed.py` to populate demo data.")
    else:
        db.create_all()
    try:
        from app.services.schema_guard import ensure_demo_schema
        changes = ensure_demo_schema(app)
        if changes:
            print("OK Schema updated:", ", ".join(changes))
    except Exception as exc:
        raise RuntimeError(f"Database schema validation failed: {exc}") from exc

    # Ensure the documented demo credentials work in every downloaded ZIP,
    # even when the bundled SQLite file came from a test run.
    try:
        from app.services.demo_accounts import ensure_demo_accounts
        from app.services.demo_dataset import ensure_presentation_dataset
        ensure_demo_accounts()
        ensure_presentation_dataset()
        print("OK Demo login accounts and presentation dataset ready")
    except Exception as exc:
        print(f"WARN demo account setup failed: {exc}")

if __name__ == "__main__":
    socketio.run(app, debug=app.config.get("DEBUG", False), port=5000, host="0.0.0.0", allow_unsafe_werkzeug=app.config.get("DEBUG", False))
