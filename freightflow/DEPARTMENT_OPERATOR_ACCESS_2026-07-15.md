# Department Operator Access

FreightFlow Operations now supports internal operator accounts restricted by department.

## Departments
- Company Admin
- Operations
- Dispatch
- Fleet
- Maintenance
- Compliance
- Finance
- Credit Control
- Customer Service / Complaints
- Management / Reporting

## Security
- Navigation is filtered by permission.
- Backend routes enforce permissions even when a user types a URL manually.
- The main Operations company account retains full access.
- Internal operators share the single logistics-company profile but cannot enter unrelated departments.
- Account creation and deactivation are limited to the Company Admin.

## Demo operator accounts
All new demo operator accounts use password `operator123`.

- ops.manager@movement.com
- dispatcher@movement.com
- fleet.manager@movement.com
- maintenance@movement.com
- credit@movement.com
- management@movement.com

Existing departmental accounts remain available for Finance, Compliance, and Customer Service.
