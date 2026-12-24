import { zodResolver } from "@hookform/resolvers/zod";
import { useMemo, useState, type ReactNode } from "react";
import { Group, Input, Label, NumberField, Radio, RadioGroup } from "react-aria-components";
import { Controller, useForm, type Resolver } from "react-hook-form";
import { z } from "zod";
import { percent } from "../shared/carry";
import { showDate } from "../shared/dates";
import { checkState, coversOf, isTask, mustBeChecked, newItems, STEPS, type Item, type Step } from "../shared/items";
import { address, documentName, STRUCTURES, type Answer, type DocumentId, type NewApplication } from "../shared/model";
import type { Partner } from "../shared/partners";
import { messageOf } from "./api";
import { FieldError, Notice } from "./parts";

export type Save = (answers: Answer[], submit?: boolean) => Promise<void>;
type Question = "structure" | "address" | "shares" | "control" | "signer";

const questionOf = (item: Item): Question | null =>
  item.kind === "share" || item.kind === "shares-total" ? "shares" : item.kind === "check" || item.kind === "wait" || item.kind === "sign" ? null : item.kind;

interface Values {
  structure: string;
  address: { line1: string; line2: string; city: string; state: string; zip: string };
  shares: Record<string, number>;
  control: string;
  signer: string;
}

export function NewForm({ app, partner, save }: { app: NewApplication; partner: Partner; save: Save }) {
  const [changing, setChanging] = useState<Question | null>(null);
  const items = newItems(app, partner);
  const tasks = items.filter(isTask);
  const waits = items.filter((item) => !isTask(item));
  const step = changing ? undefined : tasks[0]?.step;
  const questions = changing
    ? [changing]
    : [...new Set(tasks.filter((item) => item.step === step).map(questionOf).filter((each) => each !== null))];

  if (app.status === "SUBMITTED")
    return (
      <>
        <Steps now={undefined} items={[]} />
        <Notice tone="good">
          <strong>Application submitted.</strong> {partner.name} has everything it needs to open the account.
        </Notice>
        <Summary app={app} partner={partner} />
      </>
    );

  return (
    <>
      <Steps now={step} items={items} />
      {app.added.length === 0 && (
        <Notice tone="plain">
          <strong>We kept your earlier answers.</strong> {tasks.length === 1 ? "One thing is" : `${tasks.length} things are`} left.
        </Notice>
      )}
      {questions.length > 0 ? (
        <Questions key={`${questions.join()}-${app.participants.length}`} app={app} partner={partner} questions={questions} save={save} done={() => setChanging(null)} cancel={changing ? () => setChanging(null) : undefined} />
      ) : step === "identity" ? (
        <Identity app={app} partner={partner} items={tasks} save={save} />
      ) : step === "sign" ? (
        <Sign key={tasks[0]!.document} document={tasks[0]!.document!} app={app} partner={partner} save={save} />
      ) : waits.length > 0 ? (
        <Notice tone="warn">
          <strong>Nothing left for you to do.</strong> {waits[0]!.label}. You can submit as soon as it is back.
        </Notice>
      ) : (
        <Submit save={save} />
      )}
      <Summary app={app} partner={partner} change={changing ? undefined : setChanging} />
    </>
  );
}

function Steps({ now, items }: { now?: Step; items: Item[] }) {
  return (
    <ol className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
      {STEPS.map(({ id, name }) => {
        const mine = items.filter((item) => item.step === id);
        const state = mine.some(isTask) ? `${mine.filter(isTask).length} left` : mine.length ? "waiting" : "done";
        return (
          <li key={id} aria-current={now === id ? "step" : undefined} className={now === id ? "border-b-2 border-brand font-semibold" : "text-quiet"}>
            {name} <span className={state === "done" ? "text-good" : ""}>{state === "done" ? "✓" : `(${state})`}</span>
          </li>
        );
      })}
    </ol>
  );
}

