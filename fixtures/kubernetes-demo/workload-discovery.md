# Northstar reporting runbook

Production Report Worker depends on Production CoreDNS to resolve the Ledger Service by name.
Data Applications owns Production Report Worker.

During the maintenance window, Data Applications verifies that a report job can resolve the Ledger Service and load the daily ledger.

The name lookup behavior is adapted from [Kubernetes v1.35 DNS for Services and Pods](https://v1-35.docs.kubernetes.io/docs/concepts/services-networking/dns-pod-service/#namespaces-of-services) by the Kubernetes documentation contributors, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The workload, team, and check are fictional.
