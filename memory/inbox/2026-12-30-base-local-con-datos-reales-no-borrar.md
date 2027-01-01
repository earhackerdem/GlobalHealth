---
date: 2026-12-30
status: open
---

**La base local tiene datos reales** (Earvin Saúl Pérez Ramos, 2026-12-30): tratarla como persistente.

- `scripts/test.sh` y `scripts/test-local.sh` ejecutan `docker compose down -v` y la borran: no correrlos en local.
- `pytest` es seguro (`backend/tests/conftest.py` solo acepta una base `*_test`). Los e2e de Playwright escriben en la
  base de desarrollo.
- Pendiente: respaldo (base **y** el `.env` con las claves, sin ellas lo cifrado no se lee) y, al actualizar el harness a
  0.8.0, `database.stage: persistent` y esos dos scripts en `blocked_commands`.
