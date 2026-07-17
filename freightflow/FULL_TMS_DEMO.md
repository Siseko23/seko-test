# FreightFlow Operations TMS — Integrated Demo

This build combines the existing working FreightFlow modules with the integrated single-company TMS layer.

## Included flows
- Customer booking with cubic volume, volumetric weight, chargeable weight, trailer recommendation and indicative pricing.
- Operations review/inbox, control tower, capacity, dispatch, fleet, trailers, maintenance, compliance and return-load modules.
- Driver job start, GPS tracking API, navigation link, cargo QR verification, and digital-signature/photo/both collection evidence.
- Existing delivery POD, signatures, photos, evidence packs and customer documents.
- EFT payments, 30-day credit applications, supporting document review and credit limits.
- Existing complaints, claims, incidents, invoices, reports and department-based operator access.

## Demo URLs
- `/tms/customer`
- `/tms/customer/book`
- `/tms/operations`
- `/tms/operations/live-map`
- `/tms/driver/jobs`
- `/tms/customer/credit`
- `/tms/finance/credit`

## Seed
Run:
```powershell
python seeds/seed.py
python seeds/seed_tms_demo.py
```

## Credentials
- Operations owner: `supplier1@movement.com` / `supplier123`
- Customer: `shipper1@movement.com` / `shipper123`
- Company admin: `admin@movement.com` / `admin1234`
- Drivers use the seeded driver accounts listed under Operations → Driver Logins.

## Demo limitation
Browser background GPS can be throttled by mobile operating systems. This demo streams GPS while the Driver PWA is active. A production build should use a native mobile foreground-location service, PostgreSQL/PostGIS, Redis and durable object storage.
