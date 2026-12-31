---
date: 2026-12-31
---
# Revisión del PR #31 del harness y orden de lo pendiente

- Earvin Saúl Pérez Ramos (author) aprobó el #30 y notó que el #31 no tenía revisión adversarial.
- Se revisó: 15 hallazgos confirmados; una segunda ronda sobre los arreglos, 8 más. Aplicados; CI en verde. `make
  checks` del harness: 2 fallos de C-12 que ya estaban en `main`.
- Decisión de Earvin Saúl Pérez Ramos: **una aprobación es el mensaje entero** (mock, «sin mock», «plan aprobado»).
- Decisión de Earvin Saúl Pérez Ramos: los guardianes van al harness, no a configuración personal.

## Orden para retomar
1. Earvin Saúl Pérez Ramos mergea earhackerdem/harness#31 (abierto a esta fecha).
2. Revisión adversarial de las correcciones de C-37 que entraron en #30 sin revisar (propuesta del agente, sin
   respuesta todavía). Protegen la base local, que tiene datos reales.
3. Guardián de procesos en el harness (`memory/meta-improvements/2026-12-31-guardia-al-matar-procesos.md`, aceptado).
4. `make harness-update` en una rama nueva desde `main`: conflictos en `docs/tracks.md` y `scripts/track.py`; después
   `make install-hooks`. En `harness.json`: `database: {"stage": "persistent", "migrations":
   ["backend/app/alembic/versions/"]}`, `mock: {"paths": ["frontend/"]}` y `blocked_commands` para `scripts/test.sh`
   y `scripts/test-local.sh`. Comparar `project.mk` y las plantillas de memoria.
5. Cambio `perfil-sexo-obligatorio-cancer` (rama `feat/perfil-sexo-obligatorio-cancer`, sin push). Mock v1 aprobado;
   `design.md` sigue en DRAFT: falta «plan aprobado» en un mensaje solo. Con el harness nuevo, `design.md` necesita
   además `Screens: frontend/mock/revision-perfil-sexo-obligatorio-cancer.json` y puede hacer falta repetir
   «apruebo el mock perfil-sexo-obligatorio-cancer».
