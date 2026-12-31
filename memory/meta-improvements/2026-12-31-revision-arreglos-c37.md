---
date: 2026-12-31
status: accepted
---
Corregir en el harness los falsos positivos y los huecos de la etapa de la base (C-37, commit `3004198`, 0.8.1).

**Why:** revisión adversarial pedida al retomar la bitácora del 2026-12-31 (un solo revisor, sin subagentes, una
ronda). `check.sh` de C-37: 170 ok, 0 mal. Sondeo de `destroys_data` y `CLEARS_AGENT` con cadenas de comando y
`database.stage: persistent`:

- **Falsos positivos (8 de 16 inocentes bloqueados).** `_fed` busca `| psql` en el texto crudo, también dentro de
  comillas y heredocs: `rg -n 'drop table|psql' docs`, `grep … 'DROP TABLE' backend | grep psql`,
  `git commit -m 'docs: drop table notes | psql'`, `cat <<'EOF' > notes.md`. `CLEARS_AGENT` mira la línea entera:
  `git commit -m 'docs: explain CLAUDECODE= …'` y `gh pr create --body '… CLAUDECODE= before git commit'`. `_nested`
  trata cualquier literal de `python -c` / `node -e` como comando: `print('dropdb is blocked')`.
- **Huecos.** `export -n CLAUDECODE && git commit` y `env - git commit` pasan.
- **Fuera de lo declarado** (documentar como límite o cubrir): `DELETE FROM` sin `WHERE`, `ALTER TABLE … DROP
  COLUMN`, `drop_all()`, `docker rm -v`.
- **Por lectura, sin reproducir:** `database_problem` (`scripts/precommit-gate.py`) no exime lo que trae un merge,
  como sí hace `mock_problem` con `merged_in`.
- **Menor:** las tres frases añadidas al final de las skills repiten lo que el párrafo anterior ya decía.

**Límite:** no se probó una sesión en vivo ni el `pre-commit` en un repo temporal fuera de `check.sh`.

**Where it lives:** aceptado por Earvin Saúl Pérez Ramos (author) el 2026-12-31; en earhackerdem/harness#32 (C-39, 0.9.0).
La exención de merges y las frases repetidas quedaron fuera. Pasa a `applied` en el PR de `make harness-update`.
