# Harbor Dispatch routing policy

**Synthetic fixture**

The Dispatch Planning team owns the routing policy for the fictional Harbor
Dispatch service. Shipment timers start when Dispatch accepts a shipment.

## Overflow routing

### Delay thresholds

Priority shipments move to the overflow queue after 12 minutes of delay.

| Shipment class | Delay threshold | Overflow queue |
| --- | --- | --- |
| Priority | 12 minutes | `harbor-priority-overflow` |
| Standard | 35 minutes | `harbor-standard-overflow` |

When a shipment crosses its threshold:

1. Record the delay in the dispatch log.
2. Move the shipment to the overflow queue shown above.
3. Notify Dispatch Operations.
