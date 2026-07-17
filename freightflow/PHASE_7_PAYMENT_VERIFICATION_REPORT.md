# Phase 7 — Payment Verification

Implemented on top of Phase 6 only.

## Lifecycle

- EFT submitted with bank reference and proof
- CustomerPayment: Awaiting Verification
- Invoice: Payment Verification Pending
- Booking: Payment Verification Pending
- Finance verifies or rejects from `/tms/finance/payments`
- Verified payments release the booking to Operations
- Rejected payments return the booking to Awaiting Payment
- 30-day approved credit still releases immediately
- Instant EFT bypass is only available when `DEMO_MODE=true`

## Customer notification

The customer is notified after Finance verifies or rejects the EFT proof.
