# Northstar cluster control plane

Northstar is a fictional Kubernetes v1.35 deployment used for the Rekha demo.

Production Kubernetes API Server depends on Production Etcd for persistent cluster state.
Platform Operations owns Production Etcd.
Control Plane Team owns Production Kubernetes API Server.

In this deployment, etcd stores the cluster's Kubernetes state. A proposed etcd maintenance window gives the release owner a reason to review downstream dependencies and notify their owners.

The storage relationship is adapted from [Kubernetes v1.35 Cluster Architecture](https://v1-35.docs.kubernetes.io/docs/concepts/architecture/#etcd) by the Kubernetes documentation contributors, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The deployment, teams, and change scenario are fictional.
