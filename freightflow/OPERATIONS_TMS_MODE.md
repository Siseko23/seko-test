# FreightFlow Operations (Single-Company TMS)

This build converts the supplier workspace into the logistics company Operations workspace.

## Roles
- Customer/Shipper: requests shipments, accepts company quotes, tracks loads, receives invoices.
- Operations: combined operations and company administration access.
- Driver: receives work, updates tracking and submits POD evidence.

The database retains the internal `supplier` role and supplier profile names for backwards compatibility, while the product UI presents them as Operations.
