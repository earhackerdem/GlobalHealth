import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"
import jsQR from "jsqr"
import { createUser } from "./utils/privateApi"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })

const API = `${process.env.VITE_API_URL}/api/v1`

/** New patient with one sensitive chronic entry and one sensitive medicine. */
async function patientWithSummary(page: Page, request: APIRequestContext) {
  const email = randomEmail()
  const password = randomPassword()
  await createUser({ email, password })
  await logInUser(page, email, password)

  const consentButton = page.getByTestId("consent-accept-button")
  await expect(consentButton).toBeVisible()
  await consentButton.click()
  await expect(consentButton).not.toBeVisible()

  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  const headers = { Authorization: `Bearer ${token}` }
  const create = async (path: string, data: object) => {
    const response = await request.post(`${API}${path}`, { headers, data })
    expect(response.status()).toBe(201)
  }
  // Retried: the app's own GET /profile can create the profile row at the same
  // time, and the loser of that race gets a 500.
  await expect(async () => {
    const closed = await request.post(`${API}/profile/onboarding`, {
      headers,
      data: { outcome: "skipped" },
    })
    expect(closed.ok()).toBe(true)
  }).toPass()
  await create("/profile/history", { section: "chronic", condition: "anxiety" })
  await create("/health-records/", {
    record_type: "prescription",
    occurred_on: "2026-03-10",
    medicines: [
      { name: "Sertralina", dose: "50 mg", sensitive: true },
      { name: "Levotiroxina", dose: "75 mcg" },
    ],
  })
  await page.goto("/resumen")
  return { create, headers }
}

/** Taps the share button and returns the URL of the link it creates. */
async function generate(page: Page) {
  const created = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/summary/share"),
  )
  await page
    .getByRole("button", { name: "Compartir con mi médico", exact: true })
    .click()
  const response = await created
  expect(response.status()).toBe(201)
  return ((await response.json()) as { url: string }).url
}

async function leaveOut(page: Page, name: string) {
  const open = page.getByRole("button", { name: "No compartir algún dato" })
  const chip = page.getByRole("button", { name, exact: true })
  await expect(open.or(chip)).toBeVisible()
  if (await open.isVisible()) await open.click()
  await chip.click()
}

async function generateAndOpen(page: Page, request: APIRequestContext) {
  const created = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/summary/share"),
  )
  await page.getByRole("button", { name: "Compartir con mi médico" }).click()
  const response = await created
  expect(response.status()).toBe(201)
  const { url } = (await response.json()) as { url: string }
  await expect(page.getByRole("status")).toContainText(url)
  const opened = await request.post(`${API}/shared/open`, {
    data: { token: new URL(url).hash.slice(1) },
  })
  expect(opened.status()).toBe(200)
  return (await opened.json()) as {
    not_shared: number
    summary: { medicines: { name: string }[]; chronic: { condition: string }[] }
  }
}

test("everything is shared by default, with what is sensitive marked", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  const medication = page.locator('[data-seccion="medicacion"]')
  await expect(
    medication
      .getByRole("listitem")
      .filter({ hasText: "Sertralina" })
      .getByText(/sensible/i),
  ).toBeVisible()
  await expect(
    medication
      .getByRole("listitem")
      .filter({ hasText: "Levotiroxina" })
      .getByText(/sensible/i),
  ).toHaveCount(0)

  const shared = await generateAndOpen(page, request)
  expect(shared.not_shared).toBe(0)
  expect(shared.summary.medicines.map((m) => m.name)).toEqual([
    "Sertralina",
    "Levotiroxina",
  ])
  expect(shared.summary.chronic.map((c) => c.condition)).toEqual(["anxiety"])
})

