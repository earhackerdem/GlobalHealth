---
date: 2026-12-08
status: applied
---
Llevar mock-primero al template: capa de revisión del mock, orden catálogos → convergencia y aprobación con huella

**Why:** Saúl Pérez lo quiere en el harness base para todos los proyectos (flujo FDE). Probado aquí en
openspec/changes/mock-primero (14/14, pasada exploratoria).
**Where it lives:** template `earhackerdem/harness`, rama `improve/`: `scripts/mock-feedback.py` y su prueba (en
inglés), targets `mock-feedback`/`mock-aprobar` en el Makefile del template (aquí viven en `project.mk`),
`scripts/track.py`, `scripts/design-prompt.py`, `/product-discovery` paso 6, `docs/tracks.md`; actualizar el fixture
«mvp ready» de `changes/C-21-carriles-mvp-y-calidad/check.sh` con un mock aprobado.

[2026-12-21 · Applied upstream: earhackerdem/harness 0.5.13, PR #27 (C-34).]
