---
date: 2026-12-31
state: deferred
anchor: journal: 2026-12-31 · PR #58, revisión y arreglos
---
Ronda 1 de resumen-enlaces-y-sensible (PR #58): hallazgos bajos que no entraron. V4 (URL y QR de un enlace ya muerto siguen en pantalla), V5 (vencidos listados con la página abierta), V6 (vencimiento según el reloj del equipo), V10 (fragmento vacío en `ShareCard`), V11 (exclusión pegada si la receta se edita en otro lado), P5 y P6 (diferencias del mock con el backend), P7 (la marca no se ve en el detalle de la receta), P8 (la renovación de una medicina marcada empieza sin marca) y, de P1 y P10, el comentario ya falso de `health_records.py:221` y la marca de medicina en la spec de `clinical-records`.

**Verdict and why:** deferred. Saúl Pérez aprobó las seis medias y las bajas baratas; estas fallan hacia lo seguro, son anteriores al PR o piden decisión de producto.
