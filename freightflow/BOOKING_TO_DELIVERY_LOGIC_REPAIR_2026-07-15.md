# Booking-to-Delivery Logic Repair

This build keeps the latest Google Places and trip-aware assignment UI, while restoring the proven v3 operational lifecycle.

## Unified lifecycle

1. Customer completes booking and secures EFT or approved credit.
2. Booking is released to Operations as `Awaiting Operations Review`.
3. Operations accepts and assigns a compatible driver, horse and trailer.
4. Immediate jobs become `Driver Assigned`; chained return jobs remain `Return Trip Reserved` until the current trip is delivered.
5. Driver starts the job, which creates an active tracking session and changes the booking to `Navigating to Collection`.
6. Driver must provide the correct cargo QR, cargo count/condition and the selected collection evidence method.
7. Collection becomes `Collected`; the driver explicitly starts the delivery leg to move it to `In Transit`.
8. Delivery requires receiver name, GPS, POD, receiver signature and driver signature.
9. Delivery closes the tracking session, records evidence, prepares the finance/service-pack workflow and releases assets.
10. When a return trip was reserved, delivery activates that next booking instead of releasing the same driver, horse and trailer.

## Key corrections

- Removed the duplicate simplified TMS driver workflow from normal navigation.
- Driver links now use the proven Driver PWA backend.
- Added an explicit Start Job action before collection.
- Collection no longer jumps directly from navigation to `In Transit`.
- Cargo QR and collection evidence are mandatory.
- Added a separate `Collected -> In Transit` action.
- Delivery closes the live tracking session.
- Trailer availability is released after delivery, not only the horse.
- Reserved return trips are activated after the preceding delivery.
- Driver and customer notifications are generated at operational milestones.

## Automated verification

`tests/test_end_to_end_single_company_flow.py` covers:

- EFT payment release
- Operations candidate selection and assignment
- Driver job start and tracking session
- QR/evidence collection
- Transit start
- POD/signature/GPS delivery
- Tracking-session closeout
- Return-trip activation

Result: 2 tests passed.
