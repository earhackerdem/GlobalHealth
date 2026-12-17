---
date: 2026-12-08
---
# mock-primero: feedback en el mock, catálogos primero y aprobación con huella

**Quién:** Saúl Pérez (author) pidió el flujo "producto primero" (FDE) y aprobó el plan («plan approved»).

**Qué se hizo:** `scripts/mock-feedback.py` (capa de revisión inyectable en cualquier mock), `make mock-feedback` y
`make mock-aprobar` en `project.mk`, la exigencia en `scripts/track.py check` (carril `mvp`), las reglas nuevas de
`make design-prompt`, el paso 6 de `/product-discovery` y `docs/tracks.md`. Mock del producto completo en
`product/prototipos/producto-completo.html`.

**Verificación:** 14/14 pruebas; regresión del C-21 del template con 1 diferencia esperada; pasada exploratoria con
Playwright en escritorio y celular (evidence.md).

**Deuda:** los archivos del harness quedan bifurcados hasta cosecharlos al template (meta-mejora del mismo día).
