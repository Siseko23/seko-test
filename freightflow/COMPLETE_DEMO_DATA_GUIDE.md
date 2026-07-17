# FreightFlow Complete Demo Dataset

Run `python seeds/seed_complete_demo.py` from the project root. This resets the
demo SQLite database and creates linked records for every major module.

## Main accounts

- Operations: `supplier1@movement.com` / `supplier123`
- Customer: `shipper1@movement.com` / `shipper123`
- Driver: `driver1@movement.com` / `driver123`
- Company Admin: `admin@movement.com` / `admin1234`

Department operators use password `operator123`:

- `ops.manager@movement.com`
- `dispatcher@movement.com`
- `fleet.manager@movement.com`
- `maintenance@movement.com`
- `compliance@movement.com`
- `finance@movement.com`
- `credit@movement.com`
- `complaints@movement.com`
- `management@movement.com`

## Seed coverage

The dataset includes customers, users and departments; bookings in multiple
statuses; volumetric and chargeable-weight calculations; quotes, POs and
invoices; horses, trailers and drivers; assignments, capacity and projected
locations; active tracking sessions and GPS trails; collection QR evidence;
digital signatures and signed-waybill photo alternatives; delivery POD packs;
maintenance and compliance records; EFT and 30-day payments; credit applications
with supporting documents; complaints, claims and incidents; departmental inbox
tasks; notifications and audit history.

The script is intentionally destructive for demo use: it resets the SQLite
records before seeding.
