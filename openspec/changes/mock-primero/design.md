# Design

Status: APPROVED
Approved: 2026-12-08, by Saúl Pérez (author): «plan approved»

## Context
Carril `mvp` de 0.5.12 (`docs/tracks.md`, `scripts/track.py`, `scripts/design-prompt.py`). Los mocks de este repo
están en `product/prototipos/` y son HTML de una sola página. Patrón de feedback tomado de las páginas de revisión de
los harnesses de contenido (campo por pieza, botón de copiar, texto pegado en el chat).

## Goals / Non-Goals
**Goals:** feedback por sección, orden catálogos → convergencia, origen de datos, aprobación con huella, docs.
**Non-Goals:** un generador de mocks (el mock lo sigue haciendo el agente o una herramienta externa); feedback por
clic en cualquier elemento (Saúl eligió por sección); servidor o backend (todo es un archivo local); un hook nuevo
(se exige en `track-check`, sin sumar fricción).

## Interface contract
**Marcas en el mock** (las pone quien hace el mock):
- `data-seccion="<id>"` y `data-titulo="<texto>"` en cada pantalla o bloque revisable.
- `data-tipo="catalogo|convergencia|proceso"` (por defecto `catalogo`).
- `data-requiere="<id>,<id>"` (opcional).
- `data-origen="simulado|real:<fuente>"` (por defecto `simulado`).

**`scripts/mock-feedback.py MOCK.html [--version N] [--cambios "texto"] [--check]`**
- Quita la capa anterior (entre `<!-- harness:mock-feedback:start -->` y `…:end -->`) y la vuelve a inyectar antes de
  `</body>`. Sin `--version`, sube en uno la de la capa anterior (o empieza en 1).
- La huella es `sha256` del HTML sin la capa. Va en la capa (`data-huella`) para el botón de aprobar.
- Valida requisitos y ciclos: código 1 con el motivo, sin escribir. Sin secciones marcadas: código 1.
- `--check`: solo valida e imprime el orden de captura.
- Textos de la capa en el idioma de `<html lang>` (`es` o `en`; otro idioma usa `en`).
- La capa: barra fija con nombre, versión, cambios, resumen de origen, orden de captura, "Copiar feedback" y "Aprobar
  mock" (pide el nombre y copia el texto de aprobación); por sección, etiqueta de origen, "Requiere: …" y un campo de
  texto guardado en `localStorage` con clave `mock:<slug>:<id>` (sin versión, para que el feedback sobreviva a una
  iteración hasta que la persona lo borre).

**`scripts/mock-feedback.py --aprobar MOCK.html --por "<nombre>"`** escribe `product/prototipos/<slug>.aprobado.md`
con frontmatter `mock`, `version`, `aprobado_por`, `fecha`, `huella`. El agente lo corre cuando la persona pega el
texto de aprobación en el chat.

**`make mock-feedback FILE=… [VERSION=…] [CAMBIOS=…]`**, **`make mock-aprobar FILE=… APROBADO_POR=…`**.

**`scripts/track.py check`** (carril `mvp`): para cada `*.aprobado.md`, recalcula la huella de su mock; problema si
ninguno existe ("no approved mock …") o si una huella no coincide ("mock <slug> changed since its approval …").

## Decisions
1. **Una capa inyectada por script**, no una plantilla de mock: sirve igual para mocks de v0, Lovable o el agente.
2. **Huella sin la capa**: iterar la versión o los cambios no invalida una aprobación; cambiar una pantalla sí.
3. **Aprobación por texto pegado**: el HTML local no puede escribir en el repo; el chat es el canal, como el feedback.
4. **Exigir en `track-check`**, no en un hook: cero fricción mientras se itera; la exigencia llega al construir.

## Test plan (one row per scenario, mandatory)
Pruebas en `scripts/test_mock_feedback.py` (unittest, sin dependencias) y la parte de navegador con Playwright
(`scripts/mock-feedback-browser.mjs`, con el Playwright de `frontend/`; la prueba se salta con aviso si no está).
| Spec · scenario | Test |
|---|---|
| Copiar el feedback de dos secciones | `test_mock_feedback.py::test_navegador_copiar_dos_secciones` |
| Recargar no pierde lo escrito | `test_mock_feedback.py::test_navegador_recargar_conserva` |
| Inyectar dos veces | `test_mock_feedback.py::test_inyectar_dos_veces_una_capa` |
| Convergencia después de sus catálogos | `test_mock_feedback.py::test_orden_catalogos_primero` |
| Requisito inexistente | `test_mock_feedback.py::test_requisito_inexistente` |
| Ciclo | `test_mock_feedback.py::test_ciclo` |
| Sin marca, simulado | `test_mock_feedback.py::test_origen_por_defecto` |
| Fuente real | `test_mock_feedback.py::test_origen_real` |
| Mock aprobado vigente | `test_mock_feedback.py::test_track_check_aprobado_vigente` |
| Mock cambiado después de aprobarlo | `test_mock_feedback.py::test_track_check_mock_cambiado` |
| Reinyectar la capa no invalida la aprobación | `test_mock_feedback.py::test_huella_estable_al_reinyectar` |

## Validation
Después de las pruebas, un mock de GlobalHealth completo hecho con este flujo: catálogos (perfil, antecedentes
familiares, recetas y medicinas, enfermedades, cirugías, hábitos) y convergencias (receta enlazada a un diagnóstico,
crónica enlazada a un diagnóstico), todo con datos simulados. Saúl lo revisa con la capa y deja feedback real.

## Risks / Trade-offs
- [Un mock externo sin marcas `data-seccion`] → el script falla con un mensaje que explica qué marcar.
- [`localStorage` en `file://` varía por navegador] → Chrome y Safari lo guardan por archivo; si falla, el feedback
  sigue funcionando sin persistir y la barra lo avisa.
- [Archivo fuera del template] → al cosechar, los textos del harness pasan a inglés (D9) y la skill queda genérica.
