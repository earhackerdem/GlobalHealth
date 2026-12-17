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
