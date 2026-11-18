# Invoice lookup dependency

**Synthetic fixture**

- **Source** - Invoice lookup runbook
- **Owner** - Billing Operations (Finance)

In production, the Invoicing service requests a legacy session token
directly from the Production Auth API before it serves invoice status.
When token issuance fails, Invoicing reports that invoice status is
unavailable.