test("leaving a sensitive item out of one link", async ({ page, request }) => {
  await patientWithSummary(page, request)
  await page.getByRole("button", { name: "No compartir algún dato" }).click()
  await page.getByRole("button", { name: "Sertralina 50 mg" }).click()
  await expect(
    page
      .locator('[data-seccion="medicacion"]')
      .getByRole("listitem")
      .filter({ hasText: "Sertralina" }),
  ).toContainText("no se comparte")

  const shared = await generateAndOpen(page, request)
  expect(shared.not_shared).toBe(1)
  expect(shared.summary.medicines.map((m) => m.name)).toEqual(["Levotiroxina"])
  expect(JSON.stringify(shared)).not.toContain("Sertralina")
  expect(shared.summary.chronic.map((c) => c.condition)).toEqual(["anxiety"])
})

test("the doctor opens the link without an account", async ({
  page,
  request,
  browser,
}) => {
  await patientWithSummary(page, request)
  await page.getByRole("button", { name: "No compartir algún dato" }).click()
  await page.getByRole("button", { name: "Sertralina 50 mg" }).click()
  const created = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/summary/share"),
  )
  await page.getByRole("button", { name: "Compartir con mi médico" }).click()
  const { url } = (await (await created).json()) as { url: string }

  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  })
  const doctor = await context.newPage()
  await doctor.goto(`/compartido${new URL(url).hash}`)
  await expect(doctor.getByText("Levotiroxina")).toBeVisible()
  await expect(doctor.locator('[data-seccion="no-compartido"]')).toBeVisible()
  await expect(doctor.locator("body")).not.toContainText("Sertralina")

  const other = await context.newPage()
  await other.goto("/compartido#no-existe")
  await expect(
    other.getByRole("heading", { name: /no está disponible/i }),
  ).toBeVisible()
  await context.close()
})

