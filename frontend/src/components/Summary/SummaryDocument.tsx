import type { TFunction } from "i18next"
import { TriangleAlert } from "lucide-react"
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import type {
  FamilyHistoryPublic,
  HealthRecordPublic,
  PatientProfilePublic,
} from "@/client"
import { ageFrom, formatDateMx } from "@/components/Profile/format"
import {
  type ChronicEntry,
  chronicTitle,
  type HistoryEntry,
  whenSummary,
} from "@/components/Profile/history"
import { Badge } from "@/components/ui/badge"
import { Card } from "@/components/ui/card"
import { cn } from "@/lib/utils"

// TODO(mock-en-la-app): medicines get `sensitive` with the backend; until then
// only the mock sends it. Drop this type when the generated client has it.
export type SummaryMedicine = HealthRecordPublic["medicines"][number] & {
  sensitive?: boolean
}

function Section({
  id,
  title,
  children,
}: {
  id: string
  title: string
  children: ReactNode
}) {
  return (
    <section
      data-seccion={id}
      className="flex flex-col gap-3 px-5 py-5 sm:px-6"
    >
      <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title}
      </h2>
      <div className="flex flex-col gap-3">{children}</div>
    </section>
  )
}

function Entry({
  title,
  detail,
  sensitive,
  excluded = false,
  children,
}: {
  title: string
  detail?: string
  children?: ReactNode
  sensitive?: boolean | null
  excluded?: boolean
}) {
  const { t } = useTranslation(["profile", "summary"])
  return (
    <li
      className={cn(
        "flex flex-col gap-0.5 [overflow-wrap:anywhere]",
        excluded && "rounded-md border border-dashed px-3 py-2",
      )}
    >
      <span className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">{title}</span>
        {sensitive && (
          <Badge variant="outline">{t("history.summary.sensitive")}</Badge>
        )}
        {excluded && <Badge variant="secondary">{t("summary:excluded")}</Badge>}
      </span>
      {detail && (
        <span className="text-sm text-muted-foreground">{detail}</span>
      )}
      {children}
    </li>
  )
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>
}

function join(parts: (string | null | undefined | false)[]) {
  return parts.filter(Boolean).join(" · ")
}

function BasicData({ profile }: { profile: PatientProfilePublic }) {
  const { t } = useTranslation(["summary", "profile"])
  const headline = join([
    profile.sex &&
      profile.sex !== "unspecified" &&
      t(`profile:sexOptions.${profile.sex as "female" | "male"}`),
    profile.birth_date &&
      t("profile:age", { age: ageFrom(profile.birth_date) }),
  ])
  const facts = [
    {
      label: t("basic.weight"),
      value: profile.latest_weight && `${profile.latest_weight.value} kg`,
    },
    {
      label: t("basic.height"),
      value: profile.latest_height && `${profile.latest_height.value} cm`,
    },
    {
      label: t("basic.bloodType"),
      value: profile.blood_type !== "unknown" && profile.blood_type,
    },
  ]
  return (
    <Section id="datos-basicos" title={t("basic.title")}>
      <p className="text-lg font-semibold">
        {headline || t("profile:notRecorded")}
      </p>
      <dl className="grid grid-cols-3 gap-3">
        {facts.map((fact) => (
          <div key={fact.label} className="rounded-md bg-muted px-3 py-2">
            <dt className="text-xs text-muted-foreground">{fact.label}</dt>
            <dd className="text-sm font-medium">{fact.value || "—"}</dd>
          </div>
        ))}
      </dl>
      {profile.allergies ? (
        <p className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm">
          <TriangleAlert
            aria-hidden="true"
            className="mt-0.5 size-4 shrink-0 text-destructive"
          />
          <span>
            <span className="font-semibold">{t("basic.allergies")}: </span>
            {profile.allergies}
          </span>
        </p>
      ) : (
        <Empty>{t("basic.noAllergies")}</Empty>
      )}
    </Section>
  )
}

