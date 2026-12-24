import { zodResolver } from "@hookform/resolvers/zod";
import { useState, type ReactNode } from "react";
import { useFieldArray, useForm, useWatch, type FieldError, type UseFormRegisterReturn } from "react-hook-form";
import { z } from "zod";
import { parseCapTable, toCapTable } from "../shared/captable";
import { FIELD_LABEL, sameName, type Conflict, type Edit } from "../shared/edits";
import {
  blankPerson, BUSINESS_TYPES, businessSchema, KIND_LABEL, KINDS, nameOf, partyById, personSchema,
  type Application, type Business, type Kind, type State,
} from "../shared/model";
import { showBps } from "../shared/ownership";
import type { Partner } from "../shared/partners";
import { ApiError } from "./api";
import { ConflictBox, Panel, Preview, Problem, refusal } from "./parts";

interface FormProps {
  state: State;
  partner: Partner;
  onSave: (edit: Edit) => Promise<State>;
  onClose: () => void;
}

/** Saving, with the two ways it can be refused: a wrong value, or a colleague who was faster. */
function useSave(onSave: FormProps["onSave"], onClose: () => void) {
  const [problem, setProblem] = useState("");
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [busy, setBusy] = useState(false);
  const save = async (edit: Edit) => {
    setProblem("");
    setConflicts([]);
    setBusy(true);
    try {
      await onSave(edit);
      onClose();
    } catch (e) {
      if (!(e instanceof ApiError)) throw e;
      if (e.problem.conflicts?.length) setConflicts(e.problem.conflicts);
      else setProblem(e.problem.message);
    } finally {
      setBusy(false);
    }
  };
  return { save, busy, problem, setProblem, conflicts, setConflicts };
}

function Field({ label, error, reg, type = "text", hint, children }: { label: string; error?: FieldError; reg: UseFormRegisterReturn; type?: string; hint?: string; children?: ReactNode }) {
  const id = `f-${reg.name.replace(/\W/g, "-")}`;
  const more = { id, "aria-invalid": !!error, "aria-describedby": error || hint ? `${id}-note` : undefined, className: "field" };
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-semibold">{label}</label>
      {children ? <select {...reg} {...more}>{children}</select> : <input type={type} autoComplete="off" {...reg} {...more} />}
      {(error || hint) && <p id={`${id}-note`} className={`mt-1 text-xs ${error ? "text-bad" : "text-quiet"}`}>{error?.message ?? hint}</p>}
    </div>
  );
}

const Buttons = ({ busy, disabled }: { busy: boolean; disabled: boolean }) => (
  <button type="submit" className="btn btn-main" disabled={busy || disabled}>{busy ? "Saving" : "Save change"}</button>
);

type Values = Record<string, unknown>;
const changedOnly = (now: Values, base: Values) => Object.fromEntries(Object.entries(now).filter(([k, v]) => v !== base[k]));
const pick = (from: Values, like: Values) => Object.fromEntries(Object.keys(like).map((k) => [k, from[k]]));

