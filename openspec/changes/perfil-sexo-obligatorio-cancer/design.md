# Design

Status: DRAFT
Approved by: <name (role)> on YYYY-MM-DD

## Context
Ver proposal.md y exploration.md.

## Goals / Non-Goals
**Goals:** sexo presente en todo paciente que usa la web; cáncer personal registrable y visible al médico.
**Non-Goals:** gineco-obstétricos, tamizajes, cáncer familiar por tipo, puerta en Android, migrar datos guardados.

## Interface contract
- `PUT /profile`: `sex` acepta `"female" | "male"`; ausente = no se toca; `null` o cualquier otro valor → 422 y no
  cambia nada. `GET /profile` sigue devolviendo lo guardado (`null` o `"unspecified"` en cuentas viejas).
- `ChronicCondition` suma `"cancer"`. Con `condition="cancer"`, `other_text` es requerido (mismo criterio de texto
  visible que «otra»); si falta → 422 «Escribe de qué fue el cáncer».
- `CHRONIC_CONDITION_NAMES["cancer"] = ("Cáncer",)`.
- Web: `data-testid="sex-gate"`, grupo «¿Cuál es tu sexo?» con chips «Mujer» y «Hombre» (D18), botón «Continuar»
  desactivado sin elección y mientras envía (D20).
- Título de la entrada: «Cáncer: {other_text}».

## Decisions
- **La puerta va en `_layout.tsx`**, en lugar del `Outlet`, cuando hay consentimiento y el sexo no es `female` ni
  `male`; `/settings` queda libre para poder borrar la cuenta. Descartado: ponerla solo en la home (un enlace directo
  a `/expediente` la salta). Mientras se cargan consentimiento y perfil no se pinta el contenido.
- **El sexo sale del wizard**: ya se contestó antes. El wizard conserva sus tres pasos.
- **Sin enforcement en el resto de la API** (p. ej. al cerrar el onboarding): la puerta es de la web; la API solo
  impide borrar o poner otro valor.
- **«¿De qué?» reutiliza `other_text`**: sin esquema nuevo. Un catálogo de tipos llega cuando una regla lo necesite.
- Decisión nueva en `memory/decisions/` (sexo obligatorio, excepción a «todo omitible») y `product/dominio.md`
  actualizado en el mismo cambio.
- **Citadores:** `product/dominio.md` (onboarding Q3 y catálogo de perfil; lista de crónicas), `product/prd.md`
  FR-027, `openspec/specs/records/patient-profile/spec.md`, prototipos (no se editan).

## Test plan (one row per scenario, mandatory)
| Spec · scenario | Test |
|---|---|
| SX-1 Cuenta nueva | e2e `profile.spec.ts` |
| SX-2 Cuenta que ya existía (home y enlace directo) | e2e `profile.spec.ts` |
| SX-3 La API no acepta otra cosa | pytest `test_profile.py` |
| SX-4 Se puede corregir | e2e `profile.spec.ts` |
| Perfil vacío es válido · Omitir por pasos · Omitir/Completar no se repite | e2e y pytest existentes, ajustados |
| CX-1 Cáncer con «¿De qué?» | e2e `profile-history.spec.ts` + pytest |
| CX-2 Cáncer sin decir de qué | pytest |
| CX-3 Cáncer en el resumen | pytest `test_summary.py` |
| CX-4 Cáncer sensible fuera del enlace | pytest `test_summary.py` |

## Non-functional constraints addressed
Dato sensible cifrado como hoy (D13); es-MX; sin migración.

## Risks / Trade-offs
- [Personas intersex o que no quieren contestar no pueden usar la app sin elegir] → se acepta; queda en la decisión.
- [La app Android muestra el sexo pero no lo pide] → quien solo use Android conserva el vacío hasta entrar a la web.
- [Regenerar el cliente reformatea todo] → regenerar y commitear solo los archivos del contrato
  (`memory/inbox/2026-10-12-scripts-generate-client-sh-reformatea-todo.md`).

## Gate that closes the work
pytest del backend, `bunx tsc -p tsconfig.json --noEmit`, Playwright como en CI (backend reconstruido y prestart),
`openspec validate perfil-sexo-obligatorio-cancer --strict` y `make tdd-check`.
