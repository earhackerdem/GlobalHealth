---
id: D26
date: 2026-12-17
status: accepted
---

## D26 — Lo sensible se marca, no se oculta

- **Date:** 2026-12-17 · **Status:** accepted · decided by: Saúl Pérez (autor), revisando `/resumen` en modo mock.
- **Decision:** en el resumen para el médico se comparte todo por defecto. Un dato sensible (crónica o medicina) va
  completo, con la etiqueta "sensible" como nota para el médico y el paciente. Como excepción, el paciente puede dejar
  un dato fuera de un enlace concreto, y el médico ve que no se le compartió (FR-014).
- **Why:** en sus palabras: «prefiero que se marque como sensible para que el médico y el paciente lo tengan como nota
  mas no debería de ocultar información». Si el médico ve sertralina ya deduce algo; si sabe el diagnóstico exacto
  puede, por ejemplo, ajustar la dieta por colitis nerviosa.
- **Discarded:** casilla "Incluir salud mental" apagada por defecto; avisar de que la medicación puede revelar lo
  ocultado.
- **Implies:** las medicinas necesitan una marca `sensitive` (backend pendiente).
- **FR-014:** se queda, como excepción. Saúl Pérez, el mismo día: «que se quede como excepción, por defecto se
  comparte todo».
