# 2026-12-30 · revisión adversarial del harness y mock aprobado

- Earvin Saúl Pérez Ramos (author) aprobó el mock v1 de `perfil-sexo-obligatorio-cancer`
  (`product/prototipos/perfil-sexo-obligatorio-cancer.aprobado.md`). El plan (`design.md`) sigue en borrador.
- Pidió una revisión adversarial de los PR #29 y #30 del harness y tomarla como suficiente. Correcciones: en #30 (su
  rama) y en #31 (nuevo, para #29). Mergear #30 y luego #31; la fusión es suya.
- Sigue: `make harness-update` en rama propia desde `main`, con `database.stage: persistent`, `mock.paths` y
  `blocked_commands` para `scripts/test.sh` y `scripts/test-local.sh`; línea `Screens:` en el `design.md`; backend.
- Pendiente como mejora del harness: navegación a las pantallas simuladas (`memory/meta-improvements/`).
