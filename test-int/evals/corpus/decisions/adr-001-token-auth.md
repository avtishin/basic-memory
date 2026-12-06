---
title: ADR-001 Static token for hosted auth
tags: [adr, auth]
---
# ADR-001 Static token for hosted auth
- [decision] One static bearer token from BASIC_MEMORY_AUTH_TOKEN protects the hosted surface
- [constraint] Fail closed on public binds without a token; no insecure opt-out
- relates_to [[ADR-002 Postgres for production]]
