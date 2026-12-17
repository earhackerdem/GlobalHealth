# Proposal

**Origin:** request — Saúl Pérez, 2026-12-17: que el mock sea el producto mismo, para no mantener un HTML aparte.
Primer caso: la pantalla `resumen-medico` de `product/prototipos/producto-completo.html`.

**Triage:** un cambio (toca `frontend/`, scripts y la aprobación del mock), 2026-12-17.

## Why
`mock-primero` (PR #51) dio feedback por sección y aprobación, pero sobre un HTML suelto: lo aprobado hay que volver a
construirlo en React y desde ese momento hay dos pantallas que mantener. Si el mock es la pantalla real con la red
simulada, lo que se aprueba es lo que se termina.

## What Changes
- Modo mock del frontend (`VITE_MOCK=1`, `make front-mock`, puerto 5174): handlers de MSW corriendo como middleware del
  dev server de Vite, con fixtures ficticios y sesión sembrada.
- Pantalla real `/resumen` ("Resumen para tu médico") con entrada en el sidebar.
- La capa de `scripts/mock-feedback.py` aprende a funcionar sobre una SPA y se inyecta solo en modo mock.
- Aprobación de una pantalla de la app: commit + huella del código de la pantalla + screenshots
  (`make mock-aprobar-app`).
- `make build-check`: falla si el build de producción contiene MSW, fixtures o la capa.
- El HTML suelto queda solo para variantes desechables.

## Out of scope
Backend del resumen y de compartir, tests de la pantalla (después de aprobar la UI), demo pública, cosecha al template.

## Capabilities

### New Capabilities
- `platform/mock-en-la-app`: revisar y aprobar pantallas reales con la red simulada.

### Modified Capabilities
Ninguna.
