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
- `POST /api/v1/summary/share` (sesión + consentimiento) `{ "format": "link", "exclude": uuid[], "acknowledge_mentions"?: bool }`
  → `201 { "id", "url" }`,
  con `url = {FRONTEND_HOST}/compartido#{token}`. Es el contrato que ya usa la pantalla aprobada: no se toca su código.
  El token va en el fragmento, que el navegador no manda al servidor ni queda en access logs; en la BD solo su sha256.
- `format: "pdf"` → `422` hasta que exista la vista imprimible (va con la vista del médico).
- `exclude` solo admite ids propios marcados `sensitive` (crónicas, o medicinas de recetas no archivadas); otro → `422`.
- **El enlace guarda un snapshot ya filtrado y cifrado**, con solo los campos que muestra `/resumen`. No se lee en vivo:
  el PATCH de una receta recrea sus medicinas con ids nuevos (`health_records.py`, `_build_medicines`), así que filtrar
  por id al leer haría reaparecer lo excluido; y un dato capturado después se compartiría sin que el paciente lo viera.
- El snapshot incluye lo que el médico necesita por seguridad: reacción a la anestesia y su detalle, complicaciones e
  implante de una cirugía; implante y secuelas de una fractura; reacción a una transfusión y su detalle. Las secuelas de
  una enfermedad pasada no salen.
- **Menciones** (review del PR #53): un solo matcher, `backend/app/mentions.py`, por palabra completa sobre texto sin
  acentos ni mayúsculas. Lo que nombra algo excluido es: el nombre de la medicina, el `other_text` de la crónica o, si la
  crónica es de catálogo, su etiqueta es-MX y sus formas obvias. La vista previa usa un espejo en
  `frontend/src/components/Summary/mentions.ts`.
- Una medicina cuyo nombre contiene el de una excluida (con dosis o marca) también queda fuera.
- Narrativa (tratamiento, nota de un antecedente, motivo) que menciona algo excluido sale vacía. Si la mención está en un
  texto que se comparte tal cual (título, `other_text`, dosis o frecuencia, detalle de reacción, complicaciones, secuelas,
  implante): **no se crea enlace** y responde `409 { "detail": { "code": "excluded_name_in_shared_text", "texts": [...] } }`;
  con `acknowledge_mentions: true` se crea sin modificar esos textos (decisión de Saúl Pérez). Las alergias nunca se
  filtran. Límite conocido: no detecta paráfrasis.
- `POST /api/v1/shared/open` (público) `{ "token" }` → `200 { "created_at", "not_shared", "summary" }`; cada apertura
  deja fila en `share_link_access` (NFR-003). Token inexistente, revocado o con más de 24 h (lo que promete la pantalla) → el mismo `404`. `Cache-Control: no-store`.
- `GET /api/v1/summary/shares` y `DELETE /api/v1/summary/shares/{id}`: listar y apagar los propios (FR-012, NFR-002).
  Apagar solo pide sesión, no consentimiento vigente. Un enlace de un dueño inactivo responde el mismo `404`.
- Borrar un registro del expediente, un antecedente (patológico o heredofamiliar), o quitar una medicina con el PATCH de
  su receta **apaga los enlaces activos del usuario**, en la misma transacción (decisión de Saúl Pérez).
- `health_record_medicine.sensitive`: booleano cifrado, `false` por defecto, en create/read de recetas. En el PATCH, una
  medicina sin `sensitive` hereda la marca de la medicina existente con el mismo nombre.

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
| El snapshot lleva reacciones, complicaciones, implantes y secuelas de fractura | `test_safety_data_is_shared`, `test_sequelae_of_a_past_illness_stay_out`; e2e «reasons, reactions, implants and sequelae…» |
| Excluir una crónica de catálogo vacía la narrativa que la nombra | `test_excluded_catalog_condition_hides_its_name` |
| Excluir una medicina excluye sus nombres con dosis o marca, y la vista previa los marca | `test_excluding_a_medicine_hides_longer_names_of_it`, `test_a_name_inside_another_word_is_another_medicine`; e2e «the preview marks every medicine…» |
| Menciones por palabra completa | `test_mentions_match_whole_words` |
| Mención en un texto que se comparte tal cual: 409 sin enlace; con acuse, enlace sin modificar | `test_left_out_name_in_a_shown_field_warns_and_creates_nothing`, `test_no_warning_when_nothing_is_left_out`, `test_blanked_narrative_does_not_warn`; e2e «a left-out name in a shown field…» |
| La vista previa cubre más de 100 registros | e2e «preview and exclusions reach beyond the newest 100 records» |
| PATCH sin `sensitive` conserva la marca | `test_patch_without_the_flag_keeps_a_medicine_sensitive`, `test_patch_with_the_flag_wins` |
| Borrar datos apaga los enlaces activos; editar sin borrar no | `test_deleting_shared_data_turns_off_active_links`, `test_editing_without_removing_keeps_links` |
| Apagar sin consentimiento vigente; dueño inactivo → 404 | `test_owner_revokes_without_current_consent`, `test_link_of_an_inactive_owner_is_not_available` |
| Cambiar exclusiones quita URL, copiar y QR; el enlace anterior se puede apagar | e2e «changing the exclusions hides the link…» |
| Alergias visibles para el médico; el QR es el enlace; copiar con Clipboard API | e2e «the doctor sees the allergies», «the QR code is the generated link», «the link is copied with the Clipboard API» |

## Criterios anotados para el backend
- Por defecto se comparte todo, con la etiqueta "sensible" (D26).
- Lo que el paciente deja fuera de un enlace se filtra **en el servidor**, y la vista del médico dice cuántos datos no
  se compartieron. Ojo con el texto libre (tratamiento de una crónica, notas): puede repetir lo excluido.
- Las medicinas necesitan su propia marca `sensitive`, que pone el paciente, como en las crónicas. Hoy solo existe en
  el mock.

## Risks / Trade-offs
- [Un endpoint nuevo sin handler] → el middleware responde 501 con método y ruta, visible en consola.
- [La pantalla sin backend llega a producción] → no hay PR para merge hasta que exista el backend.

### Enmienda tras la segunda ronda de review (2026-12-17)
- Archivar una receta apaga los enlaces activos del paciente, igual que borrar. Desarchivar no.
- El aviso (409) también mira las alergias y el nombre de las medicinas que sí se comparten. Las alergias nunca se modifican.
- Lo excluido se busca además por su nombre base (sin dosis ni marca) en el texto libre y en lo que avisa.
