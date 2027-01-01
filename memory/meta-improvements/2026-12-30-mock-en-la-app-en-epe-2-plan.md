---
date: 2026-12-30
status: proposed
---
`epe-2-plan` sigue pidiendo un mock HTML cuando el producto ya tiene frontend

**Why:** el 2026-12-30 el agente generó un HTML suelto para `perfil-sexo-obligatorio-cancer` siguiendo la skill, y
Earvin Saúl Pérez Ramos (author) esperaba el mock en la app, que es lo acordado (`docs/mock-in-app.md` del template,
0.5.13). La sección «Prototype gate» de la skill no lo menciona, ni aquí (0.5.12) ni en el template (0.6.0,
revisado el mismo día): actualizar no basta.

**Where it lives:** template `earhackerdem/harness`, `.agents/skills/epe-2-plan/SKILL.md`: con frontend real, el mock
es la pantalla con la red simulada; el HTML suelto solo antes de que exista frontend.

**Estado 2026-12-31:** implementada y mergeada en el harness (PR #29 y #30). Pasa a `applied` en el PR del `make harness-update` que la traiga.
