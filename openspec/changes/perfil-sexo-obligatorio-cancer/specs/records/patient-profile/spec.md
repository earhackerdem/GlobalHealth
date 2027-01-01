# Spec Delta

## ADDED Requirements

### Requirement: El sexo es obligatorio
El sistema SHALL pedir el sexo (Mujer u Hombre) a todo paciente con consentimiento vigente que no lo tenga, antes de
mostrarle cualquier pantalla salvo la de ajustes de la cuenta, y SHALL NOT aceptar que se borre ni otro valor.

#### Scenario: Cuenta nueva (SX-1)
- **GIVEN** una cuenta recién creada que acaba de aceptar el consentimiento
- **WHEN** aparece la pregunta «¿Cuál es tu sexo?»
- **THEN** no hay cómo omitirla, «Continuar» está desactivado hasta elegir, y al elegir «Mujer» sigue el onboarding

#### Scenario: Cuenta que ya existía (SX-2)
- **GIVEN** una cuenta con el onboarding cerrado y el sexo vacío o «Prefiero no decir»
- **WHEN** inicia sesión o abre `/expediente` directamente
- **THEN** ve la pregunta; al contestar «Hombre» llega a su expediente y no se le vuelve a preguntar

#### Scenario: La API no acepta otra cosa (SX-3)
- **GIVEN** un paciente con sexo `female`
- **WHEN** envía `sex: null` o `sex: "unspecified"`
- **THEN** recibe 422 y su sexo sigue siendo `female`

#### Scenario: Se puede corregir (SX-4)
- **GIVEN** un paciente con sexo «Mujer»
- **WHEN** abre «Editar datos básicos»
- **THEN** las únicas opciones son «Mujer» y «Hombre», y puede cambiarlo

## MODIFIED Requirements

### Requirement: Perfil básico del paciente
El sistema SHALL permitir al paciente con consentimiento vigente guardar y editar su perfil básico: fecha de
nacimiento (nunca futura según la fecha de hoy en Ciudad de México, America/Mexico_City), sexo (mujer / hombre) y alergias a medicamentos (texto libre).
El sexo SHALL ser obligatorio y los demás campos opcionales (el perfil parcial es válido); todos SHALL almacenarse
cifrados en reposo. Donde el perfil se muestre, la edad SHALL derivarse de la fecha de nacimiento a la fecha actual.

#### Scenario: Guardar el perfil básico y ver la edad
- **GIVEN** una paciente con consentimiento vigente y fecha actual 2026-10-19
- **WHEN** guarda fecha de nacimiento 1990-03-15, sexo "Mujer" y alergias "penicilina"
- **THEN** su perfil muestra esos datos y la edad "36 años", y los valores quedan cifrados en reposo

#### Scenario: Fecha de nacimiento futura rechazada
- **WHEN** el paciente intenta guardar como fecha de nacimiento la de pasado mañana
- **THEN** el sistema la rechaza con un mensaje en es-MX y el perfil no cambia

#### Scenario: «Hoy» es el de Ciudad de México
- **GIVEN** son las 20:00 del 2026-03-10 en Ciudad de México (02:00 del 2026-03-11 en UTC)
- **WHEN** el paciente guarda fecha de nacimiento 2026-03-11
- **THEN** el sistema la rechaza con «La fecha de nacimiento no puede estar en el futuro»; y si guarda
  2026-03-10, la acepta

#### Scenario: La pantalla usa el mismo «hoy», no el del aparato
- **GIVEN** el aparato está en la zona de Tokio y son las 20:00 del 2026-03-10 en Ciudad de México (ya 2026-03-11
  en Tokio)
- **WHEN** el paciente escribe como fecha de nacimiento 2026-03-11
- **THEN** la pantalla le dice «La fecha de nacimiento no puede ser futura» sin enviar nada; con 2026-03-10 no hay
  mensaje

#### Scenario: Perfil vacío es válido
- **GIVEN** un paciente con sexo "Hombre" y ningún otro dato
- **WHEN** guarda el perfil sin llenar ningún otro campo
- **THEN** el sistema lo acepta y el perfil se muestra con solo el sexo, editable

