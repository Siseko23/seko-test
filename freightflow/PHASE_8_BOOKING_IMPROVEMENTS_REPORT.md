# Phase 8 — Booking Improvements

Implemented on the Phase 7 baseline.

- Server-side booking drafts with autosave and resume
- Local-device fallback when autosave cannot reach the server
- Drafts centre and deletion
- Rebook from an existing shipment using `?rebook=<reference>`
- Multiple cargo line items
- Per-line quantity, packaging, dimensions, actual/volumetric/chargeable weight
- Per-line fragile, stackable and dangerous-goods flags
- UN number and dangerous-goods class fields
- Aggregated booking totals and equipment recommendation
- Expanded final review summary
- Cargo line items persisted in `booking_cargo_items`

Payment, Operations Inbox, assignment, tracking and documents logic were left unchanged.
