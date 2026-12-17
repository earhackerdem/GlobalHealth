// Fictitious patient for the mock mode (VITE_MOCK=1). Public repo: nothing here
// may come from a real person. Typed against the generated client, so an API
// change breaks the type check instead of leaving the mock lying.
import type {
  ConsentStatusPublic,
  FamilyHistoriesPublic,
  HealthRecordPublic,
  HealthRecordsPublic,
  HistoryEntriesPublic,
  PatientProfilePublic,
  UserPublic,
} from "../src/client"

const at = "2026-11-20T10:00:00Z"
const id = (n: number) =>
  `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`

export const user: UserPublic = {
  id: id(1),
  email: "mariana.ficticia@example.com",
  full_name: "Mariana Ficticia",
  is_active: true,
  is_superuser: false,
  created_at: at,
}

export const consent: ConsentStatusPublic = {
  version: "mock",
  granted_at: at,
}

export const profile: PatientProfilePublic = {
  birth_date: "1990-03-14",
  sex: "female",
  allergies: "Penicilina",
  onboarding: "completed",
  latest_weight: { value: 64, measured_on: "2026-11-20" },
  latest_height: { value: 162, measured_on: "2026-11-20" },
  blood_type: "O+",
  sections_none: ["fractures", "transfusions"],
}

export const familyHistory: FamilyHistoriesPublic = {
  count: 2,
  data: [
    {
      id: id(11),
      condition: "diabetes",
      other_text: null,
      relatives: ["mother", "maternal_grandfather"],
      note: "Tipo 2",
    },
    {
      id: id(12),
      condition: "cancer",
      other_text: null,
      relatives: ["paternal_grandmother"],
      note: "De mama",
    },
  ],
}

export const history: HistoryEntriesPublic = {
  count: 5,
  data: [
    {
      id: id(21),
      created_at: at,
      section: "chronic",
      condition: "hypothyroidism",
      status: "active",
      sensitive: false,
      since: { kind: "year", value: 2019 },
      treatment: "Levotiroxina",
    },
    {
      id: id(22),
      created_at: at,
      section: "chronic",
      condition: "anxiety",
      status: "active",
      sensitive: true,
      since: { kind: "age", value: 31 },
    },
    {
      id: id(23),
      created_at: at,
      section: "past",
      condition: "varicella",
      when: { kind: "stage", value: "primary" },
    },
    {
      id: id(24),
      created_at: at,
      section: "past",
      condition: "dengue",
      when: { kind: "year", value: 2017 },
      hospitalized: "yes",
    },
    {
      id: id(25),
      created_at: at,
      section: "surgeries",
      kind: "surgery",
      name: "Apendicectomía",
      when: { kind: "year", value: 2009 },
    },
  ],
}

function prescription(
  n: number,
  occurred_on: string,
  archived: boolean,
  medicines: [
    name: string,
    dose: string,
    frequency: string,
    // Not in the API yet: the summary's mock shows it ahead of the backend.
    sensitive?: boolean,
  ][],
): HealthRecordPublic {
  return {
    id: id(n),
    owner_id: user.id,
    created_at: at,
    updated_at: at,
    record_type: "prescription",
    occurred_on,
    title: null,
    professional: null,
    diagnosis: null,
    notes: null,
    archived,
    confirmation_status: null,
    medicines: medicines.map(([name, dose, frequency, sensitive], i) => ({
      ...(sensitive && { sensitive }),
      id: id(n * 10 + i),
      name,
      dose,
      frequency,
      route: "Oral",
    })),
  }
}

export const healthRecords: HealthRecordsPublic = {
  count: 4,
  data: [
    prescription(31, "2026-11-18", false, [
      ["Amoxicilina", "500 mg", "cada 8 horas"],
    ]),
    prescription(32, "2026-09-02", false, [
      ["Levotiroxina", "75 mcg", "una vez al día, en ayunas"],
    ]),
    prescription(33, "2026-10-07", false, [
      ["Sertralina", "50 mg", "una vez al día", true],
    ]),
    prescription(34, "2024-02-11", true, [
      ["Naproxeno", "250 mg", "cada 12 horas"],
    ]),
  ],
}