test("the link can be copied and scanned", async ({ page, request }) => {
  // Without the Clipboard API, as over plain http: CI serves the app that way,
  // localhost does not. Forced, so both run the same path.
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { value: undefined })
    document.addEventListener(
      "copy",
      () => {
        const field = document.activeElement as HTMLTextAreaElement
        document.body.dataset.copied = field.value
      },
      true,
    )
  })
  await patientWithSummary(page, request)
  const created = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/summary/share"),
  )
  await page.getByRole("button", { name: "Compartir con mi médico" }).click()
  const { url } = (await (await created).json()) as { url: string }

  await expect(
    page.getByRole("img", { name: "Código QR del enlace" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Copiar enlace" }).click()
  await expect(
    page.getByRole("button", { name: "Enlace copiado" }),
  ).toBeVisible()
  await expect(page.locator("body")).toHaveAttribute("data-copied", url)
})

test("the doctor sees the allergies", async ({ page, request }) => {
  const { headers } = await patientWithSummary(page, request)
  const saved = await request.put(`${API}/profile`, {
    headers,
    data: { allergies: "Penicilina" },
  })
  expect(saved.ok()).toBe(true)
  const url = await generate(page)

  await page.goto(`/compartido${new URL(url).hash}`)
  const basics = page.locator('[data-seccion="datos-basicos"]')
  await expect(basics).toContainText("Penicilina")
  await expect(page.locator("body")).not.toContainText("Sin alergias")
})

test("reasons, reactions, implants and sequelae are on both documents", async ({
  page,
  request,
}) => {
  const { create } = await patientWithSummary(page, request)
  await create("/profile/history", {
    section: "surgeries",
    kind: "surgery",
    name: "Colecistectomía",
    reason: "Cálculos en la vesícula",
    complications: "Sangrado leve",
    anesthesia_reaction: "yes",
    anesthesia_reaction_detail: "Broncoespasmo",
    implant: "Clips de titanio",
  })
  await create("/profile/history", {
    section: "fractures",
    what: "Fémur",
    implant: "Clavo intramedular",
    sequelae: "Cojera leve",
  })
  await create("/profile/history", {
    section: "transfusions",
    reaction: "yes",
    reaction_detail: "Urticaria",
  })

  const expectAll = async () => {
    const section = page.locator('[data-seccion="patologicos"]')
    for (const text of [
      "Motivo: Cálculos en la vesícula",
      "Complicaciones: Sangrado leve",
      "Material implantado: Clips de titanio",
      "Material implantado: Clavo intramedular",
      "Secuelas: Cojera leve",
    ])
      await expect(section.getByText(text)).toBeVisible()
    await expect(section.locator('[data-reaccion="yes"]')).toHaveText([
      "Reacción a la anestesia: Broncoespasmo",
      "Reacción a la transfusión: Urticaria",
    ])
  }
  await page.reload()
  await expectAll()
  const url = await generate(page)
  await page.goto(`/compartido${new URL(url).hash}`)
  await expectAll()
})

test("the preview marks every medicine that will be dropped", async ({
  page,
  request,
}) => {
  const { create } = await patientWithSummary(page, request)
  await create("/health-records/", {
    record_type: "prescription",
    occurred_on: "2026-04-02",
    medicines: [{ name: "Sertralina (Altruline)" }, { name: "Paracetamol" }],
  })
  await page.reload()
  await leaveOut(page, "Sertralina 50 mg")
  const rows = page.locator('[data-seccion="medicacion"]').getByRole("listitem")
  await expect(rows.filter({ hasText: "Altruline" })).toContainText(
    "no se comparte",
  )
  await expect(rows.filter({ hasText: "no se comparte" })).toHaveCount(2)

  const shared = await generateAndOpen(page, request)
  expect(shared.summary.medicines.map((m) => m.name)).toEqual([
    "Paracetamol",
    "Levotiroxina",
  ])
})

test("preview and exclusions reach beyond the newest 100 records", async ({
  page,
  request,
}) => {
  const { create } = await patientWithSummary(page, request)
  for (let batch = 0; batch < 10; batch++)
    await Promise.all(
      Array.from({ length: 10 }, (_, i) =>
        create("/health-records/", {
          record_type: "diagnosis",
          title: `Control ficticio ${batch}-${i}`,
          occurred_on: "2026-06-01",
        }),
      ),
    )
  await page.reload()
  await expect(
    page
      .locator('[data-seccion="medicacion"]')
      .getByRole("listitem")
      .filter({ hasText: "Sertralina" }),
  ).toBeVisible()
  await leaveOut(page, "Sertralina 50 mg")
  const shared = await generateAndOpen(page, request)
  expect(shared.not_shared).toBe(1)
  expect(JSON.stringify(shared)).not.toContain("Sertralina")
})

test("a left-out name in a shown field asks before creating the link", async ({
  page,
  request,
}) => {
  const { create, headers } = await patientWithSummary(page, request)
  await create("/profile/history", {
    section: "surgeries",
    kind: "hospitalization",
    name: "Internamiento por ajuste de Sertralina",
  })
  await page.reload()
  await leaveOut(page, "Sertralina 50 mg")
  const links = async () => {
    const response = await request.get(`${API}/summary/shares`, { headers })
    return ((await response.json()) as { count: number }).count
  }
  const submit = page.getByRole("button", {
    name: "Compartir con mi médico",
    exact: true,
  })

  await submit.click()
  const warning = page.getByRole("alert").filter({
    hasText: "Algo que dejaste fuera aparece en otro dato",
  })
  await expect(warning).toContainText("Internamiento por ajuste de Sertralina")
  expect(await links()).toBe(0)

  await warning.getByRole("button", { name: "Volver sin compartir" }).click()
  await expect(warning).not.toBeVisible()
  expect(await links()).toBe(0)

  await submit.click()
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/summary/share") &&
      response.status() === 201,
  )
  await warning.getByRole("button", { name: "Compartir así" }).click()
  const { url } = (await (await created).json()) as { url: string }
  await expect(page.getByRole("status")).toContainText(url)
  await expect(warning).not.toBeVisible()
  expect(await links()).toBe(1)
})

