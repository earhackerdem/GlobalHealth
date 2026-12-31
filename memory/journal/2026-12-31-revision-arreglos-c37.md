---
date: 2026-12-31
---
# Revisión adversarial de las correcciones de C-37

- Earvin Saúl Pérez Ramos (author) pidió seguir con la bitácora. `harness#31` ya estaba mergeado.
- Revisado el commit `3004198`: hallazgos en `memory/meta-improvements/2026-12-31-revision-arreglos-c37.md`, sin
  aplicar, a la espera de su visto bueno.
- Aprobó aplicarlos junto con el guardián de procesos: earhackerdem/harness#32. La revisión independiente (una ronda, pedida después) confirmó 14 hallazgos de código, 9 de ellos retrocesos; comentados en el PR. Se recortó (la base vuelve a detectar como `main`) y la segunda ronda confirmó 7 más, sin aplicar; el peor, `sudo -uroot` oculta el comando. No mergear todavía.
- Saúl Pérez aprobó cinco de los siete: aplicados en `5f658a9` (incluido `sudo -uroot`), CI en verde, comparados contra
  `main` sin retrocesos en los textos probados; sin revisión independiente. Dos diferidos. Ya se puede mergear.
- Tras su merge, sigue el orden de `2026-12-31-revision-pr31-y-orden-pendiente.md` desde el paso 4 (`make harness-update`).
