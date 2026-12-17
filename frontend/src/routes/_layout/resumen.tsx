import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Suspense } from "react"
import { useTranslation } from "react-i18next"

import { HealthRecordsService, ProfileService } from "@/client"
import PendingItems from "@/components/Pending/PendingItems"
import {
  getHistoryQueryOptions,
  getProfileQueryOptions,
} from "@/components/Profile/queries"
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
  const { data: profile } = useSuspenseQuery(getProfileQueryOptions())
  const { data: familyHistory } = useSuspenseQuery({
    queryKey: ["family-history"],
    queryFn: async () => (await ProfileService.readFamilyHistory()).data,
  })
  const { data: history } = useSuspenseQuery(getHistoryQueryOptions())
  const { data: records } = useSuspenseQuery({
    queryKey: ["health-records"],
    queryFn: async () =>
      (
        await HealthRecordsService.recordsReadHealthRecords({
          query: { skip: 0, limit: 100 },
        })
      ).data,
  })

  const sensitiveCount =
    history.data.filter((e) => e.section === "chronic" && e.sensitive).length +
    records.data
      .filter((r) => r.record_type === "prescription" && !r.archived)
      .flatMap((r): SummaryMedicine[] => r.medicines)
      .filter((m) => m.sensitive).length

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <SummaryDocument
        profile={profile}
        familyHistory={familyHistory.data}
        history={history.data}
        records={records.data}
      />
      <ShareCard sensitiveCount={sensitiveCount} />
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
