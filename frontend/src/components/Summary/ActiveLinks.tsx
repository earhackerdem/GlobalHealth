import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"

import { SummaryService } from "@/client"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

/** How long a link lives: the same 24 h the API enforces (LINK_LIFETIME). */
const LINK_HOURS = 24

/** The API sends UTC without a zone: read it as UTC. */
const utc = (value: string) =>
  new Date(/(?:z|[+-]\d\d:?\d\d)$/i.test(value) ? value : `${value}Z`)

const when = (date: Date) =>
  date.toLocaleString("es-MX", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  })

/** The patient's links that still open, each with a way to turn it off. */
export default function ActiveLinks({
  onRevoked,
}: {
  onRevoked?: (id: string) => void
}) {
  const { t } = useTranslation("summary")
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()

  const { data } = useQuery({
    queryKey: ["summary-shares"],
    queryFn: async () => (await SummaryService.readShares()).data,
  })

  const revoke = useMutation({
    mutationFn: (id: string) => SummaryService.revokeShare({ path: { id } }),
    onSuccess: (_, id) => {
      showSuccessToast(t("share.links.revoked"))
      onRevoked?.(id)
      return queryClient.invalidateQueries({ queryKey: ["summary-shares"] })
    },
    onError: handleError.bind(showErrorToast),
  })

  const now = Date.now()
  const active = (data?.data ?? [])
    .filter((link) => !link.revoked_at)
    .map((link) => {
      const created = utc(link.created_at)
      return {
        id: link.id,
        created,
        expires: new Date(created.getTime() + LINK_HOURS * 3_600_000),
      }
    })
    .filter((link) => link.expires.getTime() > now)

  return (
    <section
      data-seccion="enlaces-activos"
      className="flex flex-col gap-2 border-t pt-4"
    >
      <h3 className="text-sm font-semibold">{t("share.links.title")}</h3>
      {active.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("share.links.none")}</p>
      ) : (
        <>
          <p className="text-xs text-muted-foreground">
            {t("share.links.hint")}
          </p>
          <ul className="flex flex-col gap-2">
            {active.map((link) => (
              <li
                key={link.id}
                className="flex items-center justify-between gap-3 text-sm"
              >
                <span>
                  {t("share.links.item", {
                    created: when(link.created),
                    expires: when(link.expires),
                  })}
                </span>
                <LoadingButton
                  type="button"
                  variant="outline"
                  size="sm"
                  loading={revoke.isPending && revoke.variables === link.id}
                  aria-label={t("share.links.revokeLabel", {
                    created: when(link.created),
                  })}
                  onClick={() => revoke.mutate(link.id)}
                >
                  {t("share.links.revoke")}
                </LoadingButton>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
