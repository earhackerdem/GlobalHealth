---
date: 2026-12-17
---

# mock-en-la-app: la pantalla real como mock

Saúl Pérez aprobó el plan («plan approved, con la fecha de la receta»). Primera pantalla: `/resumen`, en la branch
`feat/mock-en-la-app`. `make front-mock` la levanta sin Docker; la UI está pendiente de su feedback.

- MSW corre en el dev server de Vite: por la IP de la red no hay service worker (no es secure context).
- Medicación muestra recetas no archivadas con la fecha de la receta (decisión de Saúl Pérez): no existe fecha de fin.
- Visto con los fixtures: con "Incluir salud mental" apagado se oculta la crónica sensible, pero la Sertralina de la
  receta sigue visible. Las medicinas no tienen marca `sensitive`. Queda como criterio para el backend (design.md).
- Tests de la pantalla diferidos hasta que apruebe la UI. Sin PR hasta que exista el backend.

## Mismo día, después de aprobar la UI
- Saúl Pérez aprobó la v3 (`e97f080`). El backend se escribió contra el contrato que ya usaba la pantalla, así que la
  aprobación sigue válida sin tocar su código.
- El enlace guarda un snapshot filtrado en vez de leer en vivo: el PATCH de receta recrea las medicinas con ids nuevos y
  una exclusión por id se habría revertido sola.
- Los tests de backend corren en una Mac sin `.env`: Postgres desechable con Docker y variables en la línea de comandos.
- Queda: vista del médico (primero en mock), PDF, toggle de sensible en medicinas, pantalla para apagar enlaces.
