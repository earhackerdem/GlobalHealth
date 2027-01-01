import { zodResolver } from "@hookform/resolvers/zod"
import { X } from "lucide-react"
import { type ReactNode, useRef, useState } from "react"
import { useFieldArray, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import type { HealthRecordMedicineCreate } from "@/client"
import { mentions } from "@/components/Summary/mentions"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { DialogClose, DialogFooter } from "@/components/ui/dialog"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { LoadingButton } from "@/components/ui/loading-button"
import { Textarea } from "@/components/ui/textarea"
import i18n from "@/i18n"

const medicineSchema = z.object({
  name: z.string(),
  dose: z.string(),
  frequency: z.string(),
  route: z.string(),
  sensitive: z.boolean(),
})

export const prescriptionFormSchema = z.object({
  professional: z.string(),
  occurred_on: z
    .string()
    .min(1, { message: i18n.t("records:validation.dateRequired") }),
  medicines: z
    .array(medicineSchema)
    .superRefine((medicines, ctx) => {
      // A row with data but no name must NOT be dropped silently (finding
      // C5): it errors on that row's name field instead.
      medicines.forEach((m, index) => {
        const hasData =
          m.dose.trim().length > 0 ||
          m.frequency.trim().length > 0 ||
          m.route.trim().length > 0 ||
          m.sensitive
        if (m.name.trim().length === 0 && hasData) {
          ctx.addIssue({
            code: "custom",
            path: [index, "name"],
            message: i18n.t("records:validation.medicineNameRequired"),
          })
        }
      })
    })
    .refine(
      // At least one medicine with a name: empty rows do not count (AC-1).
      (medicines) => medicines.some((m) => m.name.trim().length > 0),
      { message: i18n.t("records:validation.medicinesRequired") },
    ),
  diagnosis: z.string(),
  notes: z.string(),
})

export type PrescriptionFormData = z.infer<typeof prescriptionFormSchema>

export const emptyMedicineRow = {
  name: "",
  dose: "",
  frequency: "",
  route: "",
  sensitive: false,
}

/** Rows with a name become the API payload; blanks map to null, never "".
 * Named-but-incomplete is the only silent-drop case left: a FULLY empty row
 * (the "minimum one row" placeholder) — rows with data and no name are a
 * validation error (finding C5). `route` round-trips too (finding S5). */
export function medicinesPayload(
  data: PrescriptionFormData,
): HealthRecordMedicineCreate[] {
  return data.medicines
    .filter((m) => m.name.trim().length > 0)
    .map((m) => ({
      name: m.name.trim(),
      dose: m.dose.trim() || null,
      frequency: m.frequency.trim() || null,
      route: m.route.trim() || null,
      sensitive: m.sensitive,
    }))
}

interface PrescriptionFormProps {
  defaultValues: PrescriptionFormData
  pending: boolean
  onSubmit: (data: PrescriptionFormData) => void
  /** Optional extra control (e.g. the creation-only attachment input, delta
   * AC11) rendered after the notes field, inside the form grid. */
  attachmentSlot?: ReactNode
}

/**
 * Shared capture/edit form for a prescription (prototype
 * product/prototipos/receta-primero.html): doctor, date, 1..N medicine rows,
 * optional diagnosis and notes. Validation mirrors the API contract with zod
 * (noValidate), es-MX messages.
 */
const PrescriptionForm = ({
  defaultValues,
  pending,
  onSubmit,
  attachmentSlot,
}: PrescriptionFormProps) => {
  const { t } = useTranslation("records")

  const form = useForm<PrescriptionFormData>({
    resolver: zodResolver(prescriptionFormSchema),
    mode: "onSubmit",
    criteriaMode: "all",
    defaultValues,
  })

  const { fields, append, remove } = useFieldArray({
    control: form.control,
    name: "medicines",
  })

  // A medicine this prescription already had marked stays marked when its row
  // is removed and typed again: the form sends the flag, so the API cannot
  // inherit it. Names match as the API matches them (either one naming the
  // other). `auto` holds the rows ticked this way; `touched`, the rows the
  // patient decided on: a tick, an untick, or an unmarked namesake saved so.
  const marked = defaultValues.medicines
    .filter((m) => m.sensitive)
    .map((m) => m.name)
  const isMarked = (name: string) =>
    marked.some((other) => mentions(name, [other]) || mentions(other, [name]))
  const auto = useRef(new Set<string>())
  const [touched] = useState(
    () =>
      new Set(
        fields
          .filter((_, index) => {
            const m = defaultValues.medicines[index]
            return !m?.sensitive && isMarked(m?.name ?? "")
          })
          .map((row) => row.id),
      ),
  )
  const followName = (rowId: string, index: number, name: string) => {
    if (touched.has(rowId)) return
    const path = `medicines.${index}.sensitive` as const
    if (isMarked(name)) {
      if (form.getValues(path)) return
      auto.current.add(rowId)
      form.setValue(path, true)
    } else if (auto.current.delete(rowId)) {
      form.setValue(path, false)
    }
  }

  const medicinesError =
    form.formState.errors.medicines?.root?.message ??
    form.formState.errors.medicines?.message

  return (
    <Form {...form}>
      <form
        data-seccion="receta-formulario"
        onSubmit={form.handleSubmit(onSubmit)}
        noValidate
      >
        <div className="grid gap-4 py-4">
          <FormField
            control={form.control}
            name="professional"
            render={({ field }) => (
              <FormItem>
                <FormLabel>{t("prescriptionForm.doctor")}</FormLabel>
                <FormControl>
                  <Input type="text" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="occurred_on"
            render={({ field }) => (
              <FormItem>
                <FormLabel>{t("prescriptionForm.date")}</FormLabel>
                <FormControl>
                  <Input type="date" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <div className="flex flex-col gap-3">
            <p className="text-sm font-medium">
              {t("prescriptionForm.medicines")}
            </p>
            {fields.map((row, index) => (
              // fieldset: each medicine row is announced as one unit
              // (finding K5); min-w-0 resets its min-content default so the
              // flex row keeps working.
              <fieldset
                key={row.id}
                aria-label={t("prescriptionForm.medicineRowGroup", {
                  number: index + 1,
                })}
                className="m-0 flex min-w-0 items-end gap-2 border-0 p-0"
              >
                <div className="grid flex-1 gap-2 sm:grid-cols-2">
                  <FormField
                    control={form.control}
                    name={`medicines.${index}.name`}
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>
                          {t("prescriptionForm.medicineName")}
                        </FormLabel>
                        <FormControl>
                          <Input
                            type="text"
                            {...field}
                            onChange={(event) => {
                              field.onChange(event)
                              followName(row.id, index, event.target.value)
                            }}
                          />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name={`medicines.${index}.dose`}
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>
                          {t("prescriptionForm.medicineDose")}
                        </FormLabel>
                        <FormControl>
                          <Input type="text" {...field} />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name={`medicines.${index}.frequency`}
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>
                          {t("prescriptionForm.medicineFrequency")}
                        </FormLabel>
                        <FormControl>
                          <Input type="text" {...field} />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name={`medicines.${index}.route`}
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>
                          {t("prescriptionForm.medicineRoute")}
                        </FormLabel>
                        <FormControl>
                          <Input type="text" {...field} />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name={`medicines.${index}.sensitive`}
                    render={({ field }) => (
                      <FormItem className="flex items-start gap-2 sm:col-span-2">
                        <FormControl>
                          <Checkbox
                            id={`${row.id}-sensitive`}
                            checked={field.value}
                            onCheckedChange={(checked) => {
                              touched.add(row.id)
                              field.onChange(checked === true)
                            }}
                            aria-describedby={`${row.id}-sensitive-hint`}
                            className="mt-0.5"
                          />
                        </FormControl>
                        <div className="grid gap-1">
                          <Label htmlFor={`${row.id}-sensitive`}>
                            {t("prescriptionForm.sensitive")}
                          </Label>
                          <p
                            id={`${row.id}-sensitive-hint`}
                            className="text-sm text-muted-foreground"
                          >
                            {t("prescriptionForm.sensitiveHint")}
                          </p>
                        </div>
                      </FormItem>
                    )}
                  />
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={t("prescriptionForm.removeMedicine")}
                  // Minimum one row, like the prototype: with one row left
                  // the button is disabled instead of a silent no-op (K5).
                  disabled={fields.length <= 1}
                  onClick={() => remove(index)}
                >
                  <X />
                </Button>
              </fieldset>
            ))}
            {medicinesError && (
              <p className="text-sm font-medium text-destructive">
                {medicinesError}
              </p>
            )}
            <Button
              type="button"
              variant="link"
              className="self-start px-0"
              onClick={() => append({ ...emptyMedicineRow })}
            >
              {t("prescriptionForm.addMedicine")}
            </Button>
          </div>

          <FormField
            control={form.control}
            name="diagnosis"
            render={({ field }) => (
              <FormItem>
                <FormLabel>{t("prescriptionForm.diagnosis")}</FormLabel>
                <FormControl>
                  <Input type="text" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="notes"
            render={({ field }) => (
              <FormItem>
                <FormLabel>{t("prescriptionForm.notes")}</FormLabel>
                <FormControl>
                  {/* Textarea: Enter inserts a line break and never submits
                      the form (delta AC9). */}
                  <Textarea {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          {attachmentSlot}
        </div>

        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline" disabled={pending}>
              {t("common:actions.cancel")}
            </Button>
          </DialogClose>
          <LoadingButton type="submit" loading={pending}>
            {t("prescriptionForm.submit")}
          </LoadingButton>
        </DialogFooter>
      </form>
    </Form>
  )
}

export default PrescriptionForm