export function BusinessForm({ state, partner, onSave, onClose }: FormProps) {
  const [base, setBase] = useState<Business>(state.app.business);
  const form = useForm({ resolver: zodResolver(businessSchema), defaultValues: base, mode: "onChange" });
  const { errors } = form.formState;
  const now = businessSchema.safeParse(useWatch({ control: form.control }));
  const editOf = (v: Business, from: Business): Edit => {
    const set = changedOnly(v, from);
    return { kind: "business", set, was: pick(from, set) };
  };
  const { save, busy, problem, setProblem, conflicts, setConflicts } = useSave(onSave, onClose);
  const changed = now.success && Object.keys(changedOnly(now.data, base)).length > 0;
  const wanted = changed ? editOf(now.data, state.app.business) : null;
  return (
    <Panel title="Business details" hint="These facts are on the register check and on every signed document." onClose={onClose}>
      <form className="space-y-4" onChange={() => setProblem("")} onSubmit={form.handleSubmit((v) => save(editOf(v, base)))} noValidate>
        <Field label={FIELD_LABEL.legalName} reg={form.register("legalName")} error={errors.legalName} />
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={FIELD_LABEL.type} reg={form.register("type")} error={errors.type}>{BUSINESS_TYPES.map((t) => <option key={t}>{t}</option>)}</Field>
          <Field label={FIELD_LABEL.ein} reg={form.register("ein")} error={errors.ein} />
          <Field label={FIELD_LABEL.state} reg={form.register("state")} error={errors.state} />
        </div>
        <Preview state={state} partner={partner} edit={wanted} waiting="Change a field to see who would have to sign or be checked again." />
        {problem && <Problem>{problem}</Problem>}
        {conflicts.length > 0 && (
          <ConflictBox
            conflicts={conflicts}
            onMine={() => { const from = { ...base, ...pick(state.app.business, Object.fromEntries(conflicts.map((c) => [c.field, 0]))) }; setBase(from); void form.handleSubmit((v) => save(editOf(v, from)))(); }}
            onTheirs={() => { for (const c of conflicts) form.setValue(c.field as keyof Business, state.app.business[c.field as keyof Business]); setBase({ ...base, ...pick(state.app.business, Object.fromEntries(conflicts.map((c) => [c.field, 0]))) }); setConflicts([]); }}
          />
        )}
        <Buttons busy={busy} disabled={!changed || refusal(state, wanted) !== ""} />
      </form>
    </Panel>
  );
}

const personForm = personSchema.extend({ signer: z.boolean(), control: z.boolean() });
type PersonValues = z.infer<typeof personForm>;
const personValues = (app: Application, id: string): PersonValues => {
  const { name, dob, tax4, address, email, title } = partyById(app, id) ?? blankPerson;
  return { name, dob, tax4, address, email, title, signer: app.signers.includes(id), control: app.controlPerson === id };
};

export function PersonForm({ id, state, partner, onSave, onClose }: FormProps & { id: string }) {
  const [base, setBase] = useState({ values: personValues(state.app, id), control: state.app.controlPerson });
  const form = useForm({ resolver: zodResolver(personForm), defaultValues: base.values, mode: "onChange" });
  const { errors } = form.formState;
  const now = personForm.safeParse(useWatch({ control: form.control }));
  const editOf = (v: PersonValues, from: typeof base): Edit => {
    const set = changedOnly(v, from.values);
    return { kind: "person", id, set, was: { ...pick(from.values, set), ...("control" in set ? { control: from.control } : {}) } };
  };
  const { save, busy, problem, setProblem, conflicts, setConflicts } = useSave(onSave, onClose);
  const live = { values: personValues(state.app, id), control: state.app.controlPerson };
  const changed = now.success && Object.keys(changedOnly(now.data, base.values)).length > 0;
  const rebased = () => ({
    values: { ...base.values, ...pick(live.values, Object.fromEntries(conflicts.map((c) => [c.field, 0]))) } as PersonValues,
    control: conflicts.some((c) => c.field === "control") ? live.control : base.control,
  });
  const wanted = changed ? editOf(now.data, live) : null;
  return (
    <Panel title={id === "new" ? "Add a person" : base.values.name} hint="Details are asked only of people who must be checked." onClose={onClose}>
      <form className="space-y-4" onChange={() => setProblem("")} onSubmit={form.handleSubmit((v) => save(editOf(v, base)))} noValidate>
        <Field label={FIELD_LABEL.name} reg={form.register("name")} error={errors.name} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={FIELD_LABEL.dob} type="date" reg={form.register("dob")} error={errors.dob} />
          <Field label={FIELD_LABEL.tax4} reg={form.register("tax4")} error={errors.tax4} hint="Test numbers: 9001 answers late, 9002 does not match, any other passes." />
        </div>
        <Field label={FIELD_LABEL.address} reg={form.register("address")} error={errors.address} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={FIELD_LABEL.email} type="email" reg={form.register("email")} error={errors.email} />
          <Field label={FIELD_LABEL.title} reg={form.register("title")} error={errors.title} />
        </div>
        <fieldset className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
          <legend className="mb-1 font-semibold">Roles</legend>
          <label className="flex min-h-8 items-center gap-2"><input type="checkbox" className="size-4" {...form.register("signer")} /> Authorized signer</label>
          <label className="flex min-h-8 items-center gap-2"><input type="checkbox" className="size-4" {...form.register("control")} /> Control person</label>
        </fieldset>
        <Preview state={state} partner={partner} edit={wanted} waiting="Change a field to see what would have to be redone." />
        {problem && <Problem>{problem}</Problem>}
        {conflicts.length > 0 && (
          <ConflictBox
            conflicts={conflicts}
            onMine={() => { const from = rebased(); setBase(from); void form.handleSubmit((v) => save(editOf(v, from)))(); }}
            onTheirs={() => { for (const c of conflicts) form.setValue(c.field as keyof PersonValues, live.values[c.field as keyof PersonValues]); setBase(rebased()); setConflicts([]); }}
          />
        )}
        <Buttons busy={busy} disabled={!changed || refusal(state, wanted) !== ""} />
      </form>
    </Panel>
  );
}

