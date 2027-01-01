---
date: 2026-12-31
status: proposed
---
# Avisar al cerrar si la rama tiene trabajo sin subir o sin PR

**Qué pasó:** `feat/perfil-sexo-obligatorio-cancer` acumuló 16 commits que solo existían en una Mac (plan en borrador,
mock aprobado y notas de otro tema), hasta que Earvin Saúl Pérez Ramos preguntó. La regla «PR always» (AGENTS.md) está
escrita, pero el PR solo aparece como paso al final de `/epe-3-execute`, y este cambio se quedó en plan. Ningún hook
compara la rama con su remoto.

**Propuesta (harness):** el hook de cierre avisa si la rama tiene commits sin subir o no tiene PR; un cambio en plan se
sube como PR en borrador. Las notas de memoria ajenas al cambio van a `main` anunciándolo, como ya permite AGENTS.md.
