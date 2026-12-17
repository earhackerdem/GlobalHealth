import { useMutation } from "@tanstack/react-query"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { client } from "@/client/client.gen"
import ChipGroup, {
  ChipMultiGroup,
  type ChipOption,
} from "@/components/Profile/ChipGroup"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

type Format = "link" | "pdf"

export function ShareCard({
  sensitiveItems,
  excluded,
  onExcludedChange,
}: {
  sensitiveItems: readonly ChipOption<string>[]
  excluded: readonly string[]
  onExcludedChange: (next: string[]) => void
}) {
  const { t } = useTranslation("summary")
  const { showErrorToast } = useCustomToast()
  const [format, setFormat] = useState<Format>("link")
  const [choosing, setChoosing] = useState(false)

  // TODO(mock-en-la-app): provisional call; the endpoint only exists in the
  // mock. Replace it with the generated client when the backend lands.
  const share = useMutation({
    mutationFn: async () =>
      (
        await client.post<{ 200: { url: string } }, unknown, true>({
          url: "/api/v1/summary/share",
          security: [{ scheme: "bearer", type: "http" }],
          body: { format, exclude: excluded },
          headers: { "Content-Type": "application/json" },
          throwOnError: true,
        })
      ).data,
    onError: handleError.bind(showErrorToast),
  })

  return (
    <Card data-seccion="compartir" className="lg:sticky lg:top-20">
      <CardHeader>
        <CardTitle>{t("share.title")}</CardTitle>
        <CardDescription>{t("share.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        {sensitiveItems.length > 0 && (
          <div className="flex flex-col items-start gap-3">
            <p className="w-full rounded-md bg-muted px-3 py-2 text-sm">
              {excluded.length === 0
                ? t("share.sensitiveNote", { count: sensitiveItems.length })
                : t("share.excludedNote", { count: excluded.length })}
            </p>
            {choosing ? (
              <ChipMultiGroup
                label={t("share.excludeLabel")}
                options={sensitiveItems}
                values={excluded}
                onChange={(next) => {
                  if (share.isPending) return
                  onExcludedChange(next)
                  share.reset()
                }}
              />
            ) : (
              <Button
                type="button"
                variant="link"
                className="h-auto p-0"
                onClick={() => setChoosing(true)}
              >
                {t("share.excludeOpen")}
              </Button>
            )}
          </div>
        )}
        <ChipGroup<Format>
          label={t("share.format")}
          options={[
            { value: "link", label: t("share.formats.link") },
            { value: "pdf", label: t("share.formats.pdf") },
          ]}
          value={format}
          onChange={(next) => {
            if (!next || share.isPending) return
            setFormat(next)
            share.reset()
          }}
        />
        <LoadingButton
          type="button"
          className="w-full"
          loading={share.isPending}
          onClick={() => share.mutate()}
        >
          {t("share.submit")}
        </LoadingButton>
        {share.data && (
          <div
            role="status"
            className="flex flex-col gap-1 rounded-md bg-muted px-3 py-2"
          >
            <span className="text-sm font-medium">
              {t(`share.ready.${format}`)}
            </span>
            <span className="text-sm text-muted-foreground [overflow-wrap:anywhere]">
              {share.data.url}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
