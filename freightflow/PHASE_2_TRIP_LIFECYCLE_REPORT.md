# Phase 2 — Trip Lifecycle and Return-Trip Engine

## Scope

Phase 2 was implemented on top of the Phase 1 assignment-engine build only. Customer Tracking, Documents, payment verification, route consolidation, and other later phases were deliberately left unchanged.

## Implemented

- Removed `Return Trip Reserved` from booking lifecycle logic.
- Added trip-chain metadata to `FleetAssignment`:
  - `previous_assignment_id`
  - `sequence_number`
  - `is_return_trip`
  - `chain_status`
  - `activated_at`
  - `completed_at`
- Added SQLite schema-guard migration and legacy chain normalization.
- Return/future jobs keep `Booking.status = Driver Assigned`.
- Reserved future trips are separated from the vehicle's current active assignment.
- A vehicle with a reserved future trip cannot receive a second chained trip.
- Driver cannot start a reserved trip until the predecessor assignment is completed.
- Completing delivery marks the current assignment `Completed` and activates the reserved next assignment automatically.
- Driver, horse, and trailer remain reserved when a chained next trip exists.
- Assets are released only when no next trip is planned.
- Driver PWA now separates:
  - Current jobs
  - Upcoming / return trips
- Upcoming job details explain which previous booking must finish first.
- Added Operations Fleet Timeline at `/tms/operations/fleet-timeline`.
- Updated the legacy Return Loads action to create a real reserved `FleetAssignment` and assign the same driver, horse, and trailer.
- Updated normal legacy dispatch assignments with Phase 2 chain metadata.

## Lifecycle

```text
Current trip: Active
→ Return trip assigned: Reserved / Driver Assigned
→ Driver delivers current trip
→ Current assignment: Completed
→ Next assignment: Active / Driver Assigned
→ Driver receives activation notification
→ Driver can start next trip
```

## Validation

- Python compilation passed.
- 123 Jinja templates parsed with 0 syntax errors.
- Flask application loaded 233 routes.
- New Phase 2 database columns mapped successfully.
- Targeted Phase 2 and booking-to-delivery tests: 4 passed.
- Tests confirmed:
  - Reserved trip is visible but blocked before predecessor completion.
  - Delivery activates the next trip.
  - Assignment chain statuses change correctly.
  - Driver home separates current and upcoming work.
  - Existing payment → assignment → collection → transit → delivery flow still passes.

## Deferred

The following remain for later phases:

- Every seeded driver login (Phase 3)
- Customer Tracking (Phase 4)
- Customer Documents Centre (Phase 5)
- Operations Inbox (Phase 6)
- Finance verification workflow (Phase 7)
- Drafts and multi-line cargo (Phase 8)
- Route/terminology consolidation (Phase 9)
- Complete browser automation (Phase 10)
