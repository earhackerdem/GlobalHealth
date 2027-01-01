// Vite plugin of the mock mode. Only loaded by `vite serve` with VITE_MOCK=1
// (vite.config.ts): a production build never imports this file.
import { execFileSync } from "node:child_process"
import type { IncomingMessage } from "node:http"
import path from "node:path"
import { getResponse } from "msw"
import type { Plugin } from "vite"

import { handlers } from "./handlers"

const root = path.resolve(import.meta.dirname, "../..")

async function readBody(req: IncomingMessage): Promise<Buffer> {
  const chunks: Buffer[] = []
  for await (const chunk of req) chunks.push(chunk as Buffer)
  return Buffer.concat(chunks)
}

/** The review layer of scripts/mock-feedback.py for this app, as HTML. */
function reviewLayer(url: string): string {
  const file = url.startsWith("/compartido")
    ? "revision-resumen-compartido.json"
    : url.startsWith("/expediente")
      ? "revision-expediente.json"
      : url.startsWith("/resumen")
        ? "revision.json"
        : "revision-perfil-sexo-obligatorio-cancer.json"
  return execFileSync(
    "python3",
    [
      path.join(root, "scripts/mock-feedback.py"),
      "--capa-app",
      path.join(root, "frontend/mock", file),
    ],
    { encoding: "utf-8" },
  )
}

// A session for the mock origin, so the app opens already logged in.
const SESSION = `<script>localStorage.setItem("access_token", "mock-session")</script>`

export function mockMode(): Plugin {
  return {
    name: "globalhealth-mock",
    apply: "serve",
    config: () => ({
      define: { "import.meta.env.VITE_API_URL": JSON.stringify("") },
      server: {
        host: true,
        port: Number(process.env.MOCK_PORT ?? 5174),
        strictPort: true,
        // Open to the LAN, so only what the app loads: without this Vite also
        // serves the rest of the repo, playwright/.auth included.
        fs: {
          allow: [
            "frontend/src",
            "frontend/public",
            "frontend/index.html",
            "frontend/node_modules",
            "node_modules",
          ].map((entry) => path.join(root, entry)),
        },
      },
    }),
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        if (!req.url?.startsWith("/api/")) return next()
        const method = req.method ?? "GET"
        const body = ["GET", "HEAD"].includes(method)
          ? undefined
          : new Uint8Array(await readBody(req))
        const request = new Request(`http://mock.test${req.url}`, {
          method,
          headers: {
            "content-type": req.headers["content-type"] ?? "",
            "x-mock-origin": `http://${req.headers.host}`,
          },
          body,
        })
        const response = await getResponse(handlers, request)
        if (!response) {
          // Never fall through: a silent HTML answer would look like data.
          const detail = `mock: sin handler para ${method} ${req.url}`
          server.config.logger.warn(detail)
          res.writeHead(501, { "content-type": "application/json" })
          return res.end(JSON.stringify({ detail }))
        }
        res.writeHead(response.status, Object.fromEntries(response.headers))
        res.end(Buffer.from(await response.arrayBuffer()))
      })
    },
    transformIndexHtml(html, ctx) {
      const layer =
        process.env.MOCK_OVERLAY === "0"
          ? ""
          : reviewLayer(ctx.originalUrl ?? "/")
      return html
        .replace("<head>", () => `<head>${SESSION}`)
        .replace("</body>", () => `${layer}</body>`)
    },
  }
}
