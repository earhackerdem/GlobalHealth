---
id: D26
date: 2026-12-17
status: accepted
---

## D26 — Lo sensible se marca, no se oculta

- **Date:** 2026-12-17 · **Status:** accepted · decided by: Saúl Pérez (autor), revisando `/resumen` en modo mock.
- **Decision:** en el resumen para el médico, un dato sensible (crónica o medicina) se muestra completo, con la
  etiqueta "sensible" como nota para el médico y el paciente. No hay casilla para excluirlo.
- **Why:** en sus palabras: «prefiero que se marque como sensible para que el médico y el paciente lo tengan como nota
  mas no debería de ocultar información». Si el médico ve sertralina ya deduce algo; si sabe el diagnóstico exacto
  puede, por ejemplo, ajustar la dieta por colitis nerviosa.
- **Discarded:** casilla "Incluir salud mental" apagada por defecto; avisar de que la medicación puede revelar lo
  ocultado.
- **Implies:** las medicinas necesitan una marca `sensitive` (backend pendiente).
- **Open:** FR-014 (Must, `product/prd.md:32`: el paciente elige qué categorías expone cada enlace) y
  `memory/inbox/2026-10-20-compartir-el-historial-por-secciones-pedido.md` no se han tocado. Falta que Saúl Pérez diga
  si siguen en pie como opción del paciente o se retiran.