function schemaFor(questions: Question[]) {
  const choose = z.string().min(1, "Choose one");
  const anything = z.any();
  const has = (question: Question) => questions.includes(question);
  return z.object({
    structure: has("structure") ? choose : anything,
    address: has("address") ? address : anything,
    shares: has("shares")
      ? z.record(z.string(), z.number({ error: "Enter a share" }).min(0.01, "Enter a share above 0%").max(100)).superRefine((shares, context) => {
          // Whole hundredths, because 33.1 + 33.4 is not exact in floating point.
          const total = Object.values(shares).reduce((sum, share) => sum + Math.round(share * 100), 0);
          if (total > 10_000) context.addIssue({ code: "custom", path: ["total"], message: `The shares add up to ${total / 100}%. They cannot be more than 100%.` });
        })
      : anything,
    control: has("control") ? choose : anything,
    signer: has("signer") ? choose : anything,
  });
}

function Questions(props: { app: NewApplication; partner: Partner; questions: Question[]; save: Save; done: () => void; cancel?: () => void }) {
  const { app, partner, questions, save, done, cancel } = props;
  const owners = app.participants.filter((person) => person.owner);
  const schema = useMemo(() => schemaFor(questions), [questions.join()]);
  const form = useForm<Values>({
    resolver: zodResolver(schema) as unknown as Resolver<Values>,
    defaultValues: {
      structure: app.structure === "STRUCTURE_UNSPECIFIED" ? "" : app.structure,
      address: app.address ?? { line1: "", line2: "", city: "", state: "", zip: "" },
      shares: Object.fromEntries(owners.map((person) => [person.id, person.ownership_bps === undefined ? NaN : person.ownership_bps / 100])),
      control: app.participants.find((person) => person.control_person)?.id ?? "",
      signer: "",
    },
  });
  const { errors, isSubmitting } = form.formState;

  const submit = form.handleSubmit(async (values) => {
    const answers = questions.map((question): Answer => {
      if (question === "structure") return { kind: "structure", value: values.structure as keyof typeof STRUCTURES };
      if (question === "address") return { kind: "address", value: values.address };
      if (question === "shares") return { kind: "shares", value: Object.fromEntries(owners.map((person) => [person.id, Math.round(values.shares[person.id]! * 100)])) };
      return { kind: question, person: values[question] };
    });
    try {
      await save(answers);
      done();
    } catch (error) {
      form.setError("root", { message: messageOf(error) });
    }
  });

  const choice = (name: "structure" | "control" | "signer", label: string, options: { value: string; text: ReactNode }[]) => (
    <Controller
      control={form.control}
      name={name}
      render={({ field, fieldState }) => (
        <RadioGroup value={field.value || null} onChange={field.onChange} onBlur={field.onBlur} isInvalid={fieldState.invalid} validationBehavior="aria">
          <Label className="label">{label}</Label>
          <div className="grid gap-2">
            {options.map((option) => (
              <Radio key={option.value} value={option.value} className="choice">
                <span className="min-w-0">{option.text}</span>
              </Radio>
            ))}
          </div>
          <FieldError>{fieldState.error?.message}</FieldError>
        </RadioGroup>
      )}
    />
  );

  const shareErrors = errors.shares as Record<string, { message?: string }> | undefined;
  return (
    <form onSubmit={submit} noValidate className="grid gap-5">
      {questions.includes("structure") &&
        choice(
          "structure",
          `What kind of ${app.entity_type === "LLC" ? "LLC" : "corporation"} is ${app.legal_name}?`,
          (app.entity_type === "LLC" ? (["SOLE_MEMBER_LLC", "MULTI_MEMBER_LLC"] as const) : (["C_CORPORATION", "S_CORPORATION"] as const)).map((value) => ({ value, text: STRUCTURES[value] })),
        )}
      {questions.includes("address") && (
        <fieldset>
          <legend className="label">Where is the business?</legend>
          {app.old_address && <p className="mb-2 text-sm text-quiet">You wrote: {app.old_address}</p>}
          <div className="grid grid-cols-6 gap-2.5">
            {(
              [
                ["line1", "Street and number", "col-span-6", "address-line1"],
                ["line2", "Floor or unit (optional)", "col-span-6", "address-line2"],
                ["city", "City", "col-span-6 sm:col-span-3", "address-level2"],
                ["state", "State", "col-span-2 sm:col-span-1", "address-level1"],
                ["zip", "ZIP code", "col-span-4 sm:col-span-2", "postal-code"],
              ] as const
            ).map(([name, label, width, complete]) => (
              <label key={name} className={`${width} text-sm`}>
                {label}
                <input className="field mt-0.5" autoComplete={complete} aria-invalid={Boolean(errors.address?.[name])} aria-describedby={`address-${name}`} {...form.register(`address.${name}`)} />
                <FieldError id={`address-${name}`}>{errors.address?.[name]?.message}</FieldError>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {questions.includes("shares") && (
        <fieldset className="grid gap-2.5">
          <legend className="label">How much of {app.legal_name} does each owner hold?</legend>
          {owners.map((person) => (
            <Controller
              key={person.id}
              control={form.control}
              name={`shares.${person.id}`}
              render={({ field }) => (
                <NumberField value={field.value} onChange={field.onChange} onBlur={field.onBlur} minValue={0} maxValue={100} formatOptions={{ maximumFractionDigits: 2 }} isInvalid={Boolean(shareErrors?.[person.id])} validationBehavior="aria">
                  <Group className="flex items-center gap-2">
                    <Label className="min-w-0 flex-1 text-sm">{person.full_name}</Label>
                    <Input className="field w-24! text-right" placeholder="?" />
                    <span className="text-sm">%</span>
                  </Group>
                  <FieldError>{shareErrors?.[person.id]?.message}</FieldError>
                </NumberField>
              )}
            />
          ))}
          <FieldError>{shareErrors?.total?.message}</FieldError>
        </fieldset>
      )}
      {questions.includes("control") &&
        choice(
          "control",
          "Who runs the business day to day?",
          app.participants.map((person) => ({
            value: person.id,
            text: (
              <>
                {person.full_name}
                {person.title && `, ${person.title}`}
                <span className="block text-quiet">{{ good: "Identity already checked", waiting: "Identity check running" }[checkState(person, app, partner) as string] ?? "Needs an identity check"}</span>
              </>
            ),
          })),
        )}
      {questions.includes("signer") && choice("signer", "Who may sign for the business?", app.participants.map((person) => ({ value: person.id, text: person.full_name })))}
      <FieldError>{errors.root?.message}</FieldError>
      <div className="flex flex-wrap gap-2">
        <button className="btn btn-main" disabled={isSubmitting}>
          {cancel ? "Save change" : "Save and continue"}
        </button>
        {cancel && (
          <button type="button" className="btn" onClick={cancel}>
            Keep as it was
          </button>
        )}
      </div>
    </form>
  );
}

function useAction() {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const run = async (name: string, action: () => Promise<void>) => {
    setBusy(name);
    setError("");
    try {
      await action();
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy("");
    }
  };
  return { busy, error, run };
}

function Identity({ app, partner, items, save }: { app: NewApplication; partner: Partner; items: Item[]; save: Save }) {
  const { busy, error, run } = useAction();
  return (
    <section className="grid gap-3">
      <h2 className="font-semibold">Confirm who is behind the business</h2>
      {items
        .filter((item) => item.kind === "check")
        .map((item) => {
          const person = app.participants.find((each) => each.id === item.person)!;
          const state = checkState(person, app, partner);
          return (
            <div key={item.id} className="box grid gap-2 p-3 text-sm">
              <p>
                <strong>{person.full_name}</strong> {mustBeChecked(person, partner)}.
              </p>
              <p className="text-quiet">
                Born {showDate(person.date_of_birth)}, {person.home_address}
              </p>
              {state === "other facts" && <p>These details changed after the last check, so it has to be run again.</p>}
              {state === "too old" && <p>The last check is more than {partner.checkReuseDays} days old.</p>}
              <button className="btn btn-main justify-self-start" disabled={busy !== ""} onClick={() => run(item.id, () => save([{ kind: "check", person: person.id }]))}>
                Check {person.full_name}
              </button>
            </div>
          );
        })}
      <FieldError>{error}</FieldError>
    </section>
  );
}

function Sign({ document, app, partner, save }: { document: DocumentId; app: NewApplication; partner: Partner; save: Save }) {
  const signers = app.participants.filter((person) => person.signer);
  const form = useForm({ defaultValues: { person: signers[0]?.id ?? "", typed_name: "" } });
  const { errors, isSubmitting } = form.formState;
  const signer = signers.find((person) => person.id === form.watch("person"));
  const control = app.participants.find((person) => person.control_person);
  const submit = form.handleSubmit(async (values) => {
    try {
      await save([{ kind: "sign", document, person: values.person, typed_name: values.typed_name, covers: coversOf(document, app, partner) }]);
    } catch (error) {
      form.setError("root", { message: messageOf(error) });
    }
  });
  return (
    <form onSubmit={submit} noValidate className="grid gap-3">
      <h2 className="font-semibold">Read and sign the {documentName[document]}</h2>
      <div className="box bg-page! p-3 text-sm">
        {document === "ACCOUNT_AGREEMENT" ? (
          <p>
            {app.legal_name} opens a {partner.product.toLowerCase()} with {partner.name} under agreement version {partner.agreementVersion}.
          </p>
        ) : (
          <>
            <p>I certify that for {app.legal_name}:</p>
            <ul className="ml-5 list-disc">
              {app.participants
                .filter((person) => person.owner)
                .map((person) => (
                  <li key={person.id}>
                    {person.full_name} owns {percent(person.ownership_bps)}
                  </li>
                ))}
              <li>{control?.full_name} runs the business day to day</li>
            </ul>
          </>
        )}
      </div>
      {signers.length > 1 && (
        <label className="text-sm">
          Signer
          <select className="field mt-0.5" {...form.register("person")}>
            {signers.map((person) => (
              <option key={person.id} value={person.id}>
                {person.full_name}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="text-sm">
        Type {signer?.full_name} to sign
        <input className="field mt-0.5" autoComplete="off" aria-invalid={Boolean(errors.typed_name)} {...form.register("typed_name", { required: "Type the name to sign" })} />
        <FieldError>{errors.typed_name?.message}</FieldError>
      </label>
      <FieldError>{errors.root?.message}</FieldError>
      <button className="btn btn-main justify-self-start" disabled={isSubmitting}>
        Sign the {documentName[document]}
      </button>
    </form>
  );
}

function Submit({ save }: { save: Save }) {
  const { busy, error, run } = useAction();
  return (
    <section className="grid gap-2">
      <h2 className="font-semibold">Everything is complete</h2>
      <button className="btn btn-main justify-self-start" disabled={busy !== ""} onClick={() => run("submit", () => save([], true))}>
        Submit application
      </button>
      <FieldError>{error}</FieldError>
    </section>
  );
}

function Summary({ app, partner, change }: { app: NewApplication; partner: Partner; change?: (question: Question) => void }) {
  const owners = app.participants.filter((person) => person.owner);
  const control = app.participants.find((person) => person.control_person);
  const rows: { name: string; value: string; change?: Question }[] = [
    { name: "Business", value: `${app.legal_name}, ${app.tax_id}` },
  ];
  if (app.structure !== "STRUCTURE_UNSPECIFIED") rows.push({ name: "Kind", value: STRUCTURES[app.structure], change: app.entity_type === "CORPORATION" ? "structure" : undefined });
  if (app.address) rows.push({ name: "Address", value: Object.values(app.address).filter(Boolean).join(", "), change: "address" });
  if (owners.length) rows.push({ name: "Owners", value: owners.map((person) => `${person.full_name} ${person.ownership_bps === undefined ? "(share missing)" : percent(person.ownership_bps)}`).join(", "), change: owners.every((person) => person.ownership_bps !== undefined) ? "shares" : undefined });
  if (control) rows.push({ name: "Runs it", value: control.full_name, change: "control" });
  const good = app.participants.filter((person) => checkState(person, app, partner) === "good");
  if (good.length) rows.push({ name: "Checked", value: good.map((person) => person.full_name).join(", ") });
  const open = newItems(app, partner);
  const signed = app.signatures.filter((signature) => !open.some((item) => item.document === signature.document));
  if (signed.length) rows.push({ name: "Signed", value: signed.map((signature) => documentName[signature.document]).join(", ") });
  return (
    <section>
      <h2 className="mb-1 text-sm font-semibold">What we have</h2>
      <dl className="divide-y divide-line border-y border-line text-sm">
        {rows.map((row) => (
          <div key={row.name} className="flex gap-3 py-1.5">
            <dt className="w-18 shrink-0 text-quiet">{row.name}</dt>
            <dd className="min-w-0 flex-1 break-words">{row.value}</dd>
            {change && row.change && (
              <dd>
                <button className="link" aria-label={`Change ${row.name.toLowerCase()}`} onClick={() => change(row.change!)}>
                  Change
                </button>
              </dd>
            )}
          </div>
        ))}
      </dl>
    </section>
  );
}
