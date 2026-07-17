# Phase 5 — Customer Documents Centre

## Scope

Implemented on top of the Phase 4 customer-tracking build only.

## Added

- Customer-wide `/shipper/documents` route.
- Aggregated customer document catalogue across every owned shipment.
- Document types:
  - Waybill / CMR
  - Proof of Delivery
  - Customer invoice
  - Complete PDF and ZIP service packs
  - Collection evidence
  - Delivery evidence
- Search by booking reference, route, document title or document detail.
- Filters by document type and availability.
- Available and pending states.
- Secure customer-owned POD/evidence download validation.
- Responsive document cards and summary metrics.
- Empty-filter state.
- Existing shipment-specific document hub retained.

## Security

- Every query is scoped to the authenticated customer's `shipper_id`.
- Delivery evidence downloads verify that the file belongs to the selected booking and customer.
- Missing evidence files return a user-facing error instead of exposing file paths.

## Verification

- Python AST/compilation passed.
- 238 Flask routes loaded.
- All Jinja templates loaded with zero errors.
- Customer login passed.
- `/shipper/documents` returned HTTP 200.
- Document filters returned HTTP 200.
- Phase 5 targeted tests added.

## Deferred

No Phase 6 Operations Inbox work was included in this phase.
