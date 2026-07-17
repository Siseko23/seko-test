# Simplified Payment and Dispatch Repair

## Customer payment flow

The demo no longer requires EFT proof upload or Finance verification.

- EFT: customer confirms the booking reference, invoice becomes Paid, payment becomes Verified, and the booking becomes Awaiting Operations Review.
- 30-Day Account: approved customers with sufficient available credit are posted to account and released immediately.
- The booking reference is generated before payment and remains the shared reference throughout Operations, Dispatch, Driver, documents and delivery.

## Operations handoff

Every financially secured booking creates one open Operations task titled `Accept and assign booking <reference>`.

## Dispatch repair

`/supplier/dispatch` and `/operations/dispatch` now open a real unified Dispatch Board instead of redirecting away.

The board shows:

- Paid or approved-credit jobs awaiting Operations review
- Whether a compatible assignment candidate exists
- A direct Review & Assign action opening Job Oversight
- Assigned and active jobs with driver, horse and trailer details

Operations Job Oversight remains the authoritative acceptance and resource-assignment screen, preventing two competing assignment implementations.
