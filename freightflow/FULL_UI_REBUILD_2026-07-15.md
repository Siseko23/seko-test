# FreightFlow Operations — Full UI Rebuild

This build applies one shared visual system across the entire Flask application.

## Design system
- Deep navy application navigation
- White and light-grey workspaces
- FreightFlow red for primary actions
- Consistent status colours for active, completed, warning, blocked, reserved and overdue states
- Standard cards, forms, tables, alerts, buttons, maps and responsive layouts

## Coverage
- Public homepage
- Login and customer registration
- Customer dashboard and booking pages
- Customer shipments, tracking, documents, invoices, credit and complaints
- Operations Control Tower, inbox, customer jobs and dispatch
- Capacity, route planning, live map and return loads
- Horses, trailers, drivers, maintenance and compliance
- Driver PWA and delivery workflows
- Finance, credit control, complaints, reports, settings and departmental operator pages
- Standalone QR, waybill, scan and public-tracking screens

## Validation
- All Python modules compile successfully.
- 121 templates were included in the UI pass.
- Standalone templates receive the unified stylesheet directly; inherited templates receive it through their base template.
- Runtime Flask smoke testing requires installing the included requirements in the target virtual environment.
