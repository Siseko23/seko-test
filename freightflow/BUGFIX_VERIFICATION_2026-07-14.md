# FreightFlow Nexus bug-fix verification

Fixes applied:

- Resolved `FleetAssignment.booking` ambiguity by explicitly binding `booking_id` and `next_booking_id` to separate SQLAlchemy relationships.
- Separated the supplier compliance documents template from the shipment document hub.
- Restored `/supplier/documents` as the compliance-document screen.
- Moved shipment evidence UI to `supplier/booking_documents.html` and updated its route.
- Added supplier regression smoke tests.

Verification performed:

- Python compilation completed.
- SQLAlchemy mapper configuration and database table creation completed.
- Existing evidence-pack tests passed.
- Supplier static-page regression tests passed.
- Supplier booking-document page test passed.
- All no-argument supplier GET routes were checked for server errors.

Result: 4 automated tests passed; supplier static route failures: 0.
