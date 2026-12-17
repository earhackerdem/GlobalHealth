# Evidence — mock-en-la-app

Date: 2026-12-17 · Branch: `feat/mock-en-la-app`

## Automated tests
Backend contra un Postgres 18 desechable, con las variables en la línea de comandos (esta Mac no tiene `.env`).

| Command | Result (numbers) | Errors in log | Skipped | Truly-green verdict |
|---|---|---|---|---|
| `uv run pytest -q` (backend) | 662 passed, 1 failed | `test_db_guard.py::test_fallback_to_root_dotenv_when_unset`: exige un `.env` en la raíz; no lo toca este cambio | 0 | pendiente de CI, que sí crea el `.env` |
| `bunx playwright test summary.spec.ts` (backend real) | 5 passed (setup + 2 casos × chromium y s26-ultra) | 0 | 0 | verde |
| `bunx playwright test profile-history.spec.ts` (backend real) | todos pasan, incluido el texto nuevo de «Sensible» | 0 | 0 | verde |
| `uv run prek run` | biome, typos, ruff, mypy, ty, SDK: Passed | 0 | — | verde |
| `bunx tsc -p tsconfig.json --noEmit` | sin errores | 0 | — | verde |

## Red before green
| Task | Red run | `test:` commit | Green run | Nota |
|---|---|---|---|---|
| 3.1–3.2 | `pytest tests/api/routes/test_summary_share.py` → 19 failed (no existían los endpoints) | `3a820bd` | los 20 pasan en `4a1a92d` | tests e impl los escribió la misma sesión, sin agentes `tester`/`implementer` separados |

`768b024` toca un test anterior: el de la migración snake_case contaba constraints en `head` y ahora se fija a su revisión.

## Traceability AC → test
Tabla completa escenario → test en `design.md`, «Test plan».

## Visible surface
- UI aprobada por Saúl Pérez (v3): `product/prototipos/resumen-medico.aprobado.md`, con screenshots. El backend se hizo
  contra el contrato que ya usaba la pantalla: su código no cambió después de la aprobación.

## Cross regression
- Suite completa de backend (arriba). La suite completa de e2e la corre CI en el PR.

## Declared debt
- No existe la vista del médico (`/compartido`): el enlace se crea y la API lo abre, pero no hay página que lo pinte.
- PDF responde 422 hasta que exista esa vista.
- No hay UI para marcar una medicina como sensible, ni para listar o apagar enlaces (la API sí lo hace).
- El formulario de editar receta no manda `sensitive`: cuando exista el toggle, tiene que conservarlo.
- El filtro de texto libre compara nombres; no detecta paráfrasis.
