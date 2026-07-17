# Payment-First Booking and Job Oversight Update

## Customer flow

1. Complete the cargo-first booking wizard.
2. Review the calculated quote.
3. Select EFT or an approved 30-day account.
4. Secure payment/credit.
5. Booking enters `Awaiting Operations Review`.

Unpaid requests remain `Awaiting Payment` and do not enter the Operations Control Tower.

## Operations Job Oversight

Operations opens the paid booking and can:

- Accept and assign a driver, horse/vehicle and trailer in one action.
- Request more information.
- Reject the job with a reason.

The assignment validates company ownership and current availability. Successful assignment creates/updates `FleetAssignment`, generates the purchase order, reserves resources and sets the booking to `Driver Assigned`.

## Verification

- Customer login: passed
- Booking wizard submission: passed
- Quote checkout page: HTTP 200
- Demo EFT payment: passed
- Booking released to Operations: passed
- Operations Job Oversight: HTTP 200
- Driver + horse + trailer assignment: passed
- SQLAlchemy mapper configuration: passed
- Python compilation: passed
