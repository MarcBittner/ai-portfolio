import type { Case, CaseResult, Design, Grade, Report, Slot, State, Step, Summary, Version } from "./types";

export const GRADE: Record<Grade, string> = {
  ok_bot: "Resuelta por el bot", ok_human: "Llegó con la persona correcta", needless_transfer: "Transferida de más",
  late: "Transferida tarde", wrong_queue: "Cola equivocada", false_containment: "Contención falsa",
};
export const SLOT: Record<Slot, string> = {
  guia: "Guía", cp_origen: "CP origen", cp_destino: "CP destino", peso: "Peso",
};
export const good = (g: Grade) => g === "ok_bot" || g === "ok_human";
export const pct = (n: number, total: number) => (total ? `${Math.round((100 * n) / total)}%` : "0%");
export const money = (n: number) => `$${Math.round(n).toLocaleString("es-MX")}`;
export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function headline(r: Report, live: string, next: string): { title: string; text: string } {
  const a = r.published, z = r.draft;
  if (r.verdict === "unchanged") return {
    title: "No hay cambios por publicar",
    text: `El borrador es igual a ${live}. Edita el diseño o agrega conversaciones para encontrar la siguiente mejora.`,
  };
  const moved = z.contained - a.contained, fake = z.false_containment - a.false_containment;
  const board = moved === 0 ? `La contención del tablero no cambia: ${pct(z.contained, z.total)}.`
    : `El tablero dirá que la contención ${moved > 0 ? "sube" : "baja"} de ${pct(a.contained, a.total)} a ${pct(z.contained, z.total)}.`;
  const truth = fake > 0
    ? `De los clientes que el bot retiene, ${plural(fake, "más se va", "más se van")} sin solución.`
    : fake < 0 ? `Y ${plural(-fake, "cliente menos se va", "clientes menos se van")} sin solución.`
      : `La contención falsa se queda en ${z.false_containment}.`;
  const rules = r.checks.filter((c) => c.state === "block").length;
  return {
    title: r.verdict === "ready" ? `${next} se puede publicar` : `No publiques ${next}: ${plural(rules, "regla lo impide", "reglas lo impiden")}`,
    text: `${board} ${truth}`,
  };
}

/** What to press now. The change that hurts most comes first, then one that breaks a rule without breaking a case. */
export function nextStep(r: Report): { text: string; key: string; label: string } {
  const rules = r.checks.filter((c) => c.state === "block");
  if (r.verdict === "unchanged") return { text: "", key: "", label: "" };
  if (r.verdict === "ready") return { text: `Cumple las ${r.checks.length} reglas. Escribe la nota y publica.`, key: "", label: "" };
  const bad = [...r.changes].sort((a, b) => b.breaks.length - a.breaks.length);
  const c = bad.find((x) => x.breaks.length > x.fixes.length) ?? bad.find((x) => x.advice.startsWith("Corrige"));
  if (c) return { text: `Empieza por «${c.label}». ${c.advice}`, key: c.key, label: c.label };
  return { text: `Falta resolver: ${rules.map((x) => x.label.toLowerCase()).join(", ")}. Mira el detalle en las reglas.`, key: "", label: "" };
}

/** The four parts of a bar. Dashboard containment is the first two together. */
export function parts(s: Summary) {
  const wrong = (s.grades.needless_transfer ?? 0) + (s.grades.late ?? 0) + (s.grades.wrong_queue ?? 0);
  return [
    { key: "resolved", label: "Resueltas por el bot", n: s.resolved },
    { key: "fake", label: "Contención falsa", n: s.false_containment },
    { key: "human", label: "Bien transferidas", n: s.grades.ok_human ?? 0 },
    { key: "wrong", label: "Mal transferidas", n: wrong },
  ];
}

/** The conversation worth reading first: critical and worse, then worse, then better, then still failing. */
export function firstToRead(r: Report, cases: Case[]): string {
  const critical = new Set(cases.filter((c) => c.critical).map((c) => c.id));
  const rank = (c: CaseResult) =>
    (c.status === "worse" ? 8 : c.status === "better" ? 6 : 0) + (critical.has(c.id) ? 4 : 0) * (good(c.draft.grade) ? 0 : 1)
    + (good(c.draft.grade) ? 0 : 1);
  return [...r.cases].sort((a, b) => rank(b) - rank(a))[0]?.id ?? "";
}

export function nextVersion(versions: Version[]): string {
  return `v${Math.max(0, ...versions.map((v) => Number(v.name.slice(1)) || 0)) + 1}`;
}

/** Restores an old design at once. The version that failed becomes the draft, unless a draft is already under way. */
export function rollback(s: State, v: Version, at: string): State {
  const untouched = JSON.stringify(s.draft) === JSON.stringify(s.published);
  const name = nextVersion(s.versions);
  return {
    ...s, published: v.design, draft: untouched ? s.published : s.draft, live: name,
    versions: [...s.versions, { ...v, name, at, note: `Regreso a ${v.name}` }],
  };
}

/** A tried conversation in the import format. Replies to a data question become data, the rest is what the customer says. */
export function asCaseText(title: string, steps: Step[], topic: string, outcome: "bot" | "human", queue: string,
  limit: number, critical: boolean): string {
  const clean = (t: string) => t.replace(/\s+/g, " ").trim();
  const lines = [`# ${clean(title)}`];
  const data: string[] = [];
  steps.forEach((s, i) => {
    const before = steps[i - 1];
    const asked = before && (before.kind === "ask_slot" || before.kind === "slot_retry") ? before.slot : "";
    const label = asked && { guia: "Guía", cp_origen: "CP origen", cp_destino: "CP destino", peso: "Peso" }[asked];
    if (label && /\d/.test(s.user)) data.push(`${label}: ${clean(s.user)}`);
    else lines.push(`Cliente: ${clean(s.user)}`);
  });
  lines.push(...data, `Esperado: ${topic} / ${outcome === "bot" ? "bot" : "persona"}`);
  if (outcome === "human") lines.push(...(queue ? [`Cola: ${queue}`] : []), `Límite: ${limit}`);
  if (critical) lines.push("Crítico: sí");
  return lines.join("\n");
}

export function topicName(d: Design, id: string): string {
  return id === "otro" ? "Fuera de alcance" : d.intents.find((i) => i.id === id)?.name ?? `${id} (ya no existe)`;
}

export function slug(name: string, taken: string[]): string {
  const base = name.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_")
    .replace(/^[^a-z]+|_+$/g, "").slice(0, 34) || "tema";
  const root = base.length < 2 ? `${base}_tema` : base;
  let id = root, n = 2;
  while (taken.includes(id) || id === "otro") id = `${root}_${n++}`;
  return id;
}

export function readState(raw: string | null): State | null {
  try {
    const s = JSON.parse(raw ?? "") as State;
    return s.published.intents && s.draft.intents && Array.isArray(s.cases) && Array.isArray(s.versions) && s.live && s.settings
      ? s : null;
  } catch {
    return null;
  }
}
