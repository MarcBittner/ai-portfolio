import type { Package } from "./package";
import { kindLabel } from "./package";
import { notCompared, type Input, type Result, type Settings } from "./rehearse";
import { changeText, headline, namesOf, summary } from "./words";

export type Step = { id: string; title: string; lines: string[]; command?: string };
export const fileName = (p: Package) => `${p.uniqueName}_${p.version.replace(/\./g, "_")}${p.managed ? "_managed" : ""}.zip`;

const nextVersion = (v: string) => { const p = v.split(".").map(Number); while (p.length < 4) p.push(0); p[2] += 1; p[3] = 0; return p.join("."); };

/** What has to happen, in order. Empty while the import fails or a finding is still open. */
export function plan(input: Input, result: Result): Step[] {
  const { release, installed } = input, names = namesOf(release, installed, input.snapshot);
  if (result.outcome === "fails" || result.outcome === "unsafe") return [];
  const of = (status: string) => result.findings.filter((f) => f.status === status);
  if (result.outcome === "rebuild") {
    const version = nextVersion(release.version);
    return [
      { id: "dev", title: "Add production's own changes in Dev", lines: of("rebuild").map((f) => {
        const what = f.kind === "clash"
          ? `keep production's meaning of ${f.ifReleaseWins.map((c) => `${c.fact.split("|")[1]} (${c.before})`).join(", ")} and give ${f.ifReleaseWins.map((c) => `"${c.after}"`).join(", ")} a new value`
          : f.ifReleaseWins.map((c) => changeText(c, names)).join("; ");
        return `${f.component.name} (${kindLabel(f.component.kind).toLowerCase()}): ${what}`;
      }) },
      { id: "export", title: `Raise the version to ${version} and export as managed`, lines: ["Import it into Test first, then come back."],
        command: `pac solution online-version --solution-name ${release.uniqueName} --solution-version ${version}\npac solution export --name ${release.uniqueName} --managed --path ${release.uniqueName}_${version.replace(/\./g, "_")}_managed.zip` },
      { id: "reload", title: "Open the new package here and rehearse again", lines: ["The decisions you made are kept. What the new package contains counts as settled."] },
    ];
  }
  const staged = input.action === "stage" && !!installed;
  const steps: Step[] = [
    { id: "backup", title: "Back up production", lines: ["Removing an unmanaged layer cannot be undone."], command: `pac admin backup --environment <production URL> --label "before ${release.uniqueName} ${release.version}"` },
  ];
  const flags = [staged ? "--import-as-holding" : installed && input.action === "upgrade" ? "--stage-and-upgrade" : "", input.overwrite ? "--force-overwrite" : "", "--activate-plugins", "--async", "--settings-file deployment-settings.json"].filter(Boolean);
  const importStep: Step = { id: "import", title: staged ? "Stage the new version next to the old one" : "Import the release", lines: [], command: `pac solution import --path ${fileName(release)} ${flags.join(" ")}` };
  const layers = of("planned").filter((f) => ["hidden", "clash", "options"].includes(f.kind) && input.decisions[f.key] === "release" && !(input.overwrite && f.component.kind !== "form"));
  const layerStep: Step = { id: "layers", title: "Remove active customizations", lines: layers.map((f) => `${f.component.name} (${kindLabel(f.component.kind).toLowerCase()}): ${f.lost.length ? `drops ${summary(f.lost, names).join(", ")}` : "nothing is lost"}`) };
  if (layers.length) layerStep.lines.unshift("In Power Apps: Solutions, open the component's menu, See solution layers, pick the unmanaged layer, Remove active customizations.");
  // With a one-step upgrade a layer can hold on to a column that the import wants to delete, so it goes first.
  const deletes = result.findings.some((f) => f.kind === "delete");
  if (!staged && layers.length && deletes) steps.push(layerStep, importStep);
  else steps.push(importStep, ...(layers.length ? [layerStep] : []));
  if (staged) {
    const copy = result.findings.filter((f) => f.kind === "delete" && f.status === "planned");
    if (copy.length) steps.push({ id: "copy", title: "Copy the data while both versions are installed", lines: copy.map((f) => `${f.component.kind === "table" ? f.component.table : `${f.component.table}.${f.component.text}`}: ${f.rows === undefined ? "count unknown, count it first" : `${f.rows} rows`}. Count the target rows before you go on.`) });
    steps.push({ id: "apply", title: copy.length ? "Apply the upgrade, which deletes the old columns" : "Apply the upgrade", lines: [], command: `pac solution upgrade --solution-name ${release.uniqueName} --async` });
  }
  const check = result.findings.filter((f) => ["hidden", "clash", "privileges", "above"].includes(f.kind)).map((f) => `${f.component.name}: ${headline(f).toLowerCase()}`);
  const touched = [...release.components.values()].filter((c) => !["column", "variable", "connection", "table"].includes(c.kind) && JSON.stringify(installed?.components.get(c.key)?.facts) !== JSON.stringify(c.facts));
  steps.push({ id: "check", title: "Check in production, signed in as a user with the role", lines: touched.length ? touched.map((c) => `${c.name} (${kindLabel(c.kind).toLowerCase()}) looks as it did in Test`) : check.length ? check : ["Open the app once with each security role in the solution."] });
  return steps;
}

