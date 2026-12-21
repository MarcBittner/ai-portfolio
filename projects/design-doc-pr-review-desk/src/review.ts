import type { Pr } from "./data.ts";

export type Finding = { rule: string; severity: "block" | "advise"; file: string; line: number; message: string; teach: string };

type Rule = { id: string; severity: Finding["severity"]; test: (text: string) => boolean; message: string; teach: string };

const RULES: Rule[] = [
  {
    id: "sql-interpolation", severity: "block", test: (t) => /`[^`]*(SELECT|INSERT|UPDATE|DELETE)[^`]*\$\{/i.test(t),
    message: "SQL is built by string interpolation.",
    teach: "A value from the request ends up inside the query text. Pass it as a parameter so the database treats it as data.",
  },
  {
    id: "log-personal-data", severity: "block", test: (t) => /console\.log\(.*(email|phone|name|ssn)/i.test(t),
    message: "Personal data is written to the log.",
    teach: "Logs are copied to many places. Log the member id, never the contact detail.",
  },
  {
    id: "unvalidated-body", severity: "advise", test: (t) => /const \{[^}]*\} = req\.body/.test(t),
    message: "Request body is used without a schema check.",
    teach: "Validate the body before the handler reads it, as the intake endpoint does. A bad payload then fails with a clear 400.",
  },
  {
    id: "todo-left", severity: "advise", test: (t) => /\/\/\s*TODO/.test(t),
    message: "A TODO is left in the change.",
    teach: "Either do it now or file it and link the ticket. An unlinked TODO is rarely picked up.",
  },
  {
    id: "fetch-no-await", severity: "advise", test: (t) => /^\s*fetch\(/.test(t),
    message: "A request is fired and its result ignored.",
    teach: "Await the response, check it, and show the member an error if it fails. Call it from an event handler, not on every render.",
  },
];

export function reviewPr(pr: Pr): { findings: Finding[]; process: string[] } {
  const findings: Finding[] = [];
  for (const f of pr.files)
    for (const l of f.lines)
      if (l.kind === "add")
        for (const r of RULES) if (r.test(l.text)) findings.push({ rule: r.id, severity: r.severity, file: f.path, line: l.n, message: r.message, teach: r.teach });

  const process: string[] = [];
  const added = pr.files.flatMap((f) => f.lines).filter((l) => l.kind === "add").length;
  const touchesCode = pr.files.some((f) => !/\.test\./.test(f.path));
  const hasTest = pr.files.some((f) => /\.test\./.test(f.path));
  if (touchesCode && !hasTest) process.push("No test file in this change.");
  if (!pr.designDoc) process.push("No design doc linked. A change to stored data formats needs one.");
  if (added > 200) process.push("Large change; split it so it can be read in one sitting.");
  return { findings, process };
}

export function verdict(findings: Finding[], process: string[]): "request-changes" | "approve-with-notes" | "approve" {
  if (findings.some((f) => f.severity === "block") || process.length) return "request-changes";
  return findings.length ? "approve-with-notes" : "approve";
}
