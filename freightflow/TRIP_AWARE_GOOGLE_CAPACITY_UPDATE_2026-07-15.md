# Trip-aware assignment, cargo capacity, and Google Maps update

## Customer booking
- Pickup and drop-off use Google Places Autocomplete when `GOOGLE_MAPS_API_KEY` is configured.
- Selected places store formatted address, city, latitude, longitude, and Place ID.
- Road distance and estimated duration are calculated from the selected locations.
- Backend geocoding and route lookup act as validation/fallback.
- The booking cannot proceed without valid coordinates and a calculated route.

## Cargo compatibility
Operations assignment now checks:
- actual/chargeable weight against payload capacity;
- cubic volume against trailer/vehicle CBM;
- conservative single-item length, width, and height loading envelopes;
- refrigerated, container, machinery, steel, and vehicle cargo against compatible equipment;
- horse/rigid configuration;
- roadworthy, maintenance, driver licence, PrDP, and vetting status.

## Trip-aware return assignments
- Active trips contribute projected destination and next-available time.
- A vehicle arriving within 200 km before the new pickup can be recommended as a return-trip candidate.
- Candidate cards show projected city, availability, deadhead distance, weight utilisation, volume utilisation, and match score.
- Assigning a return trip links the new booking through `next_booking_id` without releasing the current active trip.
- Drivers and trailers already used by other active trips are excluded from ordinary available combinations.

## Verification
- Python compilation passed.
- All Jinja templates parsed.
- Flask application created with 230 routes.
- Controlled Johannesburg return-trip scenario produced a compatible candidate.
- Over-volume cargo was rejected from the same trailer.

## Google Cloud requirements
Enable billing and the Maps JavaScript API, Places API, Geocoding API, and Distance Matrix API for the configured browser/server key. Add `http://127.0.0.1:5000/*`, `http://localhost:5000/*`, and the Render domain to allowed referrers where appropriate.
