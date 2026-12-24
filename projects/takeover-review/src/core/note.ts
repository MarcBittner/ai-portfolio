import type { Finding, Result } from "./types.ts";

const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;
export const headline = (r: Result): string => {
  const label = r.owner?.label;
  const { reached, tried, unchecked } = r.counts;
  if (!r.owner) return "Nothing could be tried: no table was found that a customer owns.";
  if (!tried) return `Nothing could be tried. ${unchecked} ways could not be checked.`;
  const found = reached ? `${label} A reached ${label} B's data in ${plural(reached, "place")}.` : `${label} A reached no row of ${label} B.`;
  return `${found} ${plural(tried, "way was", "ways were")} tried, ${unchecked} could not be checked.`;
};

/** A fix counts only if the other customer's rows stay away and the own rows are still there. */
export function judgeFix(finding: Finding, before: Result, after: Result): { fixed: boolean; text: string } {
  const label = before.owner?.label ?? "Customer";
  const refused = after.failures.find((f) => f.file === "your fix");
  if (refused) return { fixed: false, text: `Not fixed. Postgres refused line ${refused.line}: ${refused.message}` };
  if (after.stopped) return { fixed: false, text: `Not fixed. The review stopped: ${after.stopped.reason}` };
  if (finding.kind === "query") {
    const queries = after.queries.filter((q) => q.file === finding.object);
    const open = queries.find((q) => q.state === "reached") ?? queries.find((q) => q.state !== "apart");
    if (!queries.length) return { fixed: false, text: "Not proven. No query is left in this file." };
    if (open?.state === "reached") return { fixed: false, text: `Still reached. A row of ${label} B came back again.` };
    return open ? { fixed: false, text: `Not proven. ${open.reason}` } : { fixed: true, text: `Kept apart. With ${label} B's id no row comes back. ${label} A still gets its own.` };
  }
  const cells = (r: Result) => r.objects.find((o) => o.kind === finding.kind && o.name === finding.object)?.cells ?? {};
  const [was, now] = [cells(before), cells(after)];
  const reached = Object.values(now).find((cell) => cell.state === "reached");
  if (reached) {
    const through = after.findings.find((f) => f.ways.includes(`through ${finding.kind} ${finding.object}`));
    return { fixed: false, text: `Still reached. A row of ${label} B came back or changed again${through ? `, now because of ${through.kind} ${through.object}. Fix that one first` : ""}.` };
  }
  for (const [key, cell] of Object.entries(was)) {
    const own = now[key]?.own;
    if (cell.own?.seen && (own?.seen ?? 0) < cell.own.seen) {
      const what = key.endsWith("read") ? `It saw ${cell.own.seen} of ${cell.own.of} before and sees ${own?.seen ?? 0} of ${cell.own.of} now.` : `It can no longer ${key.split(".")[1]} its own row.`;
      return { fixed: false, text: `Not a fix. ${label} A lost its own rows. ${what}` };
    }
  }
  const own = now["member.read"]?.own;
  const word = finding.object.replace(/^.*\./, "").replaceAll("_", " ");
  return { fixed: true, text: `Kept apart. ${own ? `${label} A still sees its own ${own.seen} of ${own.of} ${word}.` : ""}`.trim() };
}

/** What was fixed during the review comes first, then the suggestions for what is left. */
export const fixesSql = (r: Result): string =>
  [r.options.fix.trim() && `${r.options.fix.trim()}\n`, ...r.findings.filter((f) => f.fix?.kind === "sql").map((f) => `-- ${f.kind} ${f.object}: ${f.cause}\n${f.fix!.text}\n`)].filter(Boolean).join("\n");

