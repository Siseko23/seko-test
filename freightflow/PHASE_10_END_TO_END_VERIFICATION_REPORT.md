# Phase 10 — End-to-End Frontend Workflow Verification

## Scope

Phase 10 validates the integrated customer, Finance, Operations, Driver, tracking, documents, and trip-chain workflow created in Phases 1–9.

## Verified primary lifecycle

1. Customer submits EFT proof for an Awaiting Payment booking.
2. Booking changes to Payment Verification Pending.
3. Finance verifies the payment.
4. Booking changes to Awaiting Operations Review and enters the Operations queue.
5. Operations obtains ranked assignment candidates.
6. Operations assigns driver, horse, and trailer.
7. Booking changes to Driver Assigned and appears in the assigned Driver PWA.
8. Driver starts the job and tracking becomes Active.
9. Driver validates cargo QR and submits collection evidence.
10. Booking changes to Collected.
11. Driver departs collection and booking changes to In Transit.
12. Driver submits POD, delivery images, receiver signature, driver signature, and GPS coordinates.
13. Booking changes to Delivered.
14. Tracking session closes as Completed / Delivered.
15. Fleet assignment closes as Completed.
16. Assets are released when no next chained trip exists.
17. Customer Tracking detail renders the delivered shipment.
18. Customer Documents Centre contains the shipment reference and available evidence.

## Verified chained-trip lifecycle

- A reserved return trip remains Driver Assigned.
- It cannot start before the predecessor is completed.
- Completing the preceding trip activates the next FleetAssignment.
- Horse, trailer, and driver remain reserved instead of being released.
- The next trip becomes startable in the Driver PWA.

## Stability repair included

`ensure_demo_accounts()` was made idempotent for the two guaranteed demo drivers. It now repairs an existing driver found by ID number when user links have changed, preventing duplicate ID-number failures during repeated startup and test runs.

## Automated tests

The updated `tests/test_end_to_end_single_company_flow.py` follows the current Finance verification workflow rather than the obsolete instant-EFT behavior.

Targeted integrated verification:

- Customer Tracking: passed
- Customer Documents: passed
- Operations Inbox: passed
- EFT verification and rejection: passed
- Booking drafts and multi-line cargo: passed
- Canonical route consolidation: passed
- Full payment-to-delivery workflow: passed
- Chained return-trip activation: passed

Total targeted tests: 16 passed.

## Known technical warnings

The tests still report non-blocking deprecation warnings for `datetime.utcnow()` and SQLAlchemy `Query.get()`. The SQLite test teardown also reports an existing circular foreign-key warning between bookings and quotes. These did not fail the tested workflows but should be modernized in a future technical-debt phase.
