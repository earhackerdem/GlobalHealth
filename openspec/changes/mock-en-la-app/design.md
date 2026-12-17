# Design

Status: APPROVED
Approved: 2026-12-17, by Saúl Pérez (author): «plan approved, con la fecha de la receta»

## Context
- El cliente generado usa axios y toma `baseURL` de `VITE_API_URL` (`frontend/src/main.tsx:19`); en modo mock queda
  vacío y todo va al mismo origen.
- [VERIFIED 2026-12-17, Chromium de Playwright] `http://localhost` → `isSecureContext: true`, hay `serviceWorker`;
  `http://<IP de la LAN>` → `false`, no hay. Por eso MSW no corre en el navegador: el celular entra por IP.
- Una medicina tiene `name`, `dose`, `frequency`, `route` (`backend/app/models.py`, `HealthRecordMedicine`); no tiene
  fecha de fin. `sensitive` solo existe en entradas crónicas.

## Goals / Non-Goals
**Goals:** ver `/resumen` corriendo en escritorio y celular sin backend, feedback por sección, aprobación ligada al
código, build de producción limpio.
**Non-Goals:** endpoints nuevos, tests de la pantalla antes de aprobar la UI, demo pública, cosecha.

## Interface contract
- **Se toca:** `frontend/mock/` (nuevo, fuera de `src/`), `frontend/vite.config.ts`, `frontend/src/routes/_layout/resumen.tsx`,
  `frontend/src/components/Summary/`, locales y sidebar, `scripts/mock-feedback.py`, `project.mk`.
- **No se toca:** `backend/`, `frontend/src/main.tsx`, auth, `frontend/src/client/`.
- **Lectura:** `GET /profile`, `/profile/family-history`, `/profile/history`, `/health-records/`.
- **Compartir (provisional, solo existe en el mock):** `POST /api/v1/summary/share`
  `{ "format": "link" | "pdf", "exclude": string[] }` → `{ "url": string }`. El contrato real se decide con el backend.
- **Aprobación:** `product/prototipos/<slug>.aprobado.md` con `tipo: app`, `commit`, `codigo` (rutas) y `huella`
  (sha256 del contenido de esas rutas); screenshots en `product/prototipos/<slug>/`.

## Decisions
1. **MSW en el dev server** (`getResponse` en un middleware de Vite), no service worker: funciona por IP sin HTTPS y
   MSW no entra al bundle del navegador.
2. **Puerto 5174**: otro origen que `:5173`, así el token falso no pisa la sesión de desarrollo.
3. **Medicación = medicinas de recetas no archivadas, con la fecha de la receta** (decisión de Saúl Pérez al aprobar).
   La vigencia se decide con el backend.
4. **La huella cubre el código de la pantalla**, no el commit entero: otro trabajo en el repo no invalida la aprobación.

## Test plan (one row per scenario, mandatory)
Diferido hasta que Saúl apruebe la UI (pedido explícito, 2026-12-17). Antes de enseñar: type check, biome, pasada con
Playwright en escritorio y celular, `make build-check` en verde y en rojo provocado. Al aprobar la UI se escriben los
escenarios y sus tests junto con el backend.

## Criterios anotados para el backend
- Por defecto se comparte todo, con la etiqueta "sensible" (D26).
- Lo que el paciente deja fuera de un enlace se filtra **en el servidor**, y la vista del médico dice cuántos datos no
  se compartieron. Ojo con el texto libre (tratamiento de una crónica, notas): puede repetir lo excluido.
- Las medicinas necesitan su propia marca `sensitive`, que pone el paciente, como en las crónicas. Hoy solo existe en
  el mock.

## Risks / Trade-offs
- [Un endpoint nuevo sin handler] → el middleware responde 501 con método y ruta, visible en consola.
- [La pantalla sin backend llega a producción] → no hay PR para merge hasta que exista el backend.
