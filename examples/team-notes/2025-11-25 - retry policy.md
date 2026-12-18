---
date: 2025-11-25
tags: [reliability]
---

# Retry policy, final

Six attempts, exponential backoff starting at 250 ms with a ceiling of eight seconds. After
six attempts the message goes to the dead-letter queue, and the on-call person gets a page.

The old policy was four attempts with no ceiling, which is what turned the broker failover
into a forty minute gap.
