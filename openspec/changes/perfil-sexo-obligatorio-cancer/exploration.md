# Exploration

| Criterio | Cobertura | Evidencia |
|---|---|---|
| SX-1 pregunta obligatoria | ❌ | el sexo es un Select opcional del wizard, `frontend/src/components/Profile/OnboardingWizard.tsx` (paso 1, con «Omitir este paso» y «Ahora no») |
| SX-2 cuentas existentes | ❌ | `frontend/src/routes/_layout/index.tsx:43-48` solo mira `onboarding`; `_layout.tsx` no tiene ninguna puerta |
| SX-3 API | 🟡 | `backend/app/models.py:1403` acepta `female · male · unspecified · null`; `routes/profile.py:293` hace la actualización parcial |
| SX-4 corregir | 🟡 | `EditBasicData.tsx` ya edita el sexo, con «Prefiero no decir» y vacío |
| CX-1, CX-2 cáncer | 🟡 | `ChronicCondition` (`models.py:617-631`) no lo tiene; «otra» ya exige `other_text` (`models.py:862-868`) |
| CX-3, CX-4 resumen | 🟡 | `routes/summary.py:84` indexa `CHRONIC_CONDITION_NAMES[condition]` (`mentions.py:51`): sin la entrada `cancer`, KeyError |

## Restricciones
- Sexo y condición ya van cifrados; no hay migración de esquema.
- El sexo es obligatorio para el paciente, no un requisito legal de esta app: NOM-004 5.2.3 obliga al prestador.
- Seis specs de e2e cierran el onboarding (por UI o API) y quedarían tapados por la pregunta.

## Clasificación
Extensión. Contradice una decisión vigente (`product/dominio.md`, onboarding Q3 «todo omitible»): Saúl Pérez aceptó
el 2026-12-30 la propuesta de hacer del sexo la única excepción.

## Supuestos a confirmar en el plan
- «¿De qué?» es texto libre, no un catálogo de tipos.
- El cáncer no viene marcado «sensible» por defecto (D26: la marca es una nota; el paciente puede prenderla).
- El cáncer vive en la sección «Enfermedades crónicas», sin sección propia.
