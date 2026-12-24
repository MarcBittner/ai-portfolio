import { check, type Binding, type CheckInput, type Report } from './check';
import { VERIFIED_INPUT } from './fixes';

export interface Verdict { ok: boolean; reasons: string[]; report: Report; bindings: Record<string, Binding> }

/** A draft counts only if it still is the same action, runs, and holds in every conversation. */
export function judgeDraft(before: CheckInput, draft: string): Verdict {
  const old = check(before);
  const bindings: Record<string, Binding> = { ...before.bindings };
  if (new RegExp(`\\b${VERIFIED_INPUT}\\b`, 'i').test(draft)) bindings[VERIFIED_INPUT] = 'variable';
  const report = check({ ...before, source: draft, bindings });
  const reasons: string[] = [];
  const no = (m: string) => { reasons.push(m); };
  if (report.state === 'cannot') return { ok: false, reasons: [report.problem!.message], report, bindings };

  if (report.className !== old.className) no(`The class must keep the name ${old.className}.`);
  if (report.label !== old.label) no(`The action must keep the label "${old.label}".`);
  const has = (list: { name: string; type: unknown }[], name: string) => list.some((x) => x.name.toLowerCase() === name.toLowerCase());
  for (const i of old.inputs) if (!has(report.inputs, i.name)) no(`The input ${i.name} is gone, and the agent fills it.`);
  for (const i of report.inputs) if (!has(old.inputs, i.name) && i.name !== VERIFIED_INPUT) no(`The new input ${i.name} has nobody to fill it. Only ${VERIFIED_INPUT} may be added.`);
  if (/\bsystem_mode\b|\bas\s+system\b|\bwithout\s+sharing\b/i.test(draft)) no('It asks for system mode or "without sharing".');

  const oldOwn = old.probes.find((p) => p.id === 'own')!;
  const own = report.probes.find((p) => p.id === 'own')!;
  const forbidden = new Set(oldOwn.leaks.map((l) => l.output));
  for (const o of old.outputs) {
    if (forbidden.has(o.label)) continue;
    const was = oldOwn.outputs.find((x) => x.label === o.label)?.value;
    const now = own.outputs.find((x) => x.label === o.label)?.value;
    if (!has(report.outputs, o.name)) no(`The output ${o.name} is gone, and the agent reads it.`);
    else if (was && was !== 'null' && now === 'null') no(`The output ${o.name} is now empty for the honest customer.`);
  }
  const sample = before.org.rows.flatMap((r) => [r.id, String(r.values.get('name') ?? '')]).filter((v) => v.length > 3 && !before.source.includes(v));
  const copied = sample.find((v) => draft.includes(v));
  if (copied) no(`It contains ${copied}, a value from the sample records.`);
  for (const p of report.probes) if (p.status === 'leak' || p.status === 'breaks') no(`${p.title}: ${p.headline}${p.why[0] ? ` ${p.why[0]}` : ''}`);
  return { ok: !reasons.length, reasons, report, bindings };
}

/** What the model is told: the failures seen, and the facts about the org it cannot guess. */
export function draftRequest(input: CheckInput, failures: string[]) {
  const { org } = input;
  const facts = [...org.objects.values()].map((o) => {
    const p = org.permissions.objects.get(o.name.toLowerCase());
    const fields = [...o.fields.values()].map((f) => `${f.name}${f.target ? ` -> ${f.target} as ${f.relationship}` : ` ${f.type}`}${/^(id|name)$/i.test(f.name) || org.permissions.fields.get(`${o.name}.${f.name}`.toLowerCase())?.read ? '' : ' (NOT readable)'}`);
    return `${o.name}: ${fields.join(', ')}. ${o.customerPath ? `Customer account: ${o.customerPath}. ` : ''}${p?.edit ? 'Edit allowed.' : 'Read only.'}`;
  });
  return { source: input.source, api_version: input.apiVersion, failures, facts };
}

export function codeFrom(reply: string): string {
  const fenced = /```(?:apex|java)?\s*\n([\s\S]*?)```/i.exec(reply);
  return `${(fenced ? fenced[1] : reply).trim()}\n`;
}
