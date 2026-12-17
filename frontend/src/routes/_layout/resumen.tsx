import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Suspense, useState } from "react"
import { useTranslation } from "react-i18next"

import { HealthRecordsService, ProfileService } from "@/client"
import PendingItems from "@/components/Pending/PendingItems"
import { type ChronicEntry, chronicTitle } from "@/components/Profile/history"
import {
  getHistoryQueryOptions,
  getProfileQueryOptions,
} from "@/components/Profile/queries"
import { mentions } from "@/components/Summary/mentions"
import { ShareCard } from "@/components/Summary/ShareCard"
import {
  SummaryDocument,
  type SummaryMedicine,
} from "@/components/Summary/SummaryDocument"
import i18n from "@/i18n"

export const Route = createFileRoute("/_layout/resumen")({
  component: SummaryPage,
  head: () => ({
    meta: [
      {
        title: i18n.t("summary:page.pageTitle"),
      },
    ],
  }),
})

function SummaryContent() {
  const { t } = useTranslation(["summary", "profile"])
  // What the patient leaves out of this one share (FR-014). Empty by default:
  // everything is shared (D26).
  const [excluded, setExcluded] = useState<string[]>([])

  const { data: profile } = useSuspenseQuery(getProfileQueryOptions())
  const { data: familyHistory } = useSuspenseQuery({
    queryKey: ["family-history"],
    queryFn: async () => (await ProfileService.readFamilyHistory()).data,
  })
  const { data: history } = useSuspenseQuery(getHistoryQueryOptions())
  const { data: records } = useSuspenseQuery({
    // All of them: the server shares every active prescription, however old.
    queryKey: ["health-records", "all"],
    queryFn: async () => {
      const read = async (limit: number) =>
        (
          await HealthRecordsService.recordsReadHealthRecords({
            query: { skip: 0, limit },
          })
        ).data
      let page = await read(100)
      while (page.data.length < page.count) page = await read(page.count)
      return page
    },
  })

  const medicines = records.data
    .filter((r) => r.record_type === "prescription" && !r.archived)
    .flatMap((r): SummaryMedicine[] => r.medicines)
  // A medicine is left out by name, so more than the tapped one can drop.
  const leftOutNames = medicines
    .filter((m) => excluded.includes(m.id))
    .map((m) => m.name)
  const notShared = [
    ...excluded,
    ...medicines.filter((m) => mentions(m.name, leftOutNames)).map((m) => m.id),
  ]

  const sensitiveItems = [
    ...history.data
      .filter(
        (e): e is ChronicEntry => e.section === "chronic" && !!e.sensitive,
      )
      .map((e) => ({ value: e.id, label: chronicTitle(e, t as never) })),
    ...medicines
      .filter((m) => m.sensitive)
      .map((m) => ({
        value: m.id,
        label: [m.name, m.dose].filter(Boolean).join(" "),
      })),
  ]

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <SummaryDocument
        profile={profile}
        familyHistory={familyHistory.data}
        history={history.data}
        records={records.data}
        excluded={notShared}
      />
      <ShareCard
        sensitiveItems={sensitiveItems}
        excluded={excluded}
        onExcludedChange={setExcluded}
      />
    </div>
  )
}

function SummaryPage() {
  const { t } = useTranslation("summary")
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t("page.title")}</h1>
        <p className="text-muted-foreground">{t("page.subtitle")}</p>
      </div>
      <Suspense fallback={<PendingItems />}>
        <SummaryContent />
      </Suspense>
    </div>
  )
}
