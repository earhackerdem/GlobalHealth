---
date: 2026-12-31
status: open
---
# PDF del resumen para el médico (cambio aparte)

2026-12-31 · Saúl Pérez (author): dejar el resumen sin opción PDF por ahora y hacer el PDF como su propio cambio.

Pide `product/prd.md` FR-013 y US-08 (Must), sin construir: el API responde 422 a `format: "pdf"`. Antes de PR #58 la
pantalla ofrecía el botón y siempre terminaba en error. Por decidir al abrirlo: qué incluye, cómo se marca lo sensible,
qué pasa con lo excluido, y que un PDF entregado no se puede desactivar como un enlace.
