# Cargo-First Customer Booking Wizard

Implemented the agreed four-step customer booking sequence:

1. Cargo type and cargo information
2. Pickup and drop-off addresses
3. Pickup/delivery schedule and commodity requirements
4. Review and book

## Included

- Adaptive cargo-type selection
- Description, quantity, packaging and dimensions
- Live volume, volumetric weight and chargeable weight
- Automatic trailer/equipment recommendation
- Pickup/drop-off company, contact and instruction fields
- Pickup date and time, delivery date and service level
- Fragile, stackable, refrigerated, dangerous-goods, upright, no-double-stack, high-value, waterproof-cover, forklift and tail-lift requirements
- Final review summary before submission
- Legacy customer booking links redirected to the new TMS wizard
- Existing booking route and ShipmentIntelligence persistence preserved

## Verification

- Python compilation passed
- Flask application startup passed
- Homepage HTTP 200
- Customer login passed
- Booking wizard HTTP 200
