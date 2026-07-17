# Google Places and Route Fix

- Corrected South African town extraction by preferring `postal_town` and `administrative_area_level_3` before locality/farm-area values.
- Added province and postal-code extraction.
- Address metadata is cleared whenever a verified address is edited.
- Booking cannot continue without verified pickup and delivery coordinates.
- Replaced the browser Distance Matrix request with DirectionsService road routing.
- Added explicit Google route status feedback instead of a misleading generic message.
- Added visual verified/error states and raised the Google suggestion dropdown above the application shell.
