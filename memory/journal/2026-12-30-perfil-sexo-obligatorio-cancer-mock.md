---
date: 2026-12-30
---
# perfil-sexo-obligatorio-cancer: investigación, plan y mock en la app

**Who:** Earvin Saúl Pérez Ramos (author), con Claude Code. Rama `feat/perfil-sexo-obligatorio-cancer`, sin commit.

**Intent:** atender el feedback de un fisioterapeuta (historia clínica, gineco-obstétricos, oncológicos, sexo).

**Done:**
- Investigación en `memory/research/historia-clinica.md` y fila en el inbox.
- Cambio OpenSpec con `design.md` en DRAFT. Decisiones de Saúl: sexo obligatorio; «¿De qué?» texto libre; cáncer no
  sensible por defecto, dentro de crónicas.
- Mock en la app (`make front-mock`): pregunta del sexo, solo Mujer u Hombre al editar, cáncer con «¿De qué?».
- Dos propuestas en `memory/meta-improvements/`: `epe-2-plan` no apunta al mock en la app; variable `stage`.

**Verification:** `tsc --noEmit` sin errores; biome limpio; recorrido headless del mock sin errores de página.
`openspec validate --strict` pasó antes de construir el mock. No se corrieron pytest ni la suite e2e.

**Incident:** un `pkill -f "node_modules/.bin/vite" -n` tomó `-n` como segundo patrón y mató procesos de la máquina de
Saúl (VS Code, navegador, otras sesiones). Se paran procesos propios con TaskStop o por PID.

**Debt:**
- Aprobación del mock y «plan aprobado».
- Backend, pruebas, decisión en `memory/decisions/`, `product/dominio.md` y FR-027.
- `frontend/src/client/types.gen.ts` editado a mano: regenerar con el backend.
