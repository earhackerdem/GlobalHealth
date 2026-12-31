---
date: 2026-12-30
status: proposed
title: La capa de revisión del mock debe llevar a las pantallas simuladas
---

# La capa de revisión del mock debe llevar a las pantallas simuladas

**Quién y cuándo.** Earvin Saúl Pérez Ramos (author), 2026-12-30, al revisar el mock `perfil-sexo-obligatorio-cancer`:
al entrar quedó en el expediente y no encontró lo simulado.

**Qué pasa hoy.** `scripts/mock-feedback.py` pinta la barra de revisión solo cuando la URL es la `ruta` del JSON de
revisión; en cualquier otra pantalla no hay nada que diga qué está simulado ni cómo llegar. El estado simulado vive en
memoria: tras responder una pregunta de una sola vez (el sexo), no vuelve a salir hasta reiniciar `make front-mock`.

**Propuesta (harness madre).**
1. Un botón visible en toda pantalla del modo mock que liste las secciones simuladas y navegue a cada una (cada sección
   del JSON declara su ruta).
2. En el mismo botón, «reiniciar datos simulados».
3. Solo existe en modo mock: la capa nunca entra en un build de producción.

4. Lo que vive dentro de un formulario (aquí «Cáncer», tras pulsar «Agregar») también debe poder abrirse desde el botón.
