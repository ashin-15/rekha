# Northstar service discovery

Production CoreDNS depends on Production Kubernetes API Server for updates to Kubernetes Service records.
Cluster Networking owns Production CoreDNS.

CoreDNS watches Service objects through the Kubernetes API and publishes DNS records for them. With cluster DNS enabled, Pods can look up Services by name.

Adapted from [Kubernetes v1.35 Service](https://v1-35.docs.kubernetes.io/docs/concepts/services-networking/service/#dns) by the Kubernetes documentation contributors, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Northstar and Cluster Networking are fictional.
