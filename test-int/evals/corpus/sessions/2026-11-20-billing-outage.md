---
title: Session 2026-11-20 billing outage
tags: [session, incident]
---
# Session 2026-11-20 billing outage
- [fact] Stripe webhook retries exhausted after the queue worker OOMed
- [decision] Added a dead-letter queue; runbook updated
- follows_up [[Runbook Billing Webhooks]]
