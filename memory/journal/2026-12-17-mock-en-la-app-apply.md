---
date: 2026-12-17
---

# mock-en-la-app: apply de la review del PR #53

Hallazgos aprobados 1 a 18, con las decisiones de producto de Saúl Pérez. Detalle y números en
`openspec/changes/archive/2026-12-17-mock-en-la-app/evidence.md`.

## Applied
- 1, 4, 5, 6, 7, 9, 10, 11 en el backend: `666ded4` (rojo) → `7caa895`.
- 1, 2, 3, 5, 6, 12 en la pantalla: `0f8b0dd`, `7f4f450` → `b286f32`. 13 a 16 son e2e en esos mismos commits.
- 8: `f018407`. 17: `a5edeb2`. 18: el commit que trae esta entrada.
- En 1, `toDocumentProps` no necesitó cambios: ya copia todos los campos de cada entrada del snapshot.

## Bounced
- Ninguno.

## Debt
- Purgar los snapshots de enlaces vencidos o apagados (diferido por decisión).
- `_get_or_create_profile` no resiste dos primeras lecturas simultáneas: `UniqueViolation` en
  `patient_profile_user_id_key` y 500. Apareció corriendo el e2e en paralelo; es anterior a este cambio. El helper del
  e2e reintenta; el bug sigue.
- Archivar una receta no apaga enlaces activos (la decisión cubrió borrar y quitar una medicina).
- La vista previa de `/resumen` marca las medicinas que se caen, pero no enseña vacía la narrativa que el servidor va a
  vaciar.
- El matcher está duplicado en TypeScript para la vista previa (`mentions.ts`): se cambian juntos.
- El aviso de «enlace anterior» vive en el estado de la pantalla: al recargar se pierde.

## Pendiente de una persona
- Re-aprobar `/resumen` (v5) y `/compartido` (v2): el código cambió y sus aprobaciones vencieron.
