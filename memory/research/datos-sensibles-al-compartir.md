# Cómo tratan otros los datos sensibles al compartir un expediente o resumen

Consultado el 2026-12-17, para D26.

- **HL7 International Patient Summary (IG 2.0.1, informativo).** [VERIFIED, página leída] Considera altamente sensibles
  salud mental, consumo de drogas y salud sexual; permite excluirlos según los permisos de quien recibe. «Any redaction
  of data must address any increase in risks to Medical Safety» y «The trade-off between Privacy and Safety is a policy.
  The IPS specification does not define this policy». Avisa que excluir por etiqueta no limpia el texto narrativo.
  <https://hl7.org/fhir/uv/ips/en/Privacy-and-Security-Considerations.html>
- **NHS Summary Care Record (Inglaterra).** [PARTIAL: resumen de buscador sobre la página oficial, que no cargó] Excluye
  por defecto fertilidad, interrupciones del embarazo, reasignación de género e ITS; el paciente puede pedir que se
  incluyan. <https://www.england.nhs.uk/long-read/summary-care-records/>
- **My Health Record (Australia).** [PARTIAL: resumen de buscador; el sitio respondió 403] El paciente puede ocultar un
  documento o restringirlo a ciertas organizaciones; un documento oculto sigue apareciendo en la lista, sin poder
  abrirse; el acceso de emergencia ve lo restringido, no lo borrado.
  <https://www.digitalhealth.gov.au/initiatives-and-programs/my-health-record/privacy-and-access/restrict-access-or-remove-documents-in-your-record>
  <https://www.oaic.gov.au/privacy/your-privacy-rights/health-information/my-health-record/manage-your-my-health-record>
- **Apple Health, Share with Provider.** [PARTIAL: resumen de buscador sobre soporte de Apple] El paciente elige qué
  temas comparte con cada proveedor y puede dejar de compartir.
  <https://support.apple.com/guide/healthregister/apd531bc6215/web>
- **MyChart, Share Everywhere (Epic).** [PARTIAL: resumen de buscador] Código de un solo uso; el médico ve medicamentos,
  alergias, problemas de salud y vacunas. No se encontró qué hace con categorías sensibles.
  <https://shareeverywhere.epic.com/FAQ>
