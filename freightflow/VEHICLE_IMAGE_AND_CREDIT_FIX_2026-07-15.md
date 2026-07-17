# Vehicle image and customer dashboard fix

- Removed all vehicle-specific image tags from Jinja templates.
- Deleted `app/static/img/vehicles`.
- Added neutral truck asset placeholders using Iconify.
- Fixed the customer dashboard Outstanding Invoices metric to use `ShipperProfile.credit_used`.
- This avoids the invalid `CreditApplication.outstanding_balance` attribute that caused the Jinja exception.
