# Form Layout Repair — 2026-07-15

## Root cause
The customer registration template reused the global `.grid` utility, which is a 12-column dashboard grid. Its fields did not declare column spans, so each input collapsed into a single narrow column.

## Corrections
- Added dedicated registration classes (`auth-form-grid`, `auth-form-section`, `auth-register-card`).
- Registration inputs now use a readable two-column desktop layout and one-column mobile layout.
- Full-width billing address retained.
- Increased input height and spacing.
- Added scrolling support for long registration forms.
- Kept the industrial Archivo/navy/red visual system.
- Added missing legacy grid span utilities for form and detail templates that use `span4` through `span12`.
- Updated stylesheet cache version to v5.

## Checks
- 121 Jinja templates parsed.
- Python compilation passed.
- Homepage, login, and registration returned HTTP 200.
- Registration structure and required form fields verified.
