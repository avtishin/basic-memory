---
title: ADR-002 Postgres for production
tags: [adr, database]
---
# ADR-002 Postgres for production
- [decision] Production uses Postgres; SQLite stays the local default
- [fact] Testcontainers covers the Postgres path in CI
- relates_to [[ADR-001 Static token for hosted auth]]