function FamilyHistory({ entries }: { entries: FamilyHistoryPublic[] }) {
  const { t } = useTranslation(["summary", "profile"])
  const tAny = t as unknown as TFunction
  return (
    <Section id="heredofamiliares" title={t("family.title")}>
      {entries.length === 0 ? (
        <Empty>{t("notRecorded")}</Empty>
      ) : (
        <ul className="flex flex-col gap-3">
          {entries.map((entry) => (
            <Entry
              key={entry.id}
              title={
                entry.condition === "other" && entry.other_text
                  ? entry.other_text
                  : tAny(`profile:conditions.${entry.condition}`)
              }
              detail={join([
                entry.relatives
                  .map((relative) => tAny(`profile:relatives.${relative}`))
                  .join(", "),
                entry.note,
              ])}
            />
          ))}
        </ul>
      )}
    </Section>
  )
}

const PATHOLOGICAL = ["past", "surgeries", "fractures", "transfusions"] as const

function Reaction({
  to,
  answer,
  detail,
}: {
  to: "anesthesia" | "transfusion"
  answer: "yes" | "no" | "unknown" | null | undefined
  detail: string | null | undefined
}) {
  const { t } = useTranslation("summary")
  if (answer === "yes")
    return (
      <span
        data-reaccion="yes"
        className="mt-1 flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm"
      >
        <TriangleAlert
          aria-hidden="true"
          className="mt-0.5 size-4 shrink-0 text-destructive"
        />
        <span>
          <span className="font-semibold">
            {t(`pathological.reaction.${to}.yes`)}
            {detail && ": "}
          </span>
          {detail}
        </span>
      </span>
    )
  if (!answer && !detail) return null
  return (
    <span className="text-sm text-muted-foreground">
      {join([answer && t(`pathological.reaction.${to}.${answer}`), detail])}
    </span>
  )
}

/** What a doctor needs besides the title of an event. */
function PathologicalFacts({ entry }: { entry: HistoryEntry }) {
  const { t } = useTranslation("summary")
  const fact = (
    key: "reason" | "complications" | "implant" | "sequelae",
    value: string | null | undefined,
  ) =>
    value && (
      <span className="text-sm text-muted-foreground">
        {t(`pathological.facts.${key}`, { value })}
      </span>
    )
  switch (entry.section) {
    case "surgeries":
      return (
        <>
          <Reaction
            to="anesthesia"
            answer={entry.anesthesia_reaction}
            detail={entry.anesthesia_reaction_detail}
          />
          {fact("reason", entry.reason)}
          {fact("complications", entry.complications)}
          {fact("implant", entry.implant)}
        </>
      )
    case "fractures":
      return (
        <>
          {fact("implant", entry.implant)}
          {fact("sequelae", entry.sequelae)}
        </>
      )
    case "transfusions":
      return (
        <Reaction
          to="transfusion"
          answer={entry.reaction}
          detail={entry.reaction_detail}
        />
      )
    default:
      return null
  }
}

function pathologicalTitle(entry: HistoryEntry, t: TFunction): string {
  switch (entry.section) {
    case "past":
      if (entry.condition === "other" && entry.other_text)
        return entry.other_text
      return entry.condition
        ? t(`profile:history.options.condition.${entry.condition}`)
        : ""
    case "surgeries":
      return (
        entry.name ||
        (entry.kind ? t(`profile:history.options.kind.${entry.kind}`) : "")
      )
    case "fractures":
      return entry.what || ""
    case "transfusions":
      return entry.reason
        ? t("profile:history.transfusionTitleWithReason", {
            reason: entry.reason,
          })
        : t("profile:history.transfusionTitle")
    default:
      return ""
  }
}