const percentToBps = (v: string) => Math.round(Number(v) * 100);
const ownersForm = z.object({
  rows: z.array(z.object({
    owner: z.string().min(1, "Choose an owner"),
    name: z.string().max(120),
    percent: z.string().trim().regex(/^\d{1,3}(\.\d{1,2})?$/, "A number, at most two decimals"),
  }).refine((r) => !r.owner.startsWith("new:") || r.name.trim(), { path: ["name"], message: "Type the name" })),
  spread: z.boolean(),
});
type OwnersValues = z.infer<typeof ownersForm>;
const ownerValues = (app: Application, of: string): OwnersValues => ({
  rows: app.holdings.filter((h) => h.of === of).map((h) => ({ owner: h.owner, name: "", percent: String(h.bps / 100) })),
  spread: app.spread[of] !== undefined,
});

export function OwnersForm({ of, state, partner, onSave, onClose }: FormProps & { of: string }) {
  const { app } = state;
  const trust = partyById(app, of)?.kind === "trust";
  const word = trust ? "trustee" : "owner";
  const heldNow = app.holdings.filter((h) => h.of === of);
  const [was, setWas] = useState(heldNow);
  const form = useForm({ resolver: zodResolver(ownersForm), defaultValues: ownerValues(app, of), mode: "onChange" });
  const rows = useFieldArray({ control: form.control, name: "rows" });
  const values = useWatch({ control: form.control }) as OwnersValues;
  const now = ownersForm.safeParse(values);
  const { errors, isDirty } = form.formState;
  const editOf = (v: OwnersValues, seen: typeof was): Edit => ({
    kind: "holdings", of, spread: v.spread, was: seen,
    rows: v.rows.map((r) => {
      const share = { bps: percentToBps(r.percent) };
      return r.owner.startsWith("new:") ? { name: r.name, kind: r.owner.slice(4) as Kind, ...share } : { owner: r.owner, ...share };
    }),
  });
  const { save, busy, problem, setProblem, conflicts, setConflicts } = useSave(onSave, onClose);
  const rest = 10_000 - (values.rows ?? []).reduce((sum, r) => sum + (percentToBps(r.percent) || 0), 0);
  const wanted = now.success && isDirty ? editOf(now.data, heldNow) : null;
  return (
    <Panel title={`${trust ? "Trustees" : "Owners"} of ${nameOf(app, of)}`} hint={trust ? "Each trustee counts as holding everything the trust holds." : "Name people and companies. The shares may add up to less than 100%."} onClose={onClose}>
      <form className="space-y-4" onChange={() => setProblem("")} onSubmit={form.handleSubmit((v) => save(editOf(v, was)))} noValidate>
        <ul className="space-y-3">
          {rows.fields.map((f, i) => (
            <li key={f.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-2 border-b border-line pb-3 sm:grid-cols-[minmax(0,1fr)_7rem_auto]">
              <div className="col-span-2 min-w-0 space-y-2 sm:col-span-1">
                <Field label={`${word === "owner" ? "Owner" : "Trustee"} ${i + 1}`} reg={form.register(`rows.${i}.owner`)} error={errors.rows?.[i]?.owner}>
                  <option value="">Choose</option>
                  {app.parties.filter((p) => p.id !== of).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                  {KINDS.map((k) => <option key={k} value={`new:${k}`}>New: {KIND_LABEL[k].toLowerCase()}</option>)}
                </Field>
                {values.rows?.[i]?.owner?.startsWith("new:") && <Field label="Name" reg={form.register(`rows.${i}.name`)} error={errors.rows?.[i]?.name} />}
              </div>
              {!trust && <Field label="Share, %" reg={form.register(`rows.${i}.percent`)} error={errors.rows?.[i]?.percent} />}
              <button type="button" className="btn" aria-label={`Remove ${word} ${i + 1}`} onClick={() => rows.remove(i)}>Remove</button>
            </li>
          ))}
        </ul>
        <button type="button" className="btn" onClick={() => rows.append({ owner: "", name: "", percent: trust ? "100" : "" })}>Add {word}</button>
        {!trust && rest > 0 && (
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-0.5 size-4 shrink-0" {...form.register("spread")} />
            <span>The other {showBps(rest)} is spread among small holders. Nobody in it reaches {showBps(partner.thresholdBps)} of the business.</span>
          </label>
        )}
        <Preview state={state} partner={partner} edit={wanted} waiting={now.success ? "Change a line to see who would have to be checked or sign." : "Finish the open line to see what it would mean."} />
        {problem && <Problem>{problem}</Problem>}
        {conflicts.length > 0 && (
          <ConflictBox
            conflicts={conflicts}
            onMine={() => { setWas(heldNow); void form.handleSubmit((v) => save(editOf(v, heldNow)))(); }}
            onTheirs={() => { setWas(heldNow); form.reset(ownerValues(app, of)); setConflicts([]); }}
          />
        )}
        <Buttons busy={busy} disabled={!isDirty || refusal(state, wanted) !== ""} />
      </form>
    </Panel>
  );
}

export function PasteForm({ state, partner, onSave, onClose }: FormProps) {
  const { app } = state;
  const current = () => toCapTable(app, (n) => nameOf(app, n));
  const [start, setStart] = useState(current);
  const [text, setText] = useState(start);
  const [was, setWas] = useState(app.holdings);
  const read = parseCapTable(text, app);
  const fresh = [...new Map(read.rows.filter((r) => !app.parties.some((p) => sameName(p.name, r.owner))).map((r) => [r.owner.toLowerCase(), r])).values()];
  const { save, busy, problem, setProblem, conflicts, setConflicts } = useSave(onSave, onClose);
  const editOf = (seen: typeof was): Edit => ({ kind: "captable", rows: read.rows, was: seen });
  const wanted = text !== start && !read.errors.length ? editOf(app.holdings) : null;
  return (
    <Panel title="Paste a cap table" hint="One line per holding: owner, owns part of, percent, kind. Commas or tabs." onClose={onClose}>
      <form className="space-y-4" onChange={() => setProblem("")} onSubmit={(e) => { e.preventDefault(); void save(editOf(was)); }}>
        <div>
          <label htmlFor="captable" className="mb-1 block text-sm font-semibold">Cap table</label>
          <textarea id="captable" rows={10} spellCheck={false} className="field font-mono" value={text} onChange={(e) => setText(e.target.value)} />
          <p className="mt-1 text-xs text-quiet">It replaces the whole ownership table. The business is "{app.business.legalName}". Names already here keep their details, checks and signatures. The kind is optional: {KINDS.join(", ")}.</p>
          {fresh.length > 0 && <p className="mt-1 text-sm break-words"><b>New names:</b> {fresh.map((r) => `${r.owner} (${r.kind})`).join(", ")}</p>}
        </div>
        {read.errors.length > 0 && <Problem>{read.errors.slice(0, 5).map((e) => <span key={e} className="block">{e}</span>)}</Problem>}
        <Preview state={state} partner={partner} edit={wanted} waiting={read.errors.length ? "Correct the lines above first." : "Change the table to see what it would mean."} />
        {problem && <Problem>{problem}</Problem>}
        {conflicts.length > 0 && (
          <ConflictBox conflicts={conflicts} onMine={() => { setWas(app.holdings); void save(editOf(app.holdings)); }} onTheirs={() => { setWas(app.holdings); setStart(current()); setText(current()); setConflicts([]); }} />
        )}
        <Buttons busy={busy} disabled={!wanted || refusal(state, wanted) !== ""} />
      </form>
    </Panel>
  );
}
