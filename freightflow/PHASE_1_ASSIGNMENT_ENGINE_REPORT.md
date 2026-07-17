# Phase 1 — Assignment Engine Repair

## Scope

Only the assignment engine and Job Oversight workflow were changed in this phase.

## Implemented

- Added full eligible and rejected combination analysis.
- Job Oversight now explains exactly why combinations fail.
- Maintenance checks distinguish active/unsafe work from harmless future scheduled work.
- Prevented driver and vehicle double-booking from both FleetAssignment and legacy direct Booking links.
- Preserved payload, cubic-volume, cargo type, dimension, roadworthy, licence, PrDP, vetting, schedule and 200 km projected-location checks.
- Return-trip assignments keep the standard `Driver Assigned` booking status so they remain visible in the Driver PWA.
- Added an idempotent baseline demo combination:
  - Driver: Sipho Dlamini (`driver2@movement.com` / `driver123`)
  - Horse: ND 456-789
  - Trailer: TRL-SUP-001 Superlink
- Added responsive rejected-candidate diagnostics to Job Oversight.

## Verified frontend acceptance path

1. Paid booking created in `Awaiting Operations Review`.
2. Operations login succeeded.
3. Job Oversight rendered eligible and rejected combinations.
4. Operations accepted and assigned the selected combination.
5. Booking became `Driver Assigned`.
6. Driver 2 login succeeded.
7. The newly assigned booking appeared in the Driver PWA.

## Verification results

- Python compilation: passed
- Jinja templates parsed: 122
- Jinja errors: 0
- Phase 1 end-to-end smoke test: passed
- Driver PWA visibility after assignment: passed

## Deliberately deferred

The following belong to later phases and were not expanded here:

- Full chained-return-trip data model redesign
- Every seeded driver account
- Customer Tracking
- Customer Documents Centre
- Operations Inbox
- EFT finance verification
- Booking drafts and multi-line cargo
- Route namespace consolidation
