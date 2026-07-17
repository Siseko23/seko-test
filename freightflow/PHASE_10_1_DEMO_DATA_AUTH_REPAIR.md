# Phase 10.1 — Demo Data and Authentication Repair

The bundled SQLite database was rebuilt from the complete demo seed and then
normalised for the single-company Operations TMS.

## Verified accounts

- Company Admin: `admin@movement.com` / `admin1234`
- Operations Owner: `supplier1@movement.com` / `supplier123`
- Customers 1–10: `shipper1@movement.com` through `shipper10@movement.com` / `shipper123`
- Drivers 1–27: `driver1@movement.com` through `driver27@movement.com` / `driver123`
- Department operators: listed department email / `operator123`

## Department operator emails

- Operations: `ops.manager@movement.com`
- Dispatch: `dispatcher@movement.com`
- Fleet: `fleet.manager@movement.com`
- Maintenance: `maintenance@movement.com`
- Compliance: `compliance@movement.com`
- Finance: `finance@movement.com`
- Credit Control: `credit@movement.com`
- Complaints: `complaints@movement.com`
- Management: `management@movement.com`

## Dataset summary

- 10 customers
- 27 drivers, all linked to Driver PWA accounts
- 29 powered fleet assets attached to the single Operations company
- 12 trailer types/assets
- 80 historical/current bookings
- 38 invoices and purchase orders
- Tracking, complaints, maintenance, credit, notification, and evidence records

## Demo credentials page

In development, visit `/auth/demo-credentials`. In production this page is
hidden unless `DEMO_MODE=true` is explicitly configured.

The startup process is idempotent and repairs documented passwords and profile
links each time the app starts.
