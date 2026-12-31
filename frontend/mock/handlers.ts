// MSW handlers of the mock mode. They run in the Vite dev server (see
// plugin.ts), not in a service worker: a phone on the LAN opens the app over
// plain http, where service workers do not exist.
import { HttpResponse, http } from "msw"

import * as f from "./fixtures"
import { issue, mentionedTexts, openToken, revoke } from "./shared"

const api = (path: string) => `*/api/v1${path}`

// The mock starts as an account that never said its sex, so the question can be
// reviewed; the answer stays until the dev server restarts.
const profile: typeof f.profile = { ...f.profile, sex: null }

export const handlers = [
  http.get(api("/users/me"), () => HttpResponse.json(f.user)),
  http.get(api("/consent/"), () => HttpResponse.json(f.consent)),
  http.get(api("/profile"), () => HttpResponse.json(profile)),
  http.put(api("/profile"), async ({ request }) => {
    Object.assign(profile, await request.json())
    return HttpResponse.json(profile)
  }),
  http.post(api("/profile/history"), async ({ request }) => {
    const entry = {
      ...((await request.json()) as object),
      id: crypto.randomUUID(),
      created_at: new Date().toISOString(),
    } as (typeof f.history.data)[number]
    f.history.data.push(entry)
    f.history.count = f.history.data.length
    return HttpResponse.json(entry, { status: 201 })
  }),
  http.get(api("/profile/family-history"), () =>
    HttpResponse.json(f.familyHistory),
  ),
  http.get(api("/profile/history"), () => HttpResponse.json(f.history)),
  http.get(api("/profile/habits"), () => HttpResponse.json({})),
  http.get(api("/profile/work"), () => HttpResponse.json({})),
  http.get(api("/health-records/"), () => HttpResponse.json(f.healthRecords)),
  http.get(api("/items/"), () => HttpResponse.json({ data: [], count: 0 })),
  http.post(api("/summary/share"), async ({ request }) => {
    const { format, exclude, acknowledged_texts } = (await request.json()) as {
      format: "link" | "pdf"
      exclude: string[]
      acknowledged_texts?: string[]
    }
    await new Promise((resolve) => setTimeout(resolve, 600))
    const texts = mentionedTexts(exclude).filter(
      (text) => !acknowledged_texts?.includes(text),
    )
    if (format === "link" && texts.length > 0)
      return HttpResponse.json(
        { detail: { code: "excluded_name_in_shared_text", texts } },
        { status: 409 },
      )
    const link = issue(exclude)
    // PDF does not exist yet; the link opens the doctor's page of this mock.
    const origin = request.headers.get("x-mock-origin") ?? ""
    return HttpResponse.json(
      {
        id: link.id,
        url:
          format === "pdf"
            ? "https://example.com/r/demo.pdf"
            : `${origin}/compartido#${link.token}`,
      },
      { status: 201 },
    )
  }),
  http.delete(api("/summary/shares/:id"), ({ params }) => {
    revoke(String(params.id))
    return HttpResponse.json({ message: "Enlace desactivado" })
  }),
  http.post(api("/shared/open"), async ({ request }) => {
    const { token } = (await request.json()) as { token: string }
    const shared = openToken(token)
    return shared
      ? HttpResponse.json(shared)
      : HttpResponse.json(
          { detail: "Este enlace no está disponible" },
          { status: 404 },
        )
  }),
]
