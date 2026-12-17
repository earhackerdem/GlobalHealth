import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"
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
  const closed = await request.post(`${API}/profile/onboarding`, {
    headers,
    data: { outcome: "skipped" },
  })
  expect(closed.ok()).toBe(true)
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
