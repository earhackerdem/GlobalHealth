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
Not applicable: boundary — no hay límite numérico en el criterio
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
Not applicable: permission — cubierto en AC1.4
Not applicable: dependency — no llama a servicios externos

### AC3 — Un enlace se puede apagar y cada apertura queda registrada
1. Por ahora solo por API; no hay pantalla.
- [ ] Un enlace apagado deja de abrir.

| Case | Technique | Attempt | Expected (from the criterion) | Agent result | Evidence |
|---|---|---|---|---|---|
| AC3.1 | happy | abrir 3 veces | 3 filas en la bitácora | PASS | validation/pytest.txt (`test_every_open_is_logged`) |
| AC3.2 | invalid | abrir uno apagado y uno inventado | el mismo `404` | PASS | validation/pytest.txt (`test_revoked_link_stops_opening`) |
| AC3.3 | permission | otra cuenta intenta apagarlo | `404` | PASS | validation/pytest.txt (`test_only_owner_lists_and_revokes`) |
Not applicable: boundary — no hay límites
Not applicable: zero-many — cubierto en AC3.1
Not applicable: interruption — apagar dos veces es idempotente
Not applicable: dependency — no llama a servicios externos

## What it does NOT do yet (boundary)
- No hay página para el médico: el enlace se crea, pero abrirlo en el navegador todavía no muestra el resumen.
- PDF todavía no.
- No hay dónde marcar una medicina como sensible desde la app, ni dónde ver o apagar tus enlaces.

## How to report a problem
Comment on the PR with the AC number (or the case, e.g. AC2.3) and a screenshot or output.
