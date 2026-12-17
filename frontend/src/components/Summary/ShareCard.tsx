import { useMutation } from "@tanstack/react-query"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { client } from "@/client/client.gen"
import ChipGroup from "@/components/Profile/ChipGroup"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

type Format = "link" | "pdf"

export function ShareCard({
  includeSensitive,
  onIncludeSensitiveChange,
}: {
  includeSensitive: boolean
  onIncludeSensitiveChange: (next: boolean) => void
}) {
  const { t } = useTranslation("summary")
  const { showErrorToast } = useCustomToast()
  const [format, setFormat] = useState<Format>("link")

  // TODO(mock-en-la-app): provisional call; the endpoint only exists in the
  // mock. Replace it with the generated client when the backend lands.
  const share = useMutation({
    mutationFn: async () =>
      (
        await client.post<{ 200: { url: string } }, unknown, true>({
          url: "/api/v1/summary/share",
          security: [{ scheme: "bearer", type: "http" }],
          body: { format, include_sensitive: includeSensitive },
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
        <div className="flex items-start gap-3">
          <Checkbox
            id="summary-include-sensitive"
            checked={includeSensitive}
            disabled={share.isPending}
            onCheckedChange={(checked) => {
              onIncludeSensitiveChange(checked === true)
              share.reset()
            }}
          />
          <div className="grid gap-1">
            <Label htmlFor="summary-include-sensitive" className="font-normal">
              {t("share.includeSensitive")}
            </Label>
            <p className="text-sm text-muted-foreground">
              {t("share.includeSensitiveHint")}
            </p>
          </div>
        </div>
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
