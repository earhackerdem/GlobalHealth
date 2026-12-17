# Evidence — mock-en-la-app

Date: 2026-12-17 · Branch: `feat/mock-en-la-app`

## Automated tests
Backend contra un Postgres 18 desechable, con las variables en la línea de comandos (esta Mac no tiene `.env`).

| Command | Result (numbers) | Errors in log | Skipped | Truly-green verdict |
|---|---|---|---|---|
| `uv run pytest -q` (backend) | 662 passed, 1 failed | `test_db_guard.py::test_fallback_to_root_dotenv_when_unset`: exige un `.env` en la raíz; no lo toca este cambio | 0 | verde en CI, que sí crea el `.env` (PR #53) |
| `bunx playwright test summary.spec.ts` (backend real) | 9 passed (setup + 4 casos × chromium y s26-ultra), incluye página del médico, copiar y QR | 0 | 0 | verde |
| `bunx playwright test profile-history.spec.ts` (backend real) | todos pasan, incluido el texto nuevo de «Sensible» | 0 | 0 | verde |
| `uv run prek run` | biome, typos, ruff, mypy, ty, SDK: Passed | 0 | — | verde |
| `bunx tsc -p tsconfig.json --noEmit` | sin errores | 0 | — | verde |

## Red before green
| Task | Red run | `test:` commit | Green run | Nota |
|---|---|---|---|---|
| 3.1–3.2 | `pytest tests/api/routes/test_summary_share.py` → 19 failed (no existían los endpoints) | `3a820bd` | los 20 pasan en `4a1a92d` | tests e impl los escribió la misma sesión, sin agentes `tester`/`implementer` separados |

| vencimiento a 24 h | el test falla sin el fix | `7d2d68d` | pasa en `c3c4c46` | |
| 4.3 nombre del paciente | 2 failed, 22 passed | `3e21731` | 24 passed en `eb6f92d` | |

`768b024` toca un test anterior: el de la migración snake_case contaba constraints en `head` y ahora se fija a su revisión.

## Traceability AC → test
Tabla completa escenario → test en `design.md`, «Test plan».

## Visible surface
- `/resumen` aprobada por Saúl Pérez (v4, con copiar enlace y QR): `product/prototipos/resumen-medico.aprobado.md`.
- `/compartido` aprobada por Saúl Pérez (v1): `product/prototipos/resumen-compartido.aprobado.md`.

## Cross regression
- Suite completa de backend (arriba). La suite completa de e2e la corre CI en el PR.

## Declared debt
- PDF responde 422: no está implementado.
- No hay UI para marcar una medicina como sensible, ni para listar o apagar enlaces (la API sí lo hace).
- El formulario de editar receta no manda `sensitive`: cuando exista el toggle, tiene que conservarlo.
- El filtro de texto libre compara nombres; no detecta paráfrasis.
