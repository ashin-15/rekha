---
title: Harbor Dispatch incident review
incident: HD-204
date: 2026-10-14
tags: [dispatch, queue, synthetic]
---

# Harbor Dispatch incident review

**Synthetic fixture**

The Côte Pier scanner sent duplicate pickup events for 14 shipments. The
dispatch queue recovered at **09:22 UTC** after Operations paused intake
and replayed the affected batch.

## Timeline

- **09:10 UTC** - The Côte Pier scanner reconnects and resends pickup events.
- **09:13 UTC** - Dispatch Operations pauses intake for the affected queue.
- **09:22 UTC** - The last affected shipment leaves the queue.

## Follow-up

- Dispatch Planning will add a scanner reconnect drill to the November review.
- Dispatch Operations will record the batch ID in future incident timelines.
