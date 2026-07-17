# Phase 4 — Customer Tracking

Implemented on top of the Phase 3 Driver Accounts build.

## Added

- `/shipper/tracking` customer tracking centre.
- Active, delivered, attention and all-shipment filters.
- `/shipper/tracking/<reference>` customer-safe shipment tracking detail.
- Milestone timeline from request through delivery.
- ETA, last-update and delay messaging.
- Google route map with pickup, delivery and current shipment position.
- A text route fallback when the Maps key or route coordinates are unavailable.
- 15-second authenticated polling fallback.
- `/shipper/api/tracking/<reference>` API that excludes driver speed, heading, other vehicles and internal return-load information.
- Legacy `/shipper/booking/<reference>/track` redirect preserved.
- Customer dashboard and navigation links repaired.
- Track action added to My Bookings for eligible lifecycle stages.

## Customer privacy

The customer view intentionally does not expose:

- Driver phone number
- Exact speed or heading
- Other fleet assets
- Internal capacity
- Return-load plans
- Fleet utilisation

## Deferred

Phase 4 does not change the Driver GPS collection mechanism, customer Documents Centre, Operations Inbox, or payment verification. Those remain in later phases.
