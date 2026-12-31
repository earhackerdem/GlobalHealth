## Historia clínica: qué pide la norma y qué falta (verificado 2026-12-30) <a id="historia-clinica"></a>
Origen: feedback de un fisioterapeuta (2026-12-30), que dio un formato de historia clínica de fisioterapia, pidió
buscar la historia clínica «en la OMS», anexar lo gineco-obstétrico y oncológico, y pedir el género.

- **Fact:** NOM-004-SSA3-2012 6.1.1 fija el interrogatorio mínimo: ficha de identificación, grupo étnico (en su
  caso), antecedentes heredofamiliares, personales patológicos (incluye tabaco, alcohol y otras sustancias) y no
  patológicos, padecimiento actual (con tratamientos previos) e interrogatorio por aparatos y sistemas. 6.1.2 pide
  exploración física (signos vitales, peso, talla). **No enumera antecedentes gineco-obstétricos ni oncológicos.**
- **Source:** texto DOF 2012-10-15, leído en la copia
  https://transparencia.info.jalisco.gob.mx/sites/default/files/NOM004SSA32012%20Del%20Expediente%20Clinico.pdf ·
  consulted 2026-12-30
- **Confidence:** [VERIFIED]
- **Re-check if:** la NOM-004 se modifica o se sustituye.

- **Fact:** La misma norma exige **sexo** (no «género») en los datos generales del expediente (5.2.3) y en las notas
  médicas (5.9). Obliga al prestador, no a una app del paciente (2 y 5.1).
- **Source:** mismo texto · consulted 2026-12-30
- **Confidence:** [VERIFIED]
- **Re-check if:** —

- **Fact:** No se encontró un formato universal de historia clínica publicado por la OMS; publica formatos
  estandarizados para casos concretos (p. ej. urgencias).
- **Source:** https://www.who.int/tools/standardized-clinical-forms (visto en resultados de búsqueda, no leído) ·
  consulted 2026-12-30
- **Confidence:** NOT VERIFIED (una ausencia en una búsqueda no prueba que no exista)
- **Re-check if:** el fisioterapeuta señala un documento concreto de la OMS.

- **Fact:** NOM-007-SSA2-2016 (embarazo, parto y puerperio) pide identificar antecedentes de embarazos previos por
  interrogatorio (5.2.1.1.3) y registrar antecedentes gineco-obstétricos en el carnet perinatal.
- **Source:** https://www.gob.mx/cms/uploads/attachment/file/512098/NOM-007-SSA2-2016.pdf (fragmentos de búsqueda,
  texto no leído completo) · consulted 2026-12-30
- **Confidence:** NOT VERIFIED
- **Re-check if:** antes de escribir la story gineco-obstétrica: leer la norma completa.

- **Fact:** Campos habituales del apartado gineco-obstétrico: menarca, ritmo y duración, fecha de última
  menstruación, menopausia, gestas/partos/cesáreas/abortos, embarazo actual, lactancia, anticonceptivo, último
  Papanicolaou y última mastografía.
- **Source:** formatos docentes (secundarios); falta fuente primaria o la confirmación de un médico
- **Confidence:** NOT VERIFIED
- **Re-check if:** antes de la story. Tamizajes y edades: NOM-041-SSA2-2011 y NOM-014-SSA2-1994 (no leídas).

### Brecha de la app contra 6.1.1 y el feedback (verificado en código 2026-12-30)
- Sexo: existe, opcional, con «Prefiero no decir» (`backend/app/models.py:1403`); la decisión vigente es «todo
  omitible» (`product/dominio.md`, rebanada onboarding, Q3).
- No hay: gineco-obstétricos, tamizajes, cáncer personal (`ChronicCondition`, `backend/app/models.py:617`, no lo
  incluye; solo «otra»), tipo de cáncer familiar como opción (`backend/app/models.py:1447` es «cancer» genérico),
  motivo de consulta, interrogatorio por aparatos, vacunación, signos vitales.
- El formato de fisioterapia recibido es de un tercero (descargado de uDocz): no entra al repo. Su goniometría,
  fuerza muscular, marcha y postura las llena el terapeuta, no el paciente.
