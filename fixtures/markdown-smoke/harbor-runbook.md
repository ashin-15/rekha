# Harbor Dispatch overflow runbook

**Synthetic fixture**

Dispatch Operations owns overflow recovery. The [routing policy](harbor-routing-v1.md)
defines when shipments enter the overflow queues.

## Replay an interrupted queue

Dispatch Operations runs `lagoon-replay` after pausing dispatch for the
affected queue. The recovery drill uses a batch limit of 25 shipments.

> Resume dispatch after the oldest shipment leaves the overflow queue.

- [x] Record the affected queue name.
- [ ] Pause dispatch for that queue.
- [ ] Run the replay and record the batch result.

### Example replay record

```json
{
  "action": "lagoon-replay",
  "queue": "harbor-priority-overflow",
  "batch_limit": 25
}
```
