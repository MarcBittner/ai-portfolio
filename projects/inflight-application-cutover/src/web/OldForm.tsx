import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm, type Resolver } from "react-hook-form";
import { z } from "zod";
import { isTask, oldItems } from "../shared/items";
import type { OldApplication } from "../shared/model";
import { messageOf } from "./api";
import { FieldError, Notice } from "./parts";

const share = z
  .string()
  .trim()
  .regex(/^(\d{1,3})?$/, "Whole percent only")
  .refine((text) => Number(text) <= 100, "At most 100");

const schema = z.object({
  legal_name: z.string().trim().min(1, "Enter the legal name"),
  address: z.string().trim().min(1, "Enter the address"),
  people: z.array(z.object({ id: z.string(), full_name: z.string().trim().min(1, "Enter a name"), share, is_signer: z.boolean() })),
});
type Values = z.infer<typeof schema>;

/** The form on the old API, with the old API's habits: one address line, whole percents, an empty share saved as 0. */
export function OldForm({ app, act }: { app: OldApplication; act: (action: object) => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useForm<Values>({
    resolver: zodResolver(schema) as Resolver<Values>,
    defaultValues: {
      legal_name: app.legal_name,
      address: app.address,
      people: app.people.map((person) => ({ id: person.id, full_name: person.full_name, share: person.ownership_percent ? String(person.ownership_percent) : "", is_signer: person.is_signer })),
    },
  });
  const { errors, isDirty } = form.formState;
  const run = async (action: object) => {
    setBusy(true);
    setError("");
    try {
      await act(action);
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy(false);
    }
  };
  if (app.status === "SUBMITTED") return <Notice tone="good">This application is submitted and in review.</Notice>;

  const items = oldItems(app);
  const signer = app.people.find((person) => person.is_signer);
  return (
    <div className="grid gap-5">
      <form
        noValidate
        className="grid gap-3"
        onSubmit={form.handleSubmit((values) =>
          run({ action: "save", ...values, people: values.people.map(({ share: text, ...person }) => ({ ...person, ownership_percent: Number(text) })) }),
        )}
      >
        <label className="text-sm">
          Legal name
          <input className="field mt-0.5" aria-invalid={Boolean(errors.legal_name)} {...form.register("legal_name")} />
          <FieldError>{errors.legal_name?.message}</FieldError>
        </label>
        <label className="text-sm">
          Address
          <input className="field mt-0.5" aria-invalid={Boolean(errors.address)} {...form.register("address")} />
          <FieldError>{errors.address?.message}</FieldError>
        </label>
        {app.people.map((person, index) => (
          <fieldset key={person.id} className="box p-3">
            <legend className="px-1 text-sm font-semibold">Person {index + 1}</legend>
            <div className="flex flex-wrap items-end gap-3">
              <label className="min-w-36 flex-1 text-sm">
                Name
                <input className="field mt-0.5" aria-invalid={Boolean(errors.people?.[index]?.full_name)} {...form.register(`people.${index}.full_name`)} />
              </label>
              {person.is_owner && (
                <label className="w-20 text-sm">
                  Share %
                  <input className="field mt-0.5" inputMode="numeric" aria-invalid={Boolean(errors.people?.[index]?.share)} {...form.register(`people.${index}.share`)} />
                </label>
              )}
              <label className="flex items-center gap-2 pb-2 text-sm">
                <input type="checkbox" {...form.register(`people.${index}.is_signer`)} /> Signs
              </label>
            </div>
            <FieldError>{errors.people?.[index]?.full_name?.message ?? errors.people?.[index]?.share?.message}</FieldError>
          </fieldset>
        ))}
        <button className="btn justify-self-start" disabled={busy}>
          Save details
        </button>
      </form>
      <section className="grid gap-2">
        <h2 className="text-sm font-semibold">Still to do</h2>
        {items.filter((item) => !isTask(item)).map((item) => (
          <p key={item.id} className="text-sm text-quiet">{item.label}</p>
        ))}
        {isDirty && <p className="text-sm text-quiet">Save your changes first.</p>}
        <div className="flex flex-wrap gap-2">
          {items.map((item) =>
            item.kind === "check" ? (
              <button key={item.id} className="btn" disabled={busy || isDirty} onClick={() => run({ action: "check", person: item.person })}>
                {item.label}
              </button>
            ) : item.kind === "sign" ? (
              <button key={item.id} className="btn" disabled={busy || isDirty || !signer} onClick={() => run({ action: "sign", person: signer!.id })}>
                Sign agreement as {signer?.full_name ?? "a signer"}
              </button>
            ) : item.kind === "signer" ? (
              <p key={item.id} className="w-full text-sm text-quiet">Tick Signs for one person.</p>
            ) : null,
          )}
          {items.length === 0 && (
            <button className="btn btn-main" disabled={busy || isDirty} onClick={() => run({ action: "submit" })}>
              Submit application
            </button>
          )}
        </div>
        <FieldError>{error}</FieldError>
      </section>
    </div>
  );
}
