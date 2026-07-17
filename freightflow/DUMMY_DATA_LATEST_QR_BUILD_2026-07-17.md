# Dummy Data Added to Latest QR Scanning Build

The packaged SQLite database was reset and populated using `seeds/seed_complete_demo.py` while preserving the driver collection and delivery QR scanning implementation.

## Packaged record counts

- Users: 46
- Customers: 10
- Operations companies: 6
- Drivers: 27
- Horses / powered vehicles: 22
- Trailers: 12
- Bookings: 80
- Fleet assignments: 16
- Tracking sessions: 4
- Tracking points: 48
- Shipment calculations: 80
- Collection evidence records: 10
- Delivery evidence records: 8
- Invoices: 29
- Purchase orders: 29
- Customer payments: 12
- Credit applications: 5
- Credit documents: 35
- Maintenance records: 14
- Complaints / claims: 6
- Operations tasks: 9
- Notifications: 202

## Demo accounts

- Customer: `shipper1@movement.com` / `shipper123`
- Operations: `supplier1@movement.com` / `supplier123`
- Driver: `driver1@movement.com` / `driver123`
- Admin: `admin@movement.com` / `admin1234`
- Department operators: listed department email / `operator123`

Anele Dube is present as a seeded driver and is linked to `supplier1.driver2@movement.com`.

## Validation

- Seed script completed successfully.
- Python compilation completed successfully.
- QR scanner templates remain present for collection and delivery.
- A focused pytest run started and passed four tests before exceeding the execution time limit, so the full selected test group was not completed in this environment.
