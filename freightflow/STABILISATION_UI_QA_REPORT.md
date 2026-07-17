# FreightFlow Stabilisation and UI QA Package

This package is based on the Phase 10 end-to-end build and includes the stabilisation fixes completed during the portal review.

## Included repairs

- Development Socket.IO startup permits Werkzeug only when Flask debug mode is active.
- Department-specific permissions restored for Operations, Dispatch, Fleet, Maintenance, Compliance, Finance, Credit Control, Complaints and Management.
- Canonical `/operations/...` aliases enforce the same permission rules as their underlying routes.
- Canonical form aliases accept the HTTP methods required by Customer Credit, Customer Profile, Trailers, Maintenance and Settings forms.
- Added `/tms/driver/documents` and a responsive Driver Documents screen.
- Added Driver Documents to the authenticated Driver navigation.
- Added resilient shared form, table, Google autocomplete and mobile layout rules.

## Google Maps

The source retains Google Places and Directions integration. A real external request requires `GOOGLE_MAPS_API_KEY` in the runtime environment and the correct Google Cloud API/referrer restrictions.

## Verification performed for this package

- Python source compilation
- Jinja template parsing
- Flask application creation and route registration
- Archive integrity

Browser screenshot testing could not be completed in the tool environment because local browser access was blocked. Run the application locally and test with the configured Google key before production deployment.
