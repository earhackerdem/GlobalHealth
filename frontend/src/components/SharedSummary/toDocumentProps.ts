import type {
  FamilyHistoryPublic,
  HealthRecordPublic,
  PatientProfilePublic,
  SharedSummaryPublic,
} from "@/client"
import type { HistoryEntry } from "@/components/Profile/history"

/**
 * The shared snapshot in the shape `SummaryDocument` takes, so the doctor sees
 * the same document the patient reviewed before sharing. Ids and dates the
 * snapshot does not carry are filled in: the document only uses them as keys.
 */
export function toDocumentProps({
  summary,
  created_at,
}: Pick<SharedSummaryPublic, "summary" | "created_at">) {
  const measurement = (value: number | null) =>
    value === null ? null : { value, measured_on: created_at.slice(0, 10) }
  const profile: PatientProfilePublic = {
    birth_date: summary.birth_date,
    sex: summary.sex,
    allergies: summary.allergies,
    blood_type: summary.blood_type,
    sections_none: summary.sections_none,
    onboarding: "completed",
    latest_weight: measurement(summary.weight),
    latest_height: measurement(summary.height),
  }
  const familyHistory = summary.family.map(
    (entry, i) => ({ ...entry, id: `family-${i}` }) as FamilyHistoryPublic,
  )
  const history = [
    ...summary.pathological.map((entry, i) => ({
      ...entry,
      id: `pathological-${i}`,
      created_at,
    })),
    ...summary.chronic.map((entry, i) => ({
      ...entry,
      section: "chronic",
      id: `chronic-${i}`,
      created_at,
    })),
  ] as HistoryEntry[]
  const records: HealthRecordPublic[] = summary.medicines.map(
    ({ prescribed_on, ...medicine }, i) => ({
      id: `record-${i}`,
      owner_id: "",
      created_at,
      updated_at: created_at,
      record_type: "prescription",
      occurred_on: prescribed_on,
      title: null,
      professional: null,
      diagnosis: null,
      notes: null,
      archived: false,
      confirmation_status: null,
      medicines: [{ ...medicine, id: `medicine-${i}`, route: null }],
    }),
  )
  return { profile, familyHistory, history, records }
}
