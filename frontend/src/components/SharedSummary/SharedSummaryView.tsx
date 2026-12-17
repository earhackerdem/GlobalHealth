import { EyeOff, LinkIcon, WifiOff } from "lucide-react"
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import type { SharedSummaryPublic } from "@/client"
import { SummaryDocument } from "@/components/Summary/SummaryDocument"
import { Button } from "@/components/ui/button"
import { toDocumentProps } from "./toDocumentProps"

// TODO(mock-en-la-app): `patient_name` is proposed in the mock; the backend
// adds it to the snapshot once this screen is approved.
export type SharedSummaryData = SharedSummaryPublic & {
  patient_name?: string | null
}

const LINK_LIFETIME_MS = 24 * 60 * 60 * 1000

function formatMoment(date: Date) {
  return new Intl.DateTimeFormat("es-MX", {
    day: "numeric",
    month: "long",
    hour: "numeric",
    minute: "2-digit",
  }).format(date)
}

/** The API sends UTC without a zone designator. */
function parseUtc(value: string) {
  return new Date(/(Z|[+-]\d\d:?\d\d)$/.test(value) ? value : `${value}Z`)
}

export function SharedSummaryView({ data }: { data: SharedSummaryData }) {
  const { t } = useTranslation("shared")
  const shared = parseUtc(data.created_at)
  const expires = new Date(shared.getTime() + LINK_LIFETIME_MS)
  return (
    <div className="flex flex-col gap-5">
      <header data-seccion="encabezado" className="flex flex-col gap-1">
        <p className="text-sm text-muted-foreground">{t("eyebrow")}</p>
        <h1 className="text-2xl font-bold tracking-tight [overflow-wrap:anywhere]">
          {data.patient_name || t("anonymous")}
        </h1>
        <p className="text-sm text-muted-foreground">
          {t("dates", {
            shared: formatMoment(shared),
            expires: formatMoment(expires),
          })}
        </p>
      </header>
      {data.not_shared > 0 && (
        <div data-seccion="no-compartido" className="flex flex-col gap-3">
          <p className="flex items-start gap-2 rounded-md border border-dashed px-3 py-2 text-sm">
            <EyeOff aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            {t("notShared", { count: data.not_shared })}
          </p>
        </div>
      )}
      <SummaryDocument {...toDocumentProps(data)} excluded={[]} />
      <footer
        data-seccion="origen"
        className="text-sm text-muted-foreground text-balance"
      >
        {t("origin")}
      </footer>
    </div>
  )
}

function Notice({
  icon,
  title,
  body,
  children,
}: {
  icon: ReactNode
  title: string
  body: string
  children?: ReactNode
}) {
  return (
    <div className="flex min-h-[60svh] flex-col items-center justify-center gap-4 text-center">
      <div className="rounded-full bg-muted p-4">{icon}</div>
      <div className="flex max-w-sm flex-col gap-2">
        <h1 className="text-xl font-semibold">{title}</h1>
        <p className="text-sm text-muted-foreground text-balance">{body}</p>
      </div>
      {children}
    </div>
  )
}

export function LinkUnavailable() {
  const { t } = useTranslation("shared")
  return (
    <Notice
      icon={<LinkIcon aria-hidden="true" className="size-6" />}
      title={t("unavailable.title")}
      body={t("unavailable.body")}
    />
  )
}

export function LoadFailed({ onRetry }: { onRetry: () => void }) {
  const { t } = useTranslation("shared")
  return (
    <Notice
      icon={<WifiOff aria-hidden="true" className="size-6" />}
      title={t("failed.title")}
      body={t("failed.body")}
    >
      <Button variant="outline" onClick={onRetry}>
        {t("failed.retry")}
      </Button>
    </Notice>
  )
}
