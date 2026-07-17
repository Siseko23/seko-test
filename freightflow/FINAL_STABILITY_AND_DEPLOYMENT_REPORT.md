# FreightFlow Operations TMS — Stability and Deployment Report

## Corrected in this build

- Added Flask-SocketIO server support and authenticated driver-to-Operations location events.
- Added a real Leaflet fleet map with Socket.IO updates and 15-second API fallback polling.
- Added persistent upload-root configuration and an authenticated upload-serving route.
- Added Render persistent-disk configuration path (`/var/data/uploads`).
- Added explicit production `SECRET_KEY` validation and secure production cookies.
- Disabled scan/status simulation unless `DEMO_MODE=true`.
- Restricted one-click demo login unless `DEMO_MODE=true`; manual demo credentials remain available.
- Replaced swallowed SQLite schema errors with explicit schema validation and startup failure on migration problems.
- Initialized Flask-Migrate/Alembic support and retained a documented compatibility guard for legacy demo SQLite files.
- Tightened TMS Operations, tracking, finance and credit routes using backend permissions.
- Removed hard-coded company/contact data from the Operations profile.
- Disabled obsolete multi-supplier public onboarding in Operations mode.
- Kept the customer booking workflow with automatic volume, volumetric weight, chargeable weight and equipment recommendation.
- Added regression tests for public pages, demo credentials, customer registration, live-map permissions and disabled simulation bypass.

## Render setup

The Blueprint uses one threaded Gunicorn worker so Socket.IO long-polling and normal HTTP requests work together. Attach a Render disk mounted at `/var/data`; uploaded evidence is saved under `/var/data/uploads`.

For scale beyond a demo, move the database to PostgreSQL and set Redis for cross-process Socket.IO/Celery operation.

## Known platform limitation

A browser PWA cannot guarantee continuous GPS transmission after the phone operating system suspends the browser in the background. The app sends live updates while the job is active and the PWA is running. A native Android/iOS driver app is required for guaranteed background tracking.