### Requirement: Onboarding una sola vez tras el consentimiento
El sistema SHALL ofrecer el onboarding de perfil después de que el paciente acepte el consentimiento y conteste su
sexo, una sola vez por cuenta: tanto completarlo como omitirlo ("Ahora no") SHALL registrarse y el
onboarding NO SHALL volver a ofrecerse en sesiones posteriores; omitirlo SHALL llevar directo al expediente.

#### Scenario: Omitir lleva al expediente y no se repite
- **GIVEN** una cuenta recién creada que aceptó el consentimiento y contestó su sexo
- **WHEN** el paciente elige "Ahora no, llévame a mi expediente" y después cierra sesión y vuelve a entrar
- **THEN** la primera vez aterriza en el expediente sin llenar nada más y en el siguiente inicio de sesión el
  onboarding no se le vuelve a ofrecer

#### Scenario: Completarlo tampoco se repite
- **GIVEN** un paciente que completó el onboarding con sus datos
- **WHEN** vuelve a iniciar sesión
- **THEN** entra directo al expediente y sus datos siguen en "Mi perfil médico"

### Requirement: Nada del onboarding es obligatorio
Cada paso del onboarding SHALL poder omitirse por separado y ningún campo del onboarding SHALL ser obligatorio (el
sexo se pide antes y no es parte de él); lo capturado u omitido SHALL poder completarse y corregirse después desde
la pantalla "Mi perfil médico".

#### Scenario: Omitir por pasos y completar después
- **WHEN** el paciente omite el paso de datos básicos, llena solo "Diabetes: madre" en antecedentes y guarda
- **THEN** el perfil queda con su sexo y ese dato, y desde "Mi perfil médico" puede agregar su fecha de nacimiento
  más tarde

### Requirement: Registros de enfermedades crónicas
El sistema SHALL permitir al paciente con consentimiento vigente agregar, editar y eliminar registros en la sección
de enfermedades crónicas, con: condición (catálogo de trece — diabetes tipo 2, hipertensión, asma, hipotiroidismo,
colesterol alto, EPOC, artritis, epilepsia, cáncer, depresión, ansiedad, trastorno bipolar, consumo de alcohol u otras
sustancias — u "otra" con texto; **requerida**); en "Cáncer", "¿De qué?" (texto, **requerido**); marca **"Sensible"**; estado (*Activa* o *Ya no la tengo*); desde
cuándo y, solo si ya no la tiene, hasta cuándo, ambos con la mecánica de "cuándo"; tratamiento actual; diagnóstico
del expediente que la respalda; nota. La marca "Sensible" SHALL venir prendida por defecto en depresión, ansiedad,
trastorno bipolar y consumo de alcohol u otras sustancias, y apagada en las demás; el paciente SHALL poder prenderla
o apagarla en cualquier crónica. "Hasta" SHALL rechazarse cuando es claramente anterior a "desde". El diagnóstico
enlazado SHALL ser un diagnóstico (no una receta) del expediente del mismo paciente. Las mismas reglas de registro
vacío, aislamiento y confirmación al eliminar de las secciones de eventos SHALL aplicar.

#### Scenario: Crónica de la lista con tratamiento (B-1, B-3)
- **GIVEN** un paciente nacido el 15/03/1990, sin crónicas
- **WHEN** registra "Hipotiroidismo", activa, desde los 31 años, con tratamiento "Levotiroxina 50 mcg en ayunas"
- **THEN** la sección dice "1 registro" y la lista muestra "Hipotiroidismo · desde los 31 años (≈2021) · activa ·
  Levotiroxina 50 mcg en ayunas", sin la marca "sensible"

#### Scenario: Cáncer con «¿De qué?» (CX-1)
- **GIVEN** un paciente nacido el 15/03/1990, sin crónicas
- **WHEN** elige "Cáncer", escribe "tiroides", "Ya no la tengo", desde los 25 años y hasta los 27
- **THEN** la lista muestra "Cáncer: tiroides" con sus edades, sin la marca "sensible"

