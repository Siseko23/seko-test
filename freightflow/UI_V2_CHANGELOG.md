# FreightFlow UI v2

This build fixes the previous ineffective UI pass.

Visible verification marker: every rendered page displays a small `UI v2` badge at the bottom-right.

Changes:
- A new final-loaded stylesheet is injected into every HTML template containing a `<head>`.
- Existing dark inline styles are overridden with the navy, white, light-grey and red design system.
- Shared application chrome, cards, tables, forms, buttons, badges, maps, customer pages and driver pages are restyled.
- Base branding now reads FreightFlow Operations.

After replacing an older copy, hard-refresh the browser with Ctrl+F5 to clear cached CSS.
