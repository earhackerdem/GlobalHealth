# Evidence — mock-en-la-app

Date: 2026-12-17 · Branch: `feat/mock-en-la-app`

## Automated tests
Backend contra un Postgres 18 desechable, con las variables en la línea de comandos (esta Mac no tiene `.env`).

| Command | Result (numbers) | Errors in log | Skipped | Truly-green verdict |
|---|---|---|---|---|
| `uv run pytest -q` (backend) | 726 passed, 1 failed | `test_db_guard.py::test_fallback_to_root_dotenv_when_unset`: exige un `.env` en la raíz; no lo toca este cambio | 0 | en local falla solo ese; CI crea el `.env` |
| `uv run pytest -v tests/api/routes/test_summary_share.py` | 84 passed (`validation/pytest.txt`) | 0 | 0 | verde |
| `bunx playwright test tests/summary.spec.ts` (backend real) | 25 passed (setup + 12 casos × chromium y s26-ultra) (`validation/playwright.txt`) | 0 | 0 | verde |
| `bunx playwright test` de summary, health-records, profile y profile-history (backend real) | 147 passed | 0 | 0 | verde |
| `python3 scripts/test_mock_feedback.py` | 18 tests, OK | 0 | 0 | verde |
| `uv run prek run` sobre lo tocado desde `5223d49` | biome, typos, ruff, mypy, ty, SDK: Passed | 0 | — | verde |
| `bunx tsc -p tsconfig.json --noEmit` | sin errores | 0 | — | verde |

## Red before green
| Task | Red run | `test:` commit | Green run | Nota |
|---|---|---|---|---|
| 3.1–3.2 | `pytest tests/api/routes/test_summary_share.py` → 19 failed (no existían los endpoints) | `3a820bd` | los 20 pasan en `4a1a92d` | tests e impl los escribió la misma sesión, sin agentes `tester`/`implementer` separados |

| vencimiento a 24 h | el test falla sin el fix | `7d2d68d` | pasa en `c3c4c46` | |
| 4.3 nombre del paciente | 2 failed, 22 passed | `3e21731` | 24 passed en `eb6f92d` | |

| review PR #53, backend (hallazgos 1, 4–7, 9–11) | 37 failed, 47 passed | `666ded4` | 84 passed en `7caa895` | |
| review PR #53, pantalla (hallazgos 1–3, 5, 6, 12) | fallan seguridad, vista previa, >100 registros, aviso y enlace anterior | `0f8b0dd` (+ `7f4f450`, ajustes del helper) | 25 passed en `b286f32` | alergias, QR y copiar nacen verdes: son guardas de lo que ya hacía |
| review PR #53, huella de pantalla (17) | con la comparación forzada a `True`: 2 failed, 2 passed | `a5edeb2` | 4 passed con el código real | guarda de código existente |

`768b024` toca un test anterior: el de la migración snake_case contaba constraints en `head` y ahora se fija a su revisión.

## Traceability AC → test
Tabla completa escenario → test en `design.md`, «Test plan».

## Visible surface
- `/resumen` fue aprobada por Saúl Pérez en v4 y `/compartido` en v1. Los fixes de la review del PR #53 cambian su código
  (v5 y v2): **ambas aprobaciones están vencidas y esperan su review**. No se tocaron los `*.aprobado.md`.
- `server.fs.allow` del modo mock, comprobado con curl contra un server en `127.0.0.1:5391`: antes `200` y después `403`
  para `/playwright/.auth/user.json`, `/@fs/<repo>/frontend/playwright/.auth/user.json`, `/@fs/<repo>/AGENTS.md` y
  `/@fs/<repo>/backend/app/models.py`; `/resumen`, `/compartido` y `/src/main.tsx` siguen en `200`.

## Cross regression
- Suite completa de backend (arriba). La suite completa de e2e la corre CI en el PR.

## Declared debt
- PDF responde 422: no está implementado.
- No hay UI para marcar una medicina como sensible, ni para listar enlaces; solo se apaga el generado en la pantalla abierta.
- Los snapshots de enlaces vencidos o apagados no se purgan: quedan cifrados en `share_link`.
- El filtro de texto libre compara nombres; no detecta paráfrasis.

## Segunda ronda de review (2026-12-17)
Un finder sobre el delta `5223d49..97b23b0`, con reproducción: 1 alto, 4 medios, 3 bajos.

- Alto y medios, corregidos en `74dcadf` (rojo en `185aa91`): alergias y nombre de otra medicina entran al aviso; la misma
  medicina con otra dosis o sin marca avisa; plurales y abreviaturas del catálogo; renombrar con dosis conserva `sensitive`.
- Archivar una receta apaga los enlaces activos (decisión de Saúl Pérez): `ee2b4bd`, rojo en `66e6689`.
- `uv run pytest -q` al final: 740 passed, 1 failed (solo `test_db_guard.py`, que exige `.env`).

Deuda declarada (bajos, sin aplicar):
- Una crónica del catálogo no sensible con la misma condición que la excluida se comparte sin aviso.
- `acknowledge_mentions` es un booleano: no queda atado a los textos que el paciente vio.
- Crear un enlace y borrar un dato no se serializan: en esa ventana puede nacer un enlace con el dato borrado.

## Deuda cerrada (2026-12-17, rama `fix/deuda-review-compartir`)
- Una crónica del catálogo con la misma condición que la excluida: su nombre entra al aviso (`_shown_texts`).
- `acknowledge_mentions` (booleano) pasa a `acknowledged_texts`: confirmar cubre solo los textos que el paciente vio; si
  aparece otro, vuelve a avisar. El booleano viejo ya no salta el aviso.
- Crear un enlace y borrar datos toman el mismo lock de la fila del usuario (`crud.lock_share_links`), así que el snapshot
  nunca contiene lo que un borrado en curso quita.
- Un enlace revocado o vencido no conserva snapshot (columna `NULL`, migración `b3d7f1a94c62`): se borra al revocar, al
  borrar datos, al abrir uno vencido y al crear cualquier enlace. Sin tarea programada: un vencido de alguien que nunca
  vuelve conserva su snapshot hasta que otro enlace, de quien sea, dispare la limpieza. Queda como deuda menor.
- `uv run pytest -q`: 751 passed, 1 failed (solo `test_db_guard.py`, que exige `.env`); e2e `summary.spec.ts`: 25 passed.
