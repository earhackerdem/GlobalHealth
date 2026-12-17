// What the doctor's page gets in mock mode, built from the same fictitious
// patient as /resumen. Kept out of fixtures.ts, which is part of what was
// approved for /resumen.
import { randomBytes } from "node:crypto"

import type { SharedSummaryPublic } from "../src/client"
import * as f from "./fixtures"

const activeMedicines = f.healthRecords.data
  .filter((record) => !record.archived)
  .sort((a, b) => b.occurred_on.localeCompare(a.occurred_on))
  .flatMap((record) =>
    record.medicines.map((medicine) => ({ record, medicine })),
  )

const chronic = f.history.data.filter((entry) => entry.section === "chronic")

// Generated links get a random token, like the real ones (token_urlsafe(32)).
// Kept in memory: restarting the dev server turns them off.
const issued = new Map<string, string[]>()

/** Tokens to open by hand: /compartido#demo, #sin-sertralina, #vencido. */
export const aliases: Record<string, string[]> = {
  demo: [],
  "sin-sertralina": activeMedicines
    .filter(({ medicine }) => medicine.name === "Sertralina")
    .map(({ medicine }) => medicine.id),
}

export function tokenFor(exclude: string[]): string {
  const token = randomBytes(32).toString("base64url")
  issued.set(token, exclude)
  return token
}

export function openToken(
  token: string,
): SharedSummaryPublic | null {
  const exclude = issued.get(token) ?? aliases[token]
  if (!exclude) return null
  return {
    patient_name: f.user.full_name ?? "",
    created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
    not_shared: exclude.length,
    summary: {
      birth_date: f.profile.birth_date,
      sex: f.profile.sex,
      allergies: f.profile.allergies,
      blood_type: f.profile.blood_type,
      weight: f.profile.latest_weight?.value ?? null,
      height: f.profile.latest_height?.value ?? null,
      sections_none: f.profile.sections_none,
      family: f.familyHistory.data.map(
        ({ condition, other_text, relatives, note }) => ({
          condition,
          other_text,
          relatives,
          note,
        }),
      ),
      pathological: f.history.data.flatMap((entry) =>
        entry.section === "chronic" ? [] : [entry],
      ),
      chronic: chronic
        .filter((entry) => !exclude.includes(entry.id))
        .map((entry) => ({
          condition: entry.condition ?? null,
          other_text: entry.other_text ?? null,
          sensitive: !!entry.sensitive,
          status: entry.status ?? null,
          since: entry.since ?? null,
          treatment: entry.treatment ?? null,
        })),
      medicines: activeMedicines
        .filter(({ medicine }) => !exclude.includes(medicine.id))
        .map(({ record, medicine }) => ({
          name: medicine.name,
          dose: medicine.dose,
          frequency: medicine.frequency,
          prescribed_on: record.occurred_on,
          sensitive: !!medicine.sensitive,
        })),
    },
  }
}