test("changing the exclusions hides the link but keeps it listed until turned off", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  const url = await generate(page)
  const token = new URL(url).hash.slice(1)
  const open = () => request.post(`${API}/shared/open`, { data: { token } })
  const copyButton = page.getByRole("button", { name: "Copiar enlace" })
  const qr = page.getByRole("img", { name: "Código QR del enlace" })
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await expect(copyButton).toBeVisible()
  await expect(qr).toBeVisible()
  await expect(turnOff).toHaveCount(1)

  await leaveOut(page, "Sertralina 50 mg")
  await expect(page.locator("body")).not.toContainText(url)
  await expect(copyButton).toHaveCount(0)
  await expect(qr).toHaveCount(0)
  await expect(turnOff).toHaveCount(1)
  expect((await open()).status()).toBe(200)

  await turnOff.click()
  await expect(page.getByText("No tienes enlaces activos.")).toBeVisible()
  expect((await open()).status()).toBe(404)
})

test("the active links are listed after a reload and each can be turned off", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  const first = await generate(page)
  await expect(
    page.getByRole("heading", { name: "Enlaces activos" }),
  ).toBeVisible()
  await page.reload()
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await expect(turnOff).toHaveCount(1)

  const second = await generate(page)
  await expect(turnOff).toHaveCount(2)
  const opens = (url: string) =>
    request.post(`${API}/shared/open`, {
      data: { token: new URL(url).hash.slice(1) },
    })

  // Turning off the one just made also hides its URL and QR.
  await turnOff.first().click()
  await expect(turnOff).toHaveCount(1)
  await expect(
    page.getByRole("img", { name: "Código QR del enlace" }),
  ).toHaveCount(0)
  const statuses = [
    (await opens(first)).status(),
    (await opens(second)).status(),
  ]
  expect(statuses.sort()).toEqual([200, 404])
})

test("the only way to share is a link: no PDF option", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await expect(
    page.getByRole("button", { name: "Compartir con mi médico" }),
  ).toBeVisible()
  await expect(page.getByText("PDF")).toHaveCount(0)
})

test("a medicine marked sensitive in the prescription form can be left out", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await page.goto("/expediente")
  await page.getByRole("button", { name: "Registrar receta" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Fecha de la receta").fill("2026-11-02")
  await dialog.getByLabel("Medicina", { exact: true }).fill("Clonazepam")
  await dialog.getByLabel("Dosis e indicación").fill("0.5 mg en la noche")
  await dialog.getByLabel("Sensible").check()
  await dialog.getByRole("button", { name: "Guardar receta" }).click()
  await expect(dialog).not.toBeVisible()

  // Saving an edit keeps the mark: the link below still offers to leave it out.
  const row = page.getByRole("row").filter({ hasText: "Clonazepam" })
  await row.getByRole("button", { name: "Abrir menú de acciones" }).click()
  await page.getByRole("menuitem", { name: "Editar registro" }).click()
  await page.getByRole("button", { name: "Sí, editar" }).click()
  await expect(page.getByRole("dialog").getByLabel("Sensible")).toBeChecked()
  await dialog.getByLabel("Dosis e indicación").fill("1 mg en la noche")
  await dialog.getByRole("button", { name: "Guardar receta" }).click()
  await expect(dialog).not.toBeVisible()

  await page.goto("/resumen")
  await leaveOut(page, "Clonazepam 1 mg en la noche")
  const url = await generate(page)
  const opened = await request.post(`${API}/shared/open`, {
    data: { token: new URL(url).hash.slice(1) },
  })
  expect(JSON.stringify(await opened.json())).not.toContain("Clonazepam")
})

const SHARES = "**/api/v1/summary/shares"

test("a list of links that cannot be read is not shown as empty", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  let fail = true
  await page.route(SHARES, (route) =>
    fail ? route.fulfill({ status: 500, json: {} }) : route.continue(),
  )
  await page.reload()
  const none = page.getByText("No tienes enlaces activos.")
  await expect(page.getByText("Cargando tus enlaces…")).toBeVisible()
  await expect(none).toHaveCount(0)
  await expect(
    page.getByText("No pudimos revisar tus enlaces activos."),
  ).toBeVisible({ timeout: 15_000 })
  await expect(none).toHaveCount(0)
  fail = false
  await page.getByRole("button", { name: "Reintentar" }).click()
  await expect(none).toBeVisible()
})