#### Scenario: Cáncer sin decir de qué (CX-2)
- **WHEN** el paciente elige "Cáncer" y guarda con «¿De qué?» vacío o con un carácter invisible
- **THEN** se rechaza con «Escribe de qué fue el cáncer» junto al campo y no se guarda nada

#### Scenario: Cáncer en el resumen para el médico (CX-3)
- **GIVEN** un paciente con "Cáncer: mama" sin la marca "sensible"
- **WHEN** abre el resumen y crea un enlace
- **THEN** el médico ve "Cáncer: mama"

#### Scenario: Cáncer sensible dejado fuera de un enlace (CX-4)
- **GIVEN** "Cáncer: mama" marcado "sensible" y una nota de otra crónica que dice "antes del cáncer"
- **WHEN** el paciente lo deja fuera de un enlace
- **THEN** el médico no ve el registro ni la palabra "cáncer" en los textos libres compartidos

#### Scenario: Salud mental marcada como sensible por defecto (B-1b)
- **GIVEN** un paciente sin crónicas
- **WHEN** elige "Ansiedad" en la lista y guarda sin tocar el interruptor "Sensible"
- **THEN** la crónica se guarda con la marca "Sensible" prendida y la lista la muestra como "sensible"

#### Scenario: El paciente decide la marca sensible (B-1b)
- **GIVEN** un paciente con "Hipertensión" registrada sin la marca, y que registra "otra" con el texto "TOC"
- **WHEN** prende "Sensible" en "TOC" y también en "Hipertensión" al editarla
- **THEN** las dos se muestran como "sensible"; al apagarla de nuevo en "Hipertensión", deja de mostrarse así

#### Scenario: Ya no la tengo, con desde y hasta (B-2)
- **GIVEN** un paciente nacido el 15/03/1990
- **WHEN** registra "Asma", "Ya no la tengo", desde "En la primaria" y hasta los 16 años
- **THEN** la lista muestra "Asma · desde la primaria (≈1996–2001) · hasta los 16 años (≈2006)"

#### Scenario: "Hasta" antes de "desde" (B-2)
- **GIVEN** un paciente que registra "Epilepsia", "Ya no la tengo", desde los 20 años
- **WHEN** pone hasta los 12 años y guarda
- **THEN** el sistema lo rechaza con el mensaje es-MX "No puede ser antes de «desde cuándo»" junto al campo
  "¿Hasta cuándo?" y no guarda nada

#### Scenario: "Hasta" con estado activa no se guarda (B-2)
- **GIVEN** una crónica "Ya no la tengo" con hasta los 16 años
- **WHEN** el paciente la edita a "Activa" y guarda
- **THEN** la crónica queda activa y sin "hasta"

#### Scenario: Enlace a un diagnóstico del expediente (B-4)
- **GIVEN** un paciente con el diagnóstico "Hipotiroidismo subclínico" en su expediente
- **WHEN** registra "Hipotiroidismo" y elige ese diagnóstico como respaldo
- **THEN** la lista muestra "Respaldo: Hipotiroidismo subclínico"; el selector solo ofrece diagnósticos, no
  recetas

#### Scenario: Enlace a un diagnóstico que no es suyo (B-4)
- **GIVEN** dos pacientes A y B, B con un diagnóstico en su expediente
- **WHEN** A intenta guardar una crónica enlazada al diagnóstico de B, a una receta propia o a un id que no existe
- **THEN** las tres se rechazan con el mismo mensaje es-MX "Ese diagnóstico no está en tu expediente" y nada se
  guarda

#### Scenario: Falta la condición (B-1)
- **GIVEN** un paciente que llena "desde" y "tratamiento" de una crónica nueva
- **WHEN** guarda sin elegir condición, o eligiendo "otra" sin texto
- **THEN** el sistema lo rechaza con el mensaje es-MX "Elige la condición o escribe cuál es" junto al campo
