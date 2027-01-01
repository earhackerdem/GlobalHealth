// What the doctor's page gets in mock mode, built from the same fictitious
// patient as /resumen. Kept out of fixtures.ts, which is part of what was
// approved for /resumen.
import { randomBytes } from "node:crypto"

import type { SharedSummaryPublic } from "../src/client"
import { mentions } from "../src/components/Summary/mentions"
import * as f from "./fixtures"

// Read on every use: prescriptions are added and edited while the mock runs.
const activeMedicines = () =>
  f.healthRecords.data
    .filter((record) => !record.archived)
    .sort((a, b) => b.occurred_on.localeCompare(a.occurred_on))
    .flatMap((record) =>
      record.medicines.map((medicine) => ({ record, medicine })),
    )

const chronic = f.history.data.filter((entry) => entry.section === "chronic")

// Generated links get a random token, like the real ones (token_urlsafe(32)).
// Kept in memory: restarting the dev server turns them off.
const issued = new Map<string, { id: string; exclude: string[] }>()

/** What names the excluded items, as the server computes it (catalog names
 * only for the sensitive condition of this patient). */
function hiddenTerms(exclude: string[]): string[] {
  return [
    ...activeMedicines()
      .filter(({ medicine }) => exclude.includes(medicine.id))
      .map(({ medicine }) => medicine.name),
    ...chronic
      .filter((entry) => exclude.includes(entry.id))
      .flatMap((entry) =>
        entry.condition === "anxiety" ? ["Ansiedad"] : [entry.other_text ?? ""],
      )
      .filter(Boolean),
  ]
}

const unlessMentions = (value: string | null | undefined, hidden: string[]) =>
  mentions(value, hidden) ? null : (value ?? null)

/** Texts shared as they are that name something left out: the API's 409. */
export function mentionedTexts(exclude: string[]): string[] {
  const hidden = hiddenTerms(exclude)
  const summary = build(exclude)
  const texts = [
    ...summary.family.map((entry) => entry.other_text),
    ...summary.pathological.flatMap((entry) => [
      entry.other_text,
      entry.name,
      entry.what,
      entry.complications,
      entry.anesthesia_reaction_detail,
      entry.reaction_detail,
      entry.implant,
      entry.sequelae,
    ]),
    ...summary.chronic.map((entry) => entry.other_text),
    ...summary.medicines.flatMap((entry) => [entry.dose, entry.frequency]),
  ]
  return [
    ...new Set(
      texts.filter((text): text is string => !!text && mentions(text, hidden)),
    ),
  ]
}

/** Tokens to open by hand: /compartido#demo, #sin-sertralina, #vencido. */
export const aliases: Record<string, string[]> = {
  demo: [],
  "sin-sertralina": activeMedicines()
    .filter(({ medicine }) => medicine.name === "Sertralina")
    .map(({ medicine }) => medicine.id),
}

export function issue(exclude: string[]): { id: string; token: string } {
  const token = randomBytes(32).toString("base64url")
  const id = crypto.randomUUID()
  issued.set(token, { id, exclude })
  return { id, token }
}

export function revoke(id: string) {
  for (const [token, link] of issued) if (link.id === id) issued.delete(token)
}

export function openToken(token: string): SharedSummaryPublic | null {
  const exclude = issued.get(token)?.exclude ?? aliases[token]
  if (!exclude) return null
  return {
    patient_name: f.user.full_name ?? "",
    created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
    not_shared: exclude.length,
    summary: build(exclude),
  }
}

function build(exclude: string[]): SharedSummaryPublic["summary"] {
  const hidden = hiddenTerms(exclude)
  const medicineNames = activeMedicines()
    .filter(({ medicine }) => exclude.includes(medicine.id))
    .map(({ medicine }) => medicine.name)
  return {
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
        note: unlessMentions(note, hidden),
      }),
    ),
    pathological: f.history.data.flatMap((entry) =>
      entry.section === "chronic"
        ? []
        : [
            "reason" in entry
              ? { ...entry, reason: unlessMentions(entry.reason, hidden) }
              : entry,
          ],
    ),
    chronic: chronic
      .filter((entry) => !exclude.includes(entry.id))
      .map((entry) => ({
        condition: entry.condition ?? null,
        other_text: entry.other_text ?? null,
        sensitive: !!entry.sensitive,
        status: entry.status ?? null,
        since: entry.since ?? null,
        treatment: unlessMentions(entry.treatment, hidden),
      })),
    medicines: activeMedicines()
      .filter(({ medicine }) => !mentions(medicine.name, medicineNames))
      .map(({ record, medicine }) => ({
        name: medicine.name,
        dose: medicine.dose,
        frequency: medicine.frequency,
        prescribed_on: record.occurred_on,
        sensitive: !!medicine.sensitive,
      })),
  }
}