test("links made in the same minute can be told apart", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  const now = new Date()
  now.setUTCSeconds(0, 0)
  const link = (id: string, seconds: number) => ({
    id,
    created_at: new Date(now.getTime() + seconds * 1000).toISOString(),
    revoked_at: null,
  })
  await page.route(SHARES, (route) =>
    route.fulfill({
      json: { data: [link("b", 40), link("a", 10)], count: 2 },
    }),
  )
  await page.reload()
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await expect(turnOff).toHaveCount(2)
  const names = await turnOff.evaluateAll((buttons) =>
    buttons.map((button) => button.getAttribute("aria-label")),
  )
  expect(new Set(names).size).toBe(2)
  const rows = page.getByRole("listitem").filter({ has: turnOff })
  expect(new Set(await rows.allInnerTexts()).size).toBe(2)
})

test("turning a link off with the keyboard keeps the focus in the list", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await generate(page)
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await turnOff.focus()
  await page.keyboard.press("Enter")
  await expect(turnOff).toHaveCount(0)
  await expect(
    page.getByRole("heading", { name: "Enlaces activos" }),
  ).toBeFocused()
})

test("pressing twice turns a link off once", async ({ page, request }) => {
  await patientWithSummary(page, request)
  await generate(page)
  let deletes = 0
  await page.route("**/api/v1/summary/shares/*", async (route) => {
    deletes += 1
    await new Promise((resolve) => setTimeout(resolve, 500))
    await route.continue()
  })
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await turnOff.focus()
  await page.keyboard.press("Enter")
  await expect(turnOff).toHaveAttribute("aria-disabled", "true")
  await page.keyboard.press("Enter")
  await expect(turnOff).toHaveCount(0)
  expect(deletes).toBe(1)
})

test("retrying the list with the keyboard keeps the focus", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await page.route(SHARES, (route) => route.fulfill({ status: 500, json: {} }))
  await page.reload()
  const retry = page.getByRole("button", { name: "Reintentar" })
  await expect(retry).toBeVisible({ timeout: 15_000 })
  await retry.focus()
  await page.keyboard.press("Enter")
  await expect(
    page.getByRole("heading", { name: "Enlaces activos" }),
  ).toBeFocused()
})

test("a link turned off leaves the list even if it cannot be read again", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await generate(page)
  const turnOff = page.getByRole("button", {
    name: /Desactivar el enlace creado/,
  })
  await expect(turnOff).toHaveCount(1)
  await page.route(SHARES, (route) => route.fulfill({ status: 500, json: {} }))
  await turnOff.click()
  await expect(turnOff).toHaveCount(0)
})

test("the new link is shown without waiting for the list", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await expect(page.getByText("No tienes enlaces activos.")).toBeVisible()
  // The list never answers from here on.
  await page.route(SHARES, () => {})
  await generate(page)
  await expect(page.getByText("Tu enlace está listo")).toBeVisible()
  await expect(page.getByText("No tienes enlaces activos.")).toHaveCount(0)
})

test("a first read still in flight does not hide the link just made", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  let release = () => {}
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  let reads = 0
  // The first read answers late, with what was true before the link existed.
  await page.route(SHARES, async (route) => {
    reads += 1
    if (reads > 1) return route.continue()
    await held
    await route.fulfill({ json: { data: [], count: 0 } }).catch(() => {})
  })
  await page.reload()
  await generate(page)
  release()
  await expect(
    page.getByRole("button", { name: /Desactivar el enlace creado/ }),
  ).toHaveCount(1)
})

