import * as llm from "./llm";
import { APP_SG, draftFix, review, verify } from "./rules";
import { Attrs, Plan } from "./types";

const NOTE_SYSTEM =
  "You write pull request notes for infrastructure changes. Reply with two short plain sentences: the main risk to patient data, then what the fix changes. Use only the facts given.";
const FIX_SYSTEM =
  "You fix Terraform security problems. Reply with the completed JSON only, no prose. Keys are the resource names given. Values are the attributes to change.";
const HINTS: Record<string, string> = {
  "DB-PUBLIC": '"publicly_accessible": false',
  "NET-5432": `"cidr_blocks": null, "source_security_group_id": "${APP_SG}"`,
  "DB-ENCRYPT": '"storage_encrypted": true',
  "DB-BACKUP": '"backup_retention_period": 14',
  "DB-PROTECT": '"deletion_protection": true',
  "DB-TLS": '"parameter": [{"name": "rds.force_ssl", "value": "1"}]',
};

export function parseJson(text: string): unknown {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(text.slice(start, end + 1));
  } catch {
    return null;
  }
}

export async function propose(plan: Plan, visitor = ""): Promise<Attrs> {
  const findings = review(plan).findings.filter((f) => f.fixable);
  if (!findings.length) return { accepted: false, problems: ["There is nothing here a code edit can fix."], source: "no model call" };
  let facts = findings.map((f) => `${f.address} has this problem: ${f.title}. The safe setting is ${HINTS[f.rule]}`).join("\n");
  facts += "\nComplete this JSON: {" + [...new Set(findings.map((f) => f.address))].map((a) => `"${a}": {...}`).join(", ") + "}";
  let a: llm.Answer;
  try {
    a = await llm.chat(FIX_SYSTEM, facts, visitor, 160, 110000);
  } catch (exc) {
    if (!(exc instanceof llm.LLMUnavailable)) throw exc;
    return { accepted: false, problems: [`Model unavailable: ${exc.message}. The drafted fix from code still works.`], source: "no model answer" };
  }
  const edits = parseJson(a.text);
  return { ...verify(plan, edits), edits, raw: a.text, source: `proposed by ${a.label} (${a.tier} tier), checked by code` };
}

export function template(plan: Plan): string {
  const findings = review(plan).findings;
  if (!findings.length) return "No risk to the database was found in this plan.";
  const top = findings.find((f) => f.rule === "DB-PUBLIC" || f.rule === "NET-5432") ?? findings[0];
  const fixed = Object.keys(draftFix(plan)).length;
  return `Main risk: ${top.title.toLowerCase()} on ${top.address}. ${top.why} The drafted fix edits ${fixed} resource${fixed !== 1 ? "s" : ""}.`;
}

export function noteProblem(text: string, plan: Plan): string {
  const known = new Set(plan.resource_changes.map((rc) => rc.address));
  for (const ref of text.match(/\baws_[a-z0-9_]+\.[a-z0-9_]+/g) ?? []) {
    if (!known.has(ref) && !APP_SG.includes(ref)) return `it named ${ref}, which is not in the plan`;
  }
  if (review(plan).findings.length && /\b(safe to (apply|merge|deploy)|no risk|low[- ]risk|HIPAA[- ]compliant)\b/i.test(text)) return "it called a blocked change safe";
  return "";
}

export async function note(plan: Plan, visitor = ""): Promise<{ text: string; source: string }> {
  let facts = review(plan)
    .findings.slice(0, 3)
    .map((f) => `- ${f.address}: ${f.title}. ${f.why}`)
    .join("\n");
  if (!facts) return { text: template(plan), source: "written by code" };
  facts += `\nThe fix sets: ${JSON.stringify(draftFix(plan))}`;
  let a: llm.Answer;
  try {
    a = await llm.chat(NOTE_SYSTEM, facts, visitor, 70, 110000);
  } catch (exc) {
    if (!(exc instanceof llm.LLMUnavailable)) throw exc;
    return { text: template(plan), source: `written by code (model unavailable: ${exc.message})` };
  }
  let text = a.text.trim();
  const cut = Math.max(text.lastIndexOf(". "), text.endsWith(".") ? text.length - 1 : -1);
  text = cut > 0 ? text.slice(0, cut + 1) : text;
  const problem = noteProblem(text, plan);
  if (problem) return { text: template(plan), source: `written by code (model note rejected: ${problem})` };
  return { text, source: `written by ${a.label} (${a.tier} tier), checked against the plan` };
}
