# Proposal

**Origin:** Saúl Pérez (author), 2026-12-08: un flujo "producto primero" (Forward Deployed Engineer). Se pide algo,
el harness muestra el mock del producto tal como se espera que quede, se recibe feedback en el mismo HTML, se itera,
y solo con el mock aprobado empieza el desarrollo robusto (tests, gates). Se prueba aquí y después se sube al
template con `make harness-harvest`.

**Triage:** un cambio al harness dentro de este repo (scripts, skill, docs). No toca `code` del producto.

## Why
El carril `mvp` (0.5.12) ya tiene un mock navegable (`/product-discovery` paso 6) y defiere los gates de tests. Le
faltan cuatro cosas que Saúl pidió:
1. **Feedback dentro del mock, por sección**: hoy el feedback se escribe en el chat sin referencia a la pantalla.
2. **Orden de construcción**: primero los catálogos (CRUDs), después las pantallas donde esos datos convergen
   (asignar materias a mentores). El mock debe decir qué datos hacen falta antes de cada pantalla.
3. **Origen de los datos**: qué es simulado y qué es real, visible en el mismo mock.
4. **Aprobación registrada**: hoy "aprobado" vive solo en el chat; `make track-check` solo pide que exista un mock.

## What Changes
- Script nuevo `scripts/mock-feedback.py`: inyecta en cualquier mock HTML una capa de revisión (feedback por sección,
  versión y cambios, orden de captura, origen de datos, botones de copiar feedback y de aprobar). Funciona con mocks
  hechos por el agente o por herramientas externas, con solo marcar las secciones con atributos `data-*`.
- `make mock-feedback FILE=…` y `make mock-aprobar FILE=… APROBADO_POR=…` (registro `<slug>.aprobado.md`).
- `make track-check` en el carril `mvp`: exige un mock aprobado cuyo contenido no cambió desde la aprobación.
- `/product-discovery` paso 6 y `docs/tracks.md`: producto completo, catálogos primero, ciclo de feedback.
- `make design-prompt`: las reglas del prompt incluyen las marcas `data-*` y el orden catálogos → convergencia.

## Capabilities

### New Capabilities
- `platform/mock-primero`: la capa de revisión del mock y su aprobación.

### Modified Capabilities
Ninguna del producto.
