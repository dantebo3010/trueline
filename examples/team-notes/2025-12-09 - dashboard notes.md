---
date: 2025-12-09
tags: [dashboards]
---

# What the dashboard should show

Four numbers on the first screen: documents ingested today, the ingestion lag p95, failed
ingestions, and search latency p95. Everything else is a click away.

The lag number is the one people ask about. It is measured from document creation time to
the document being searchable, not to the database write, because the second number flatters
us.
