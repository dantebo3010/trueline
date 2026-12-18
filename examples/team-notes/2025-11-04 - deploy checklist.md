---
date: 2025-11-04
tags: [deploy, runbook]
---

# Deploy checklist

The deploy window is Tuesday 10:00 to 12:00 IST. Anything outside it needs Ravi's approval.

Steps: freeze merges, tag the release, run the migration with `--dry-run` first, then the
worker before the API. The health endpoint is `GET /healthz` and it must answer 200 for two
consecutive minutes before the load balancer is switched.

Rollback is the previous tag plus the down migration. The database snapshot from 06:00 is
the floor: we cannot roll back past it.
