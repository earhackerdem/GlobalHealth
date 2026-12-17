import { useQuery } from "@tanstack/react-query"
import { createFileRoute, useLocation } from "@tanstack/react-router"
import { AxiosError } from "axios"
import { useTranslation } from "react-i18next"

import { SharedService } from "@/client"
import {
  LinkUnavailable,
  LoadFailed,
  type SharedSummaryData,
  SharedSummaryView,
} from "@/components/SharedSummary/SharedSummaryView"
import { Skeleton } from "@/components/ui/skeleton"
import i18n from "@/i18n"

// Public: whoever has the link opens it, without an account (FR-015).
export const Route = createFileRoute("/compartido")({
  component: SharedPage,
  head: () => ({
    meta: [
      { title: i18n.t("shared:pageTitle") },
      { name: "robots", content: "noindex, nofollow" },
    ],
  }),
})

function SharedPage() {
  const { t } = useTranslation("shared")
  // The token travels in the fragment, which the browser never sends.
  const token = useLocation({ select: (location) => location.hash })
  const { data, error, isPending, refetch } = useQuery({
    queryKey: ["shared-summary", token],
    enabled: token !== "",
    queryFn: async () =>
      (await SharedService.openShare({ body: { token } }))
        .data as SharedSummaryData,
    // Every open is logged for the patient: no background refetches.
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: 0,
  })

  const unavailable =
    token === "" ||
    (error instanceof AxiosError &&
      [404, 422].includes(error.response?.status ?? 0))

  return (
    <main className="mx-auto w-full max-w-2xl px-4 py-8 sm:py-12">
      {unavailable ? (
        <LinkUnavailable />
      ) : error ? (
        <LoadFailed onRetry={() => void refetch()} />
      ) : isPending ? (
        <div role="status" aria-label={t("loading")} className="space-y-4">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-96 w-full" />
        </div>
      ) : (
        <SharedSummaryView data={data} />
      )}
    </main>
  )
}
