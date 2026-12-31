# Proposal

**Origin:** feedback de un fisioterapeuta, recibido por Saúl Pérez (autor) el 2026-12-30; `memory/research/historia-clinica.md`.
**Triage:** un cambio (EPE): toca `code` y cambia una decisión vigente («todo omitible») — 2026-12-30.

## Why

El sexo decide qué preguntas médicas aplican (lo gineco-obstétrico viene después) y hoy es opcional. Y quien tiene o
tuvo cáncer solo puede anotarlo como «otra» enfermedad crónica.

Como paciente, quiero que la app sepa mi sexo y me deje anotar un cáncer como tal, para que el médico lo vea sin
tener que acordarme de decirlo.

## What Changes

- **BREAKING:** el sexo (Mujer u Hombre) es obligatorio. Se pide tras el consentimiento, antes de cualquier otra
  pantalla; a las cuentas que no lo tienen (vacío o «Prefiero no decir») se les pide una vez.
- **BREAKING:** la API deja de aceptar `unspecified` y el borrado del sexo.
- «Cáncer» entra al catálogo de la sección de enfermedades crónicas, con «¿De qué?» requerido.

## Capabilities

### Modified Capabilities
- `records/patient-profile`: sexo obligatorio y cáncer en las crónicas.

## Impact

API del perfil, web (`_layout`, onboarding, editar datos básicos, crónicas), nombres de condiciones del resumen
compartido y los e2e que omiten el onboarding.

**Fuera:** gineco-obstétricos y tamizajes (siguiente story, tras leer NOM-007, NOM-041 y NOM-014); tipo de cáncer en
antecedentes familiares; la app Android (solo lee el perfil).
