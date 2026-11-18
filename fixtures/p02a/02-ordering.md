# Ordering checkout dependency

**Synthetic fixture**

- **Source** - Ordering checkout runbook
- **Owner** - Checkout (Engineering)

In production, the Ordering service requests a legacy session token directly
from the Production Auth API before it confirms a checkout. If Ordering
cannot obtain the token, checkout confirmation pauses.
