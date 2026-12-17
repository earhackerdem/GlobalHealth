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

## Contrato de compartir (backend, 2026-12-17, tras aprobar la UI)
- `POST /api/v1/summary/share` (sesión + consentimiento) `{ "format": "link", "exclude": uuid[] }` → `201 { "id", "url" }`,
  con `url = {FRONTEND_HOST}/compartido#{token}`. Es el contrato que ya usa la pantalla aprobada: no se toca su código.
  El token va en el fragmento, que el navegador no manda al servidor ni queda en access logs; en la BD solo su sha256.
- `format: "pdf"` → `422` hasta que exista la vista imprimible (va con la vista del médico).
- `exclude` solo admite ids propios marcados `sensitive` (crónicas, o medicinas de recetas no archivadas); otro → `422`.
- **El enlace guarda un snapshot ya filtrado y cifrado**, con solo los campos que muestra `/resumen`. No se lee en vivo:
  el PATCH de una receta recrea sus medicinas con ids nuevos (`health_records.py`, `_build_medicines`), así que filtrar
  por id al leer haría reaparecer lo excluido; y un dato capturado después se compartiría sin que el paciente lo viera.
- Texto libre (tratamiento, nota de un antecedente) que menciona el nombre de algo excluido sale vacío. Las alergias
  nunca se filtran. Límite conocido: no detecta paráfrasis.
- `POST /api/v1/shared/open` (público) `{ "token" }` → `200 { "created_at", "not_shared", "summary" }`; cada apertura
  deja fila en `share_link_access` (NFR-003). Token inexistente, revocado o con más de 24 h (lo que promete la pantalla) → el mismo `404`. `Cache-Control: no-store`.
- `GET /api/v1/summary/shares` y `DELETE /api/v1/summary/shares/{id}`: listar y apagar los propios (FR-012, NFR-002).
- `health_record_medicine.sensitive`: booleano cifrado, `false` por defecto, en create/read de recetas.

## Test plan (one row per scenario, mandatory)
`backend/tests/api/routes/test_summary_share.py` salvo donde se indica.

| Escenario | Test |
|---|---|
| Sin excluir nada, el médico recibe todo, con lo sensible marcado | `test_shares_everything_by_default` |
| Sertralina excluida: no está en la respuesta y `not_shared` = 1 | `test_excluded_medicine_is_absent` |
| Crónica excluida: se va con su tratamiento | `test_excluded_chronic_is_absent` |
| La misma medicina en otra receta también queda fuera | `test_excluding_a_medicine_hides_it_from_every_prescription` |
| Tratamiento de otra crónica que nombra lo excluido sale vacío | `test_free_text_naming_excluded_item_is_blanked` |
| La alergia a lo excluido se conserva | `test_allergies_are_never_filtered` |
| Editar la receta después no hace reaparecer lo excluido | `test_editing_prescription_does_not_reveal_excluded` |
| Algo capturado después no entra al enlace | `test_later_data_is_not_shared` |
| Recetas archivadas y campos que la pantalla no muestra no salen | `test_only_what_the_screen_shows` |
| Excluir algo no sensible, ajeno o inexistente → 422 | `test_rejects_exclusions_that_are_not_own_sensitive_items` |
| Sin sesión o sin consentimiento no se crea | `test_requires_session`, `test_requires_consent` |
| `pdf` → 422 | `test_pdf_is_not_available_yet` |
| Token y snapshot no quedan en claro en la BD (NFR-001) | `test_nothing_readable_at_rest` |
| N aperturas → N filas de bitácora (NFR-003) | `test_every_open_is_logged` |
| Apagado → siguiente apertura 404 (NFR-002) | `test_revoked_link_stops_opening` |
| A las 24 h deja de abrir | `test_link_expires_after_24_hours` |
| Solo el dueño lista y apaga | `test_only_owner_lists_and_revokes` |
| La marca `sensitive` de una medicina persiste y va cifrada | `test_medicine_sensitive_flag_round_trip` |
| La pantalla contra el backend real: generar enlace, con y sin exclusión | `frontend/tests/summary.spec.ts` (escritorio y s26) |

## Criterios anotados para el backend
- Por defecto se comparte todo, con la etiqueta "sensible" (D26).
- Lo que el paciente deja fuera de un enlace se filtra **en el servidor**, y la vista del médico dice cuántos datos no
  se compartieron. Ojo con el texto libre (tratamiento de una crónica, notas): puede repetir lo excluido.
- Las medicinas necesitan su propia marca `sensitive`, que pone el paciente, como en las crónicas. Hoy solo existe en
  el mock.

## Risks / Trade-offs
- [Un endpoint nuevo sin handler] → el middleware responde 501 con método y ruta, visible en consola.
- [La pantalla sin backend llega a producción] → no hay PR para merge hasta que exista el backend.
