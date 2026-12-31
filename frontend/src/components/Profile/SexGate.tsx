import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { ProfileService } from "@/client"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
} from "@/components/ui/card"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import ChipGroup from "./ChipGroup"

/**
 * The one question that cannot be skipped: without the sex the app does not
 * know which medical questions apply. Mounted by the layout in place of every
 * screen but /settings.
 */
function SexGate() {
  const { t } = useTranslation("profile")
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [sex, setSex] = useState<"female" | "male" | null>(null)

  const mutation = useMutation({
    mutationFn: (value: "female" | "male") =>
      ProfileService.updateProfile({ body: { sex: value } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profile"] }),
    onError: handleError.bind(showErrorToast),
  })

  return (
    <Card
      className="max-w-2xl"
      data-testid="sex-gate"
      data-seccion="sexo"
      data-titulo="Pregunta del sexo (SX-1, SX-2)"
    >
      <CardHeader>
        <h1 data-slot="card-title" className="leading-none font-semibold">
          {t("sexGate.title")}
        </h1>
        <CardDescription>{t("sexGate.description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <ChipGroup
          label={t("sexGate.title")}
          showLabel={false}
          options={[
            { value: "female", label: t("sexOptions.female") },
            { value: "male", label: t("sexOptions.male") },
          ]}
          value={sex}
          onChange={setSex}
        />
      </CardContent>
      <CardFooter>
        <LoadingButton
          className="ml-auto"
          disabled={!sex}
          loading={mutation.isPending}
          onClick={() => sex && mutation.mutate(sex)}
        >
          {t("wizard.continue")}
        </LoadingButton>
      </CardFooter>
    </Card>
  )
}

export default SexGate
