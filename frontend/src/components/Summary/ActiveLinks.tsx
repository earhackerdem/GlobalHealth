import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Loader2 } from "lucide-react"
import { useRef, useState } from "react"
import { useTranslation } from "react-i18next"

import { SummaryService } from "@/client"
import { Button } from "@/components/ui/button"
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

/** With seconds: links made in the same minute must not read the same. */
const createdAt = (date: Date) =>
  date.toLocaleString("es-MX", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  })

/** One link. It keeps its own request, so a second press sends nothing, and it
 * stays focusable while sending (aria-disabled, D20). */
function LinkRow({
  id,
  created,
  expires,
  onRevoked,
}: {
  id: string
  created: Date
  expires: Date
  onRevoked: (id: string, button: HTMLButtonElement | null) => void
}) {
  const { t } = useTranslation("summary")
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const button = useRef<HTMLButtonElement>(null)
  const revoke = useMutation({
    mutationFn: () => SummaryService.revokeShare({ path: { id } }),
    onSuccess: () => {
      showSuccessToast(t("share.links.revoked"))
      onRevoked(id, button.current)
    },
    onError: handleError.bind(showErrorToast),
  })
  const sending = revoke.isPending || revoke.isSuccess

  return (
    <li className="flex items-center justify-between gap-3 text-sm">
      <span>
        {t("share.links.item", {
          created: createdAt(created),
          expires: when(expires),
        })}
      </span>
      <Button
        ref={button}
        type="button"
        variant="outline"
        size="sm"
        className="aria-disabled:opacity-50"
        aria-disabled={sending || undefined}
        aria-label={t("share.links.revokeLabel", {
          created: createdAt(created),
        })}
        onClick={() => {
          if (!sending) revoke.mutate()
        }}
      >
        {sending && <Loader2 aria-hidden="true" className="animate-spin" />}
        {t("share.links.revoke")}
      </Button>
    </li>
  )
}

/** The patient's links that still open, each with a way to turn it off. */
export default function ActiveLinks({
  onRevoked,
}: {
  onRevoked?: (id: string) => void
}) {
  const { t } = useTranslation("summary")
  const queryClient = useQueryClient()
  const heading = useRef<HTMLHeadingElement>(null)

  // Kept apart from the list: a link just turned off must leave even if the
  // list cannot be read again.
  const [off, setOff] = useState<ReadonlySet<string>>(new Set())

  const { data, isError, isFetching, fetchStatus, refetch } = useQuery({
    queryKey: ["summary-shares"],
    queryFn: async () => (await SummaryService.readShares()).data,
  })

  const revoked = (id: string, button: HTMLButtonElement | null) => {
    // The row is about to go: take its focus before it falls to <body>.
    if (document.activeElement === button) heading.current?.focus()
    setOff((ids) => new Set(ids).add(id))
    onRevoked?.(id)
    void queryClient.invalidateQueries({ queryKey: ["summary-shares"] })
  }

  const now = Date.now()
  const active = (data?.data ?? [])
    .filter((link) => !link.revoked_at && !off.has(link.id))
    .map((link) => {
      const created = utc(link.created_at)
      return {
        id: link.id,
        created,
        expires: new Date(created.getTime() + LINK_HOURS * 3_600_000),
      }
    })
    .filter((link) => link.expires.getTime() > now)

  // «None» is a claim about who can read the record: only a list that was
  // actually read may make it, and not while it is being read again.
  return (
    <section
      data-seccion="enlaces-activos"
      className="flex flex-col gap-2 border-t pt-4"
    >
      <h3 ref={heading} tabIndex={-1} className="text-sm font-semibold">
        {t("share.links.title")}
      </h3>
      {isError && (
        <div role="alert" className="flex flex-col items-start gap-2 text-sm">
          <p>{t("share.links.error")}</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-disabled={isFetching || undefined}
            className="aria-disabled:opacity-50"
            onClick={() => {
              if (isFetching) return
              // This button goes away while the list is read again.
              heading.current?.focus()
              void refetch()
            }}
          >
            {t("share.links.retry")}
          </Button>
        </div>
      )}
      {active.length === 0 ? (
        !isError && (
          <p className="text-sm text-muted-foreground">
            {t(
              data && fetchStatus === "idle"
                ? "share.links.none"
                : "share.links.loading",
            )}
          </p>
        )
      ) : (
        <>
          <p className="text-xs text-muted-foreground">
            {t("share.links.hint")}
          </p>
          <ul className="flex flex-col gap-2">
            {active.map((link) => (
              <LinkRow key={link.id} {...link} onRevoked={revoked} />
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
