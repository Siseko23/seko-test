# Notifications and Demo Fleet Update

## Notification UI
- Rebuilt notification dropdown as a structured command feed.
- Added clear unread states, type-specific icons, timestamps, empty state, responsive mobile behavior, and working mark-read interactions.
- Added realistic customer and department-operator notifications.

## Customer demo accounts
All customer accounts use password `shipper123`:
- shipper1@movement.com — Ubuntu Retail Group
- shipper2@movement.com — Cape Fresh Produce
- shipper3@movement.com — JHB Steel & Materials
- shipper4@movement.com — Ntombi Dlamini Trading
- shipper5@movement.com — Savannah Mining Supplies
- shipper6@movement.com — Lucky Sithole Transport
- shipper7@movement.com — BuildMax Construction
- shipper8@movement.com — Mzanzi Cold Chain Foods
- shipper9@movement.com — Eastern Cape Auto Parts
- shipper10@movement.com — Highveld Industrial Supply

## Operations fleet
The single Operations company and all permitted department operators share the same complete fleet catalogue.

Powered vehicle/equipment categories:
- Bakkie / LDV
- Panel Van
- 4-Ton Rigid
- 5-Ton Rigid
- 8-Ton Rigid
- Curtainsider
- Tautliner
- Superlink
- Refrigerated
- Flatbed
- Lowbed
- Skeletal Trailer

Separate trailer categories:
- Superlink
- 12m Tautliner
- Flatbed
- Skeletal Trailer
- Refrigerated
- Lowbed
- Curtainsider
- Box Trailer
- Tanker
- Car Carrier
- Side Tipper

## Historical data
- 80 bookings total
- 41 delivered/cancelled historical bookings
- 24 invoices and purchase orders
- 15 fleet assignments
- 5 active tracking sessions

Run a clean reseed with:

```powershell
python seeds\seed_complete_demo.py
```
