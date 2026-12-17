## ADDED Requirements

### Requirement: Feedback por sección dentro del mock
El harness SHALL inyectar en un mock HTML un campo de feedback por cada elemento marcado con `data-seccion`, y un
botón que copia al portapapeles un bloque con la versión del mock y el feedback de cada sección no vacía. El texto
escrito SHALL sobrevivir a recargar la página.

#### Scenario: Copiar el feedback de dos secciones
- **GIVEN** un mock con las secciones `carreras` y `materias`, versión 2
- **WHEN** la persona escribe en las dos y pulsa "Copiar feedback"
- **THEN** el portapapeles tiene un bloque que empieza con el nombre del mock y `v2`, y un apartado por sección con su
  título, su id y el texto

#### Scenario: Recargar no pierde lo escrito
- **GIVEN** feedback escrito en `carreras`
- **WHEN** la persona recarga la página
- **THEN** el texto sigue en el campo de `carreras`

#### Scenario: Inyectar dos veces
- **WHEN** se corre el script dos veces sobre el mismo mock
- **THEN** el HTML tiene una sola capa de revisión

### Requirement: Orden de captura, catálogos primero
El harness SHALL mostrar el orden en que se capturan los datos a partir de `data-tipo` (`catalogo`, `convergencia`,
`proceso`) y `data-requiere` (ids de secciones), con los catálogos primero, y SHALL fallar si una sección requiere una
que no existe o si hay un ciclo.

#### Scenario: Convergencia después de sus catálogos
- **GIVEN** `asignar-materias` de tipo `convergencia` que requiere `mentores,materias`
- **WHEN** se inyecta la capa
- **THEN** el orden de captura lista `mentores` y `materias` antes de `asignar-materias`, y la sección muestra
  "Requiere: Mentores, Materias"

#### Scenario: Requisito inexistente
- **GIVEN** una sección que requiere `aulas` y no hay sección `aulas`
- **WHEN** se corre el script
- **THEN** sale con código 1 y nombra `aulas`, sin escribir el archivo

#### Scenario: Ciclo
- **GIVEN** `a` requiere `b` y `b` requiere `a`
- **WHEN** se corre el script
- **THEN** sale con código 1 y nombra el ciclo

### Requirement: Origen de los datos visible
El harness SHALL etiquetar cada sección como "simulado" salvo que declare `data-origen="real:<fuente>"`, y SHALL
mostrar un resumen de qué secciones usan datos reales y de qué fuente.

#### Scenario: Sin marca, simulado
- **GIVEN** una sección sin `data-origen`
- **THEN** su etiqueta dice "simulado" y el resumen la cuenta como simulada

#### Scenario: Fuente real
- **GIVEN** una sección con `data-origen="real:API /api/v1/recetas"`
- **THEN** su etiqueta dice "real" y el resumen nombra `API /api/v1/recetas`

### Requirement: Aprobación registrada y vigente
El harness SHALL registrar la aprobación de un mock en `product/prototipos/<slug>.aprobado.md` con versión, quién,
fecha y la huella del contenido del mock (sin la capa de revisión), y `make track-check` en el carril `mvp` SHALL
reportar un problema si no hay ningún mock aprobado o si un mock aprobado cambió después de su aprobación.

#### Scenario: Mock aprobado vigente
- **GIVEN** el carril `mvp` y un mock aprobado sin cambios desde entonces
- **WHEN** corre `make track-check`
- **THEN** no reporta problemas del mock

#### Scenario: Mock cambiado después de aprobarlo
- **GIVEN** un mock aprobado al que después se le cambió una pantalla
- **WHEN** corre `make track-check`
- **THEN** reporta que la aprobación de ese mock ya no vale y cómo renovarla

#### Scenario: Reinyectar la capa no invalida la aprobación
- **GIVEN** un mock aprobado
- **WHEN** se vuelve a correr el script con otra versión o cambios
- **THEN** la huella del contenido no cambia
