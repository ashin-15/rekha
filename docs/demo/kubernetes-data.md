# Kubernetes change demo data

Use this five-file corpus to show how Rekha turns operational documents into cited answers, dependency paths, and reviewable findings. Northstar is a fictional Kubernetes v1.35 deployment. The first three files adapt public Kubernetes documentation and cite the original sections. The last two are fictional internal records that deliberately disagree.

## Upload the data

Follow the [live demo setup](README.md#start-the-live-demo) to start PostgreSQL, the API, the worker, and the live workbench. Skip the P05 seed for this walkthrough. Connect with the Engineering credential and upload each file from **Knowledge Hub** as Markdown. Wait for **Import complete** after each upload.

| Upload | Source key | Evidence |
| --- | --- | --- |
| [Control plane](../../fixtures/kubernetes-demo/control-plane.md) | `northstar-control-plane` | The API server uses etcd to store cluster state. [Kubernetes cluster architecture](https://v1-35.docs.kubernetes.io/docs/concepts/architecture/#etcd) |
| [Service discovery](../../fixtures/kubernetes-demo/service-discovery.md) | `northstar-service-discovery` | CoreDNS watches Kubernetes Service objects. [Kubernetes Service DNS](https://v1-35.docs.kubernetes.io/docs/concepts/services-networking/service/#dns) |
| [Reporting runbook](../../fixtures/kubernetes-demo/workload-discovery.md) | `northstar-workload-discovery` | A fictional worker uses DNS to resolve a Service by name. [Kubernetes DNS for Services and Pods](https://v1-35.docs.kubernetes.io/docs/concepts/services-networking/dns-pod-service/#namespaces-of-services) |
| [Inventory policy](../../fixtures/kubernetes-demo/inventory-policy.md) | `northstar-inventory-policy` | Fictional 15-minute refresh interval |
| [Inventory runbook](../../fixtures/kubernetes-demo/inventory-runbook.md) | `northstar-inventory-runbook` | Fictional 30-minute refresh interval |

The Kubernetes documentation is published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each adapted file includes its source and identifies the fictional details. The questions below use OpenAPI `0.1.0` with the default extractive answerer.

## Walk through the evidence

1. In **Ask Rekha**, choose **Ask a question** and ask “What does CoreDNS watch?” Open the citation and show the passage about watching Service objects through the Kubernetes API. Ask “Who owns Production Etcd?” to show the fictional team, Platform Operations.
2. In **Impact Studio**, select `Production Etcd`. Enter `Schedule etcd maintenance.` as the proposed change. Choose **Production**, the current UTC time after indexing, and **3** hops. The direct dependent is `Production Kubernetes API Server`. The indirect dependents are `Production CoreDNS` and `Production Report Worker`, in that order. Open a dependency citation and an owner citation.
3. In **Knowledge Health**, filter to conflicts. Compare the 15-minute policy and the 30-minute runbook. Record a review with the reason `Confirm the approved refresh interval with Platform Operations.` Refresh the findings to see the persisted review.
4. In **Ask Rekha**, choose **Ask a question** and ask “What is Northstar's annual infrastructure budget?” The corpus has no evidence for an answer, so Rekha abstains.

## Verification

On a disposable PostgreSQL database, the OpenAPI `0.1.0` implementation
indexed all five files. Search returned evidence, the two walkthrough
answers resolved their citations, the budget question abstained, and the
impact trace returned one direct and two indirect paths. Both conflict
citations resolved and the review persisted across API requests. These
checks used the API and indexing worker. The browser walkthrough remains
unverified for this corpus.
