---
date: 2026-12-30
status: proposed
---
Variable de etapa en `harness.json`: antes del lanzamiento no se cuida la compatibilidad

**Why:** pedido de Earvin Saúl Pérez Ramos (author), 2026-12-30: el producto no ha salido de su máquina y se están
tomando cuidados de producción (migraciones de corrección, cuentas existentes). Esos cuidados valen desde que hay
usuarios reales.

**Where it lives:** template `earhackerdem/harness`. Propuesta: `"stage": "pre-release" | "released"`. En
`pre-release` se permite reescribir migraciones (una línea base), romper la API y no escribir backfills; en
`released`, migraciones solo hacia adelante y expand–contract. El paso a `released` lo decide una persona. Es
independiente de `track` (mvp | quality), que decide cuánta prueba se exige.

**Estado 2026-12-31:** implementada y mergeada en el harness (PR #29 y #30). Pasa a `applied` en el PR del `make harness-update` que la traiga.
