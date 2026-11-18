# P02a Auth API migration story

**Synthetic scenario**

Identity Platform plans to stop issuing legacy session tokens from the
Production Auth API. The release coordinator wants to know which production
workflows may be affected and which teams should verify them before cutover.
The expected paths describe possible impact supported by the passages.

## Expected paths

Read each arrow from the changed service to a service that depends on it.
Support is reached through Invoicing.

1. **Production Auth API → Ordering (direct).** Ordering requests a legacy
   token before confirming checkout. Checkout should verify that orders can
   still be confirmed using the new token flow.
   [Migration decision](../../fixtures/p02a/01-auth-migration.md) ·
   [Ordering runbook](../../fixtures/p02a/02-ordering.md)
2. **Production Auth API → Invoicing (direct) → Support Console (indirect).**
   Invoicing requests a legacy token before serving invoice status. The
   Support Console relies on Invoicing for that status. Billing Operations
   should verify that invoice status remains available, and Billing Support
   should verify the lookup from the agent console.
   [Migration decision](../../fixtures/p02a/01-auth-migration.md) ·
   [Invoice lookup runbook](../../fixtures/p02a/03-invoicing.md) ·
   [Billing support playbook](../../fixtures/p02a/04-support.md)

## Scope decoy

The sandbox Ordering service also requests a legacy session token. Its
dependency ends at the Sandbox Auth API, whose behavior stays in place for
test accounts during the production cutover. Exclude sandbox Ordering from
the production impact paths even though the service names and token terms
match the production story.
[Migration decision](../../fixtures/p02a/01-auth-migration.md) ·
[Sandbox rehearsal notes](../../fixtures/p02a/05-sandbox-ordering.md)
