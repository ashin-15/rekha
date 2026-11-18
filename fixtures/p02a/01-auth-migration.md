# Production Auth API migration decision

**Synthetic fixture**

- **Source** - Identity Platform migration decision
- **Owner** - Identity Platform (Engineering)

The Production Auth API will stop issuing legacy session tokens during the
planned cutover. Production consumers that still request legacy tokens must
move to the new token flow before the cutoff. The Sandbox Auth API keeps its
legacy token flow for test accounts during this change.