test("retyping a sensitive medicine keeps it marked, and a marked row needs a name", async ({
  page,
  request,
}) => {
  await patientWithSummary(page, request)
  await page.goto("/expediente")
  const row = page.getByRole("row").filter({ hasText: "Sertralina" })
  await row.getByRole("button", { name: "Abrir menú de acciones" }).click()
  await page.getByRole("menuitem", { name: "Editar registro" }).click()
  await page.getByRole("button", { name: "Sí, editar" }).click()
  const dialog = page.getByRole("dialog")
  const first = dialog.getByRole("group", { name: "Medicina 1" })
  await first.getByRole("button", { name: "Quitar medicina" }).click()
  await dialog.getByRole("button", { name: "+ Agregar otra medicina" }).click()
  const added = dialog.getByRole("group", { name: "Medicina 2" })
  const name = added.getByLabel("Medicina", { exact: true })
  await name.fill("Ibuprofeno")
  await expect(added.getByLabel("Sensible")).not.toBeChecked()
  await name.fill("sertralina")
  await expect(added.getByLabel("Sensible")).toBeChecked()
  // The same names the server would take as the same medicine.
  await name.fill("Sertralina 50 mg")
  await expect(added.getByLabel("Sensible")).toBeChecked()

  await name.fill("")
  await expect(added.getByLabel("Sensible")).not.toBeChecked()
  await added.getByLabel("Sensible").check()
  await dialog.getByRole("button", { name: "Guardar receta" }).click()
  await expect(
    dialog.getByText("Agrega el nombre de la medicina."),
  ).toBeVisible()
})

test("editing an unmarked namesake does not mark it", async ({
  page,
  request,
}) => {
  const { create } = await patientWithSummary(page, request)
  await create("/health-records/", {
    record_type: "prescription",
    occurred_on: "2026-04-01",
    medicines: [
      { name: "Clonazepam", dose: "2 mg", sensitive: true },
      { name: "Clonazepam", dose: "0.5 mg" },
    ],
  })
  await page.goto("/expediente")
  const row = page.getByRole("row").filter({ hasText: "Clonazepam" })
  await row.getByRole("button", { name: "Abrir menú de acciones" }).click()
  await page.getByRole("menuitem", { name: "Editar registro" }).click()
  await page.getByRole("button", { name: "Sí, editar" }).click()
  const second = page.getByRole("dialog").getByRole("group", {
    name: "Medicina 2",
  })
  await second.getByLabel("Medicina", { exact: true }).fill("Clonazepam ")
  await expect(second.getByLabel("Sensible")).not.toBeChecked()
})

test("the QR code is the generated link", async ({ page, request }) => {
  await patientWithSummary(page, request)
  const url = await generate(page)
  const size = 528
  const pixels = await page
    .getByRole("img", { name: "Código QR del enlace" })
    .evaluate(async (svg, side) => {
      const image = new Image()
      image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(
        new XMLSerializer().serializeToString(svg),
      )}`
      await image.decode()
      const canvas = document.createElement("canvas")
      canvas.width = canvas.height = side
      const context = canvas.getContext("2d") as CanvasRenderingContext2D
      context.drawImage(image, 0, 0, side, side)
      return Array.from(context.getImageData(0, 0, side, side).data)
    }, size)
  expect(jsQR(new Uint8ClampedArray(pixels), size, size)?.data).toBe(url)
})

test("the link is copied with the Clipboard API", async ({ page, request }) => {
  // localhost has the real API; CI serves plain http on another host, where
  // navigator.clipboard is undefined and a stand-in takes its place.
  await page.addInitScript(() => {
    if (navigator.clipboard) return
    let text = ""
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (value: string) => {
          text = value
        },
        readText: async () => text,
      },
    })
  })
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"])
  await patientWithSummary(page, request)
  const url = await generate(page)

  await page.getByRole("button", { name: "Copiar enlace" }).click()
  await expect(
    page.getByRole("button", { name: "Enlace copiado" }),
  ).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(url)
})
