# Phase 6 — Operations Inbox

## Scope

Implemented only the dedicated Operations Inbox on top of the Phase 5 Customer Documents build.

## New routes

- `/tms/operations/inbox`
- `/tms/operations/inbox/task/<task_id>/close`
- `/supplier/operations-inbox` compatibility redirect

## Queue sources

The Inbox combines persisted `OperationsTask` rows with live workflow exceptions derived from:

- Financially cleared bookings awaiting Operations review or assignment
- Active tracking sessions with stale GPS or overdue delivery
- Delivered bookings missing POD/evidence
- EFT payments awaiting verification
- Active trips approaching destination without a return load
- Open complaints and claims
- Compliance documents pending review, rejected, expired, or expiring soon
- Maintenance records currently blocking assets or due within seven days
- Credit-review tasks already created by the credit workflow

## Interface

- Total, critical, high-priority, and overdue summary cards
- Category tabs with live counts
- Priority filter
- Full-text search
- Direct action links
- Mark-closed control for persisted tasks
- Responsive desktop, tablet, and mobile layouts
- Control Tower preview now links into the complete Inbox

## Deliberately deferred

Phase 7 will implement the proper Finance verification lifecycle. The Phase 6 Finance items currently direct operators to the existing invoice area.

## Verification

- Python compilation passed
- Flask application created successfully
- Operations Inbox rendered successfully
- Category and priority filters rendered successfully
- Persisted task close action passed
- Legacy Operations Inbox redirect passed
- Control Tower rendered with the new unified queue
