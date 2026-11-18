# Support invoice lookup dependency

**Synthetic fixture**

- **Source** - Billing support playbook
- **Owner** - Billing Support (Support)

When an agent opens invoice status in the production Support Console, the
console gets the status from the production Invoicing service. If Invoicing
cannot provide a status, the agent has to defer the lookup.