export function settingsFile(release: Package, current: Settings | null, values: Record<string, string>): Settings {
  const of = (kind: string) => [...release.components.values()].filter((c) => c.kind === kind);
  return {
    EnvironmentVariables: of("variable").map((c) => ({ SchemaName: c.text, Value: values[c.text] ?? current?.EnvironmentVariables.find((v) => v.SchemaName === c.text)?.Value ?? "" })),
    ConnectionReferences: of("connection").map((c) => ({ LogicalName: c.text, ConnectionId: values[c.text] ?? current?.ConnectionReferences.find((v) => v.LogicalName === c.text)?.ConnectionId ?? "", ConnectorId: c.connector ?? "" })),
  };
}

export function readSettings(text: string): Settings {
  let s;
  try { s = JSON.parse(text); } catch { throw new Error("The deployment settings file is not valid JSON."); }
  if (!Array.isArray(s?.EnvironmentVariables) || !Array.isArray(s?.ConnectionReferences))
    throw new Error("The deployment settings file needs EnvironmentVariables and ConnectionReferences. Create it with pac solution create-settings.");
  const words = (o: Record<string, unknown> | null, ...keys: string[]) => keys.every((k) => typeof o?.[k] === "string");
  if (!s.EnvironmentVariables.every((v: never) => words(v, "SchemaName", "Value")) || !s.ConnectionReferences.every((c: never) => words(c, "LogicalName", "ConnectionId")))
    throw new Error("An entry in the deployment settings file has no name, or its value is not text in quotes.");
  return s;
}

/** Counts rows with FetchXML, which works for a table whatever its plural name is. */
export function countQuery(countKey: string): string {
  const [path, value] = countKey.split("="), [table, column] = path.split(".");
  const filter = !column ? "" : `<filter><condition attribute="${column}" operator="${value ? "eq" : "not-null"}"${value ? ` value="${value}"` : ""} /></filter>`;
  return `<fetch aggregate="true"><entity name="${table}"><attribute name="${table}id" alias="rows" aggregate="count" />${filter}</entity></fetch>`;
}

export function runbook(input: Input, result: Result): string {
  const { release, installed } = input, names = namesOf(release, installed, input.snapshot);
  const steps = plan(input, result);
  const out = [`# ${release.label} ${release.version} to production`, "", `Production has ${installed ? installed.version : "no earlier version"}. Rehearsed from the solution files, not against a live environment.`, ""];
  steps.forEach((s, i) => {
    out.push(`## ${i + 1}. ${s.title}`, "", ...s.lines.map((l) => `- [ ] ${l}`), ...(s.lines.length ? [""] : []));
    if (s.command) out.push("```", s.command, "```", "");
  });
  const decided = result.findings.filter((f) => f.status !== "note");
  if (decided.length) {
    out.push("## Decisions", "");
    for (const f of decided) out.push(`- ${f.component.name} (${kindLabel(f.component.kind).toLowerCase()}): ${headline(f)}.${f.lost.length ? ` Production gives up: ${summary(f.lost, names, 10).join("; ")}.` : ""}`);
  }
  const open = notCompared(input);
  if (open.length) out.push("", "## Not compared, check by hand", "", ...open.map((l) => `- [ ] ${l}`));
  return out.join("\n") + "\n";
}
