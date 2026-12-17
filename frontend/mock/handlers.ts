// MSW handlers of the mock mode. They run in the Vite dev server (see
// plugin.ts), not in a service worker: a phone on the LAN opens the app over
// plain http, where service workers do not exist.
import { HttpResponse, http } from "msw"

import * as f from "./fixtures"

const api = (path: string) => `*/api/v1${path}`

export const handlers = [
  http.get(api("/users/me"), () => HttpResponse.json(f.user)),
  http.get(api("/consent/"), () => HttpResponse.json(f.consent)),
  http.get(api("/profile"), () => HttpResponse.json(f.profile)),
  http.get(api("/profile/family-history"), () =>
    HttpResponse.json(f.familyHistory),
  ),
  http.get(api("/profile/history"), () => HttpResponse.json(f.history)),
  http.get(api("/profile/habits"), () => HttpResponse.json({})),
  http.get(api("/profile/work"), () => HttpResponse.json({})),
  http.get(api("/health-records/"), () => HttpResponse.json(f.healthRecords)),
  http.get(api("/items/"), () => HttpResponse.json({ data: [], count: 0 })),
  // Provisional: this endpoint does not exist in the backend yet.
  http.post(api("/summary/share"), async ({ request }) => {
    const { format } = (await request.json()) as { format: "link" | "pdf" }
    await new Promise((resolve) => setTimeout(resolve, 600))
    return HttpResponse.json({
      url: `https://example.com/r/demo${format === "pdf" ? ".pdf" : ""}`,
    })
  }),
]