export function writeNote(r: Result, fixed: string[] = []): string {
  const label = r.owner?.label ?? "Customer";
  const row = (f: Finding): string => {
    const filled = Object.entries(f.row).filter(([, v]) => v);
    const readable = filled.filter(([, v]) => !/^[0-9a-f]{8}-[0-9a-f-]{27}$/.test(v!));
    return (readable.some(([, v]) => v!.includes(`${label} B`)) ? readable : filled).slice(0, 4).map(([k, v]) => `${k} "${v}"`).join(", ");
  };
  const did = (f: Finding): string => (/read$/.test(f.ways[0]!) ? "were given" : /add$/.test(f.ways[0]!) ? "added" : "changed or deleted");
  const findings = r.findings.map((f, i) => [
    `${i + 1}. **${f.sees}**`,
    `   Proof: as ${/^anon/.test(f.ways[0]!) ? "a visitor who is not signed in" : `a member of ${label} A`} we ${did(f)} this row of ${label} B: ${row(f)}.`,
    `   Where: ${f.kind === "query" ? "" : `${f.kind} \`${f.object}\`, `}\`${f.place ? `${f.place.file}\` line ${f.place.line}` : `${f.object}\``}. ${f.cause}`,
    `   Fix: ${f.fix ? `${plural(f.fix.lines, "line")}, in the attached files` : "needs a decision by hand"}.${f.needsDirect ? " Counts because browsers reach the database directly." : ""}`,
  ].join("\n"));
  const unchecked = [
    ...r.failures.map((f) => `Statement that did not load: ${f.file} line ${f.line}: ${f.message}`),
    ...r.objects.flatMap((o) => {
      const open = Object.entries(o.cells).filter(([, cell]) => cell.state === "unchecked");
      return open.length ? [`${o.kind} \`${o.name}\` (${open.length === Object.keys(o.cells).length ? "all ways" : open.map(([key]) => key.replace(".", " ")).join(", ")}): ${open[0]![1].reason}`] : [];
    }),
    ...r.queries.filter((q) => q.state === "unchecked" || q.state === "unread").map((q) => `Query in \`${q.file}\` line ${q.line}: ${q.reason}`),
  ];
  const { files, packages, exports, tables, lines } = r.unreached;
  const go = [
    files.length && `${plural(files.length, "file")} with ${plural(lines, "line")} that no page or route reaches: ${folders(files.map((f) => f.file))}`,
    packages.length && `${plural(packages.length, "package")} that no file imports: ${packages.map((p) => p.name).join(", ")}`,
    exports.length && `${plural(exports.length, "export")} that no other file uses: ${exports.map((e) => `${e.name} (${e.file})`).join(", ")}`,
    tables.length && `${plural(tables.length, "table")} that no code names: ${tables.map((t) => t.name).join(", ")}`,
  ].filter(Boolean);
  return [
    `# Risk note: ${r.app}`, headline(r),
    `We loaded the app's own ${plural(r.migrations.length, "migration")} into an empty Postgres, made two invented customers, signed in as a member of the first and tried to reach the rows of the second.`,
    r.stopped && `**The review is not complete.** It stopped at "${r.stopped.stage}": ${r.stopped.reason}`,
    "## What can hurt you, worst first", findings.join("\n\n") || "Nothing was reached with what was tried.",
    fixed.length && "## Fixed during this review", fixed.map((line) => `- ${line}`).join("\n"),
    "## What can go", go.map((line) => `- ${line}`).join("\n") || "Nothing was found that nothing uses.",
    "## What was not checked", unchecked.map((line) => `- ${line}`).join("\n") || "Everything that was found was tried.",
    "## How to read this",
    `${r.direct ? "We assumed that browsers reach the database directly, with the wide table grants that hosted Postgres products gave by default until 2026." : "We assumed that only the server reaches the database, so policies were not tried."} Every item under "What can hurt you" happened in that database. "What can go" comes from reading the code. The note says what was tried. It does not say that the rest is safe.`,
  ].filter(Boolean).join("\n\n") + "\n";
}

const folders = (files: string[]): string => {
  const groups = Map.groupBy(files, (file) => file.replace(/[^/]*$/, "") || file);
  return [...groups].map(([folder, list]) => `\`${list.length > 1 ? folder : list[0]}\``).join(", ");
};
