# Evidence

## Grupo 1 · capa de revisión y aprobación
- **Red** (commit `test(mock-primero): los 11 escenarios en rojo`): `python3 scripts/test_mock_feedback.py` → 14 tests,
  14 failures (no existía `scripts/mock-feedback.py`).
- **Green**: 14 tests, 0 failures, 0 errors, 0 skipped (los 2 de navegador corren con el Playwright de `node_modules`).
- Una corrección en la prueba, no en el código: `test_ciclo` buscaba «ciclo» y los mensajes del harness van en inglés
  (D9 del template); ahora busca «cycle».
- **Regresión en el template:** `changes/C-21-carriles-mvp-y-calidad/check.sh` del harness sobre una copia con los
  tres scripts nuevos: 273 ok y 1 WRONG esperado («AC3 mvp ready»: ese proyecto de prueba no tiene un mock aprobado,
  que es justo lo que este cambio exige). Al cosechar hay que aprobar el mock en ese fixture.

## Grupo 3 · validación con GlobalHealth
- `product/prototipos/producto-completo.html`: 14 pantallas (9 catálogos, 2 convergencias, 3 procesos), orden de
  captura calculado igual al del menú, todo simulado.
- Pasada exploratoria con Playwright (escritorio 1280×900 y celular 390×844): sin errores de consola; feedback de dos
  pantallas copiado con el formato esperado; aprobación copiada con huella y comando; una sola caja visible por
  pantalla; sin desborde horizontal en el celular (había uno en Recetas por la tabla de 5 columnas: corregido con
  scroll de la tabla).
- Ajuste por la pasada: el panel de orden y origen tapaba media pantalla; ahora va plegado tras «Orden y origen».
