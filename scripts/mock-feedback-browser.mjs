// Escenarios de navegador de la capa de revisión del mock (scripts/test_mock_feedback.py los corre).
// Uso: node scripts/mock-feedback-browser.mjs MOCK.html copiar|recargar  → imprime una línea JSON con el resultado.
import { chromium } from "playwright";
import { pathToFileURL } from "node:url";

const [, , mock, escenario] = process.argv;
const url = pathToFileURL(mock).href;
const navegador = await chromium.launch();
try {
  const contexto = await navegador.newContext();
  // El portapapeles real no está disponible en headless con file://: se captura lo que la página intenta copiar.
  await contexto.addInitScript(() => {
    window.__copiado = null;
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async (t) => { window.__copiado = t; } },
      configurable: true,
    });
  });
  const pagina = await contexto.newPage();
  await pagina.goto(url);
  const campo = (id) => pagina.locator(`[data-mf-feedback="${id}"]`);
  await campo("carreras").fill("falta la clave de la carrera");
  let resultado;
  if (escenario === "copiar") {
    await campo("materias").fill("ordenar por semestre");
    await pagina.locator("[data-mf-accion=copiar]").click();
    await pagina.waitForFunction(() => window.__copiado !== null);
    resultado = { portapapeles: await pagina.evaluate(() => window.__copiado) };
  } else if (escenario === "recargar") {
    await pagina.reload();
    resultado = { carreras: await campo("carreras").inputValue() };
  } else {
    throw new Error(`escenario desconocido: ${escenario}`);
  }
  console.log(JSON.stringify(resultado));
} finally {
  await navegador.close();
}
