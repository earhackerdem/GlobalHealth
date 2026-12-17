# Validation — mock-en-la-app

For: Saúl Pérez. Where to validate: la app en modo mock (`make front-mock`, http://localhost:5174/resumen) para la pantalla;
los tests para lo que hace el servidor.

## What changes, in one sentence
Existe la pantalla «Resumen para tu médico», y desde ella se crea un enlace a una copia del resumen, sin lo que el paciente
haya dejado fuera.

## Setup
```bash
make front-mock
```
- Ready when: http://localhost:5174/resumen answers 200
- Run: `cd backend && uv run pytest tests/api/routes/test_summary_share.py` y `cd frontend && bunx playwright test summary.spec.ts` (con backend levantado)
- Fixture: Postgres desechable para pytest y Playwright; la pantalla en modo mock usa `frontend/mock/fixtures.ts`
- Masking: none — todos los datos son ficticios
- Test user: paciente · Seeded data: ansiedad (sensible), Sertralina 50 mg (sensible), Levotiroxina 75 mcg
- Data: «la receta» = una receta del 2026-03-10 con Sertralina 50 mg y Levotiroxina 75 mcg

## Check steps (one per acceptance criterion)

### AC1 — Por defecto se comparte todo
1. Abre **/resumen** y toca **Compartir con mi médico**.
- [ ] Ves un enlace; lo sensible aparece marcado y nada queda fuera.

| Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence |
|---|---|---|---|---|---|
| AC1.1 | happy | compartir sin excluir | `not_shared` = 0, las 2 medicinas | PASS | validation/playwright.txt («everything is shared by default») |
| AC1.2 | zero-many | capturar datos después de compartir | el enlace sigue con 0 crónicas y 0 medicinas | PASS | validation/pytest.txt (`test_later_data_is_not_shared`) |
| AC1.3 | invalid | pedir `format: pdf` | `422` | PASS | validation/pytest.txt (`test_pdf_is_not_available_yet`) |
| AC1.4 | permission | crear sin sesión / sin consentimiento | `401` / `403` | PASS | validation/pytest.txt (`test_requires_session`, `test_requires_consent`) |
| AC1.5 | happy | compartir una cirugía con reacción a la anestesia, una fractura con secuelas y una transfusión con reacción | el médico ve motivo, reacciones destacadas, complicaciones, implantes y secuelas | PASS | validation/playwright.txt («reasons, reactions, implants and sequelae are on both documents») |
| AC1.6 | happy | compartir con alergia a la Penicilina | el médico la ve y no ve «Sin alergias» | PASS | validation/playwright.txt («the doctor sees the allergies») |
| AC1.7 | happy | copiar el enlace y leer su QR | ambos son exactamente la URL generada | PASS | validation/playwright.txt («the link is copied with the Clipboard API», «the QR code is the generated link») |
| AC1.8 | boundary | la receta sensible es más antigua que los 100 registros más nuevos | aparece en la vista previa y se puede dejar fuera | PASS | validation/playwright.txt («preview and exclusions reach beyond the newest 100 records») |
Not applicable: interruption — el botón se bloquea mientras carga; un doble envío crearía otro enlace, apagable
Not applicable: dependency — no llama a servicios externos

### AC2 — Dejar un dato sensible fuera de un enlace
1. En **/resumen** toca **No compartir algún dato** y elige Sertralina 50 mg.
- [ ] Queda marcada «no se comparte» y ves que al médico le saldrá que no compartiste 1 dato.

| Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence |
|---|---|---|---|---|---|
| AC2.1 | happy | excluir Sertralina | `not_shared` = 1, solo Levotiroxina | PASS | validation/playwright.txt («leaving a sensitive item out») |
| AC2.2 | zero-many | la misma medicina en dos recetas | ninguna de las dos aparece | PASS | validation/pytest.txt (`test_excluding_a_medicine_hides_it_from_every_prescription`) |
| AC2.3 | invalid | excluir algo no sensible, ajeno o inexistente | `422` y 0 enlaces creados | PASS | validation/pytest.txt (`test_rejects_exclusions_that_are_not_own_sensitive_items`) |
| AC2.4 | interruption | editar la receta después de compartir | la Sertralina no reaparece | PASS | validation/pytest.txt (`test_editing_prescription_does_not_reveal_excluded`) |
| AC2.5 | boundary | otro texto que la nombra con mayúsculas o acentos | ese texto sale vacío | PASS | validation/pytest.txt (`test_free_text_naming_excluded_item_is_blanked`) |
| AC2.6 | boundary | excluir «TOC» con otro tratamiento «según protocolo» | ese tratamiento se conserva; «terapia para el TOC» sale vacío | PASS | validation/pytest.txt (`test_mentions_match_whole_words`) |
| AC2.7 | zero-many | excluir Sertralina con otra receta de «Sertralina (Altruline)» | ninguna sale, y la vista previa marca las dos | PASS | validation/pytest.txt (`test_excluding_a_medicine_hides_longer_names_of_it`), validation/playwright.txt («the preview marks every medicine that will be dropped») |
| AC2.8 | boundary | excluir una crónica de catálogo (depresión) con un motivo que la nombra | ese motivo sale vacío | PASS | validation/pytest.txt (`test_excluded_catalog_condition_hides_its_name`) |
| AC2.9 | interruption | excluir Sertralina teniendo una cirugía que la nombra en su título | no se crea enlace hasta elegir «Compartir así»; «Volver sin compartir» deja 0 enlaces | PASS | validation/playwright.txt («a left-out name in a shown field asks before creating the link»), validation/pytest.txt (`test_left_out_name_in_a_shown_field_warns_and_creates_nothing`) |
| AC2.10 | interruption | editar la receta con el formulario actual, que no manda `sensitive` | la medicina sigue sensible | PASS | validation/pytest.txt (`test_patch_without_the_flag_keeps_a_medicine_sensitive`) |
Not applicable: permission — cubierto en AC1.4
Not applicable: dependency — no llama a servicios externos

### AC3 — Un enlace se puede apagar y cada apertura queda registrada
1. En **/resumen** toca **Compartir con mi médico**, cambia lo que no quieres compartir y toca **Desactivar enlace anterior**.
- [ ] Un enlace apagado deja de abrir.

| Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence |
|---|---|---|---|---|---|
| AC3.1 | happy | abrir 3 veces | 3 filas en la bitácora | PASS | validation/pytest.txt (`test_every_open_is_logged`) |
| AC3.2 | invalid | abrir uno apagado y uno inventado | el mismo `404` | PASS | validation/pytest.txt (`test_revoked_link_stops_opening`) |
| AC3.3 | permission | otra cuenta intenta apagarlo | `404` | PASS | validation/pytest.txt (`test_only_owner_lists_and_revokes`) |
| AC3.4 | interruption | cambiar las exclusiones con un enlace ya generado | URL, copiar y QR se van; se avisa que sigue activo y se apaga desde ahí | PASS | validation/playwright.txt («changing the exclusions hides the link and offers to turn it off») |
| AC3.5 | happy | borrar un dato compartido, o quitar una medicina de su receta | los enlaces activos dan `404`; editar sin borrar no los apaga | PASS | validation/pytest.txt (`test_deleting_shared_data_turns_off_active_links`, `test_editing_without_removing_keeps_links`) |
| AC3.6 | permission | apagar con el consentimiento ya no vigente | se apaga | PASS | validation/pytest.txt (`test_owner_revokes_without_current_consent`) |
| AC3.7 | invalid | abrir el enlace de una cuenta inactiva | el mismo `404` que uno inventado | PASS | validation/pytest.txt (`test_link_of_an_inactive_owner_is_not_available`) |
Not applicable: boundary — no hay límites
Not applicable: zero-many — cubierto en AC3.1
Not applicable: interruption — apagar dos veces es idempotente
Not applicable: dependency — no llama a servicios externos

## What it does NOT do yet (boundary)
- PDF todavía no.
- No hay dónde marcar una medicina como sensible desde la app, ni una lista de tus enlaces: solo se puede apagar, desde la
  misma pantalla y sin recargarla, el enlace que se acaba de generar.

## How to report a problem
Comment on the PR with the AC number (or the case, e.g. AC2.3) and a screenshot or output.
