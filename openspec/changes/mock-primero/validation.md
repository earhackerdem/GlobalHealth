# Validación — el mock primero

Para: Saúl Pérez. Unos 10 minutos en el navegador. No hace falta levantar la app.

1. Abre `product/prototipos/producto-completo.html` (doble clic).
- [ ] Ves el menú en orden: 9 catálogos, luego "Donde se juntan" y "Procesos".
- [ ] Abajo hay una barra con "Copiar feedback", "Aprobar mock" y "Orden y origen".
2. Entra a **Receta ↔ diagnóstico**.
- [ ] La caja amarilla dice "Requiere: Recetas y medicinas, Diagnósticos" y "simulado".
3. Escribe feedback de verdad en las pantallas que quieras, recarga la página.
- [ ] Lo escrito sigue ahí.
4. Pulsa "Copiar feedback" y pégalo en el chat.
- [ ] Llega un bloque por pantalla con su nombre. El agente aplica los cambios y vuelve a correr la capa: la
  barra dice "versión 2" y qué cambió.
5. Cuando te guste, pulsa "Aprobar mock", escribe tu nombre y pega el texto en el chat.
- [ ] El agente corre `make mock-aprobar` y queda `product/prototipos/producto-completo.aprobado.md`.

## Lo que NO hace todavía
- No hay carril elegido en `harness.json`, así que `make track-check` todavía no exige la aprobación aquí. Se activa
  con `make track TO=mvp` si decides construir así lo que sigue.
- El aviso de la alergia a penicilina en Recetas es una propuesta mía, no está en el PRD: dime si se queda.
- El mock no reemplaza los mocks por rebanada que ya aprobaste; es la vista de todo el producto.
