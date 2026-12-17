// Desktop and phone screenshots of one screen in mock mode, without the review
// layer. Used by `make mock-aprobar-app`: node mock/screenshots.mjs /resumen <outDir>
import path from "node:path"
import { chromium } from "@playwright/test"
import { createServer } from "vite"

const [route, outDir] = process.argv.slice(2)
if (!route || !outDir) {
  console.error("usage: node mock/screenshots.mjs <route> <outDir>")
  process.exit(2)
}

process.env.VITE_MOCK = "1"
process.env.MOCK_OVERLAY = "0"
process.env.MOCK_PORT = "5189"

const server = await createServer()
await server.listen()
const browser = await chromium.launch()
try {
  const shots = [
    ["escritorio", { viewport: { width: 1280, height: 900 } }],
    [
      "celular",
      {
        viewport: { width: 412, height: 915 },
        deviceScaleFactor: 2,
        isMobile: true,
        hasTouch: true,
      },
    ],
  ]
  for (const [name, options] of shots) {
    const context = await browser.newContext(options)
    const page = await context.newPage()
    await page.goto(`http://localhost:5189${route}`)
    await page.locator("[data-seccion]").first().waitFor()
    await page.screenshot({
      path: path.join(outDir, `${name}.png`),
      fullPage: true,
      animations: "disabled",
    })
    await context.close()
  }
} finally {
  await browser.close()
  await server.close()
}
