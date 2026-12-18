---
date: 2025-11-11
tags: [incident]
---

# Postmortem: the 40 minute ingestion gap

Between 14:12 and 14:52 no documents were ingested. Cause: the queue consumer hit its
retry budget of four attempts during a broker failover and then stopped rather than backing
off. The alert fired at 800 queued messages, which was fifteen minutes too late.

Actions: retry budget raised to six with exponential backoff, alert threshold moved to 400,
and a dead-letter queue added. Owner: Priya. Due 2025-11-25.