function Pathological({
  entries,
  profile,
}: {
  entries: HistoryEntry[]
  profile: PatientProfilePublic
}) {
  const { t } = useTranslation(["summary", "profile"])
  const tAny = t as unknown as TFunction
  return (
    <Section id="patologicos" title={t("pathological.title")}>
      <div className="flex flex-col gap-4">
        {PATHOLOGICAL.map((key) => {
          const own = entries.filter((entry) => entry.section === key)
          return (
            <div key={key} className="flex flex-col gap-2">
              <h3 className="text-sm text-muted-foreground">
                {t(`pathological.groups.${key}`)}
              </h3>
              {own.length === 0 ? (
                <p className="text-sm">
                  {profile.sections_none.includes(key)
                    ? t("pathological.denied")
                    : t("notRecorded")}
                </p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {own.map((entry) => (
                    <Entry
                      key={entry.id}
                      title={pathologicalTitle(entry, tAny)}
                      detail={join([
                        "when" in entry &&
                          entry.when &&
                          whenSummary(entry.when, profile.birth_date, tAny),
                        entry.section === "past" &&
                          entry.hospitalized === "yes" &&
                          t("pathological.hospitalized"),
                      ])}
                    >
                      <PathologicalFacts entry={entry} />
                    </Entry>
                  ))}
                </ul>
              )}
            </div>
          )
        })}
      </div>
    </Section>
  )
}

function Chronic({
  entries,
  profile,
  excluded,
}: {
  entries: ChronicEntry[]
  profile: PatientProfilePublic
  excluded: readonly string[]
}) {
  const { t } = useTranslation(["summary", "profile"])
  const tAny = t as unknown as TFunction
  return (
    <Section id="cronicos" title={t("chronic.title")}>
      {entries.length === 0 ? (
        <Empty>
          {profile.sections_none.includes("chronic")
            ? t("chronic.denied")
            : t("notRecorded")}
        </Empty>
      ) : (
        <ul className="flex flex-col gap-3">
          {entries.map((entry) => (
            <Entry
              key={entry.id}
              sensitive={entry.sensitive}
              excluded={excluded.includes(entry.id)}
              title={chronicTitle(entry, tAny)}
              detail={join([
                entry.status &&
                  tAny(`profile:history.options.status.${entry.status}`),
                entry.since &&
                  whenSummary(entry.since, profile.birth_date, tAny, "since"),
                entry.treatment,
              ])}
            />
          ))}
        </ul>
      )}
    </Section>
  )
}

function Medication({
  records,
  excluded,
}: {
  records: HealthRecordPublic[]
  excluded: readonly string[]
}) {
  const { t } = useTranslation("summary")
  const prescriptions = records
    .filter((r) => r.record_type === "prescription" && !r.archived)
    .sort((a, b) => b.occurred_on.localeCompare(a.occurred_on))
  return (
    <Section id="medicacion" title={t("medication.title")}>
      {prescriptions.length === 0 ? (
        <Empty>{t("medication.empty")}</Empty>
      ) : (
        <ul className="flex flex-col gap-3">
          {prescriptions.flatMap((record) =>
            record.medicines.map((medicine: SummaryMedicine) => (
              <Entry
                key={medicine.id}
                sensitive={medicine.sensitive}
                excluded={excluded.includes(medicine.id)}
                title={[medicine.name, medicine.dose].filter(Boolean).join(" ")}
                detail={join([
                  medicine.frequency,
                  t("medication.prescribedOn", {
                    date: formatDateMx(record.occurred_on),
                  }),
                ])}
              />
            )),
          )}
        </ul>
      )}
    </Section>
  )
}

export function SummaryDocument({
  profile,
  familyHistory,
  history,
  records,
  excluded,
}: {
  excluded: readonly string[]
  profile: PatientProfilePublic
  familyHistory: FamilyHistoryPublic[]
  history: HistoryEntry[]
  records: HealthRecordPublic[]
}) {
  return (
    <Card className="gap-0 divide-y py-0">
      <BasicData profile={profile} />
      <FamilyHistory entries={familyHistory} />
      <Pathological entries={history} profile={profile} />
      <Chronic
        entries={history.filter(
          (entry): entry is ChronicEntry => entry.section === "chronic",
        )}
        profile={profile}
        excluded={excluded}
      />
      <Medication records={records} excluded={excluded} />
    </Card>
  )
}
