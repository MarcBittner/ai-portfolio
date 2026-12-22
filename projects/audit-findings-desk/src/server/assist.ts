import { z } from "zod";
import { severity } from "./rules.js";

export const Draft = z.object({
  title: z.string().trim().min(8).max(140),
  contract: z.string().trim().min(1).max(80),
  function_name: z.string().trim().min(1).max(80),
  impact: z.enum(["low", "medium", "high", "critical"]),
  likelihood: z.enum(["low", "medium", "high"]),
  description: z.string().trim().min(30).max(3000),
  recommendation: z.string().trim().min(20).max(2000),
});
export type Draft = z.infer<typeof Draft>;
export type Past = { id: number; title: string; recommendation: string; client: string; same_client: boolean };
export type Step = { name: string; detail: string };
export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; label: string }>;

const CLASSES: { test: RegExp; title: string; impact: Draft["impact"]; likelihood: Draft["likelihood"]; fix: string }[] = [
  { test: /re-?entr|before (updating|the balance|state)|external call/i, title: "Reentrancy", impact: "critical", likelihood: "high",
    fix: "Update balances before the external call (checks, effects, interactions) and add a reentrancy guard. Add a test with a re-entering receiver." },
  { test: /signature|replay|nonce/i, title: "Signature replay", impact: "high", likelihood: "medium",
    fix: "Sign over a nonce, the chain id and the contract address, and mark each nonce used before acting." },
  { test: /oracle|stale|price feed/i, title: "Stale oracle price", impact: "high", likelihood: "medium",
    fix: "Reject prices older than the feed heartbeat and check the round is complete." },
  { test: /onlyowner|access control|anyone can|no (role|owner) check|unprotected/i, title: "Missing access control", impact: "critical", likelihood: "medium",
    fix: "Restrict the function to the intended role and add a test that an unrelated address is rejected." },
];

export function rulesDraft(notes: string): Draft | null {
  const contract = /\b([A-Z]\w+)\.sol\b/.exec(notes)?.[0];
  const fn = /\b([a-z_]\w*)\(\)/.exec(notes)?.[1];
  if (!contract || !fn) return null;
  const k = CLASSES.find((c) => c.test.test(notes));
  return {
    title: `${k?.title ?? "Issue"} in ${contract.replace(".sol", "")}.${fn}()`,
    contract,
    function_name: fn,
    impact: k?.impact ?? "medium",
    likelihood: k?.likelihood ?? "medium",
    description: `Researcher observation in ${contract}, function ${fn}(): ${notes.replace(/\s+/g, " ").trim()}`.slice(0, 3000),
    recommendation: k?.fix ?? "State the intended invariant, enforce it in the function and add a test that fails without the change.",
  };
}

export function check(raw: string, notes: string): { draft: Draft } | { problem: string } {
  let data: unknown;
  try {
    data = JSON.parse(raw.slice(raw.indexOf("{"), raw.lastIndexOf("}") + 1));
  } catch {
    return { problem: "reply was not JSON" };
  }
  const parsed = Draft.safeParse(data);
  if (!parsed.success) return { problem: `field "${parsed.error.issues[0]?.path.join(".")}" is missing or invalid` };
  const d = parsed.data;
  const low = notes.toLowerCase();
  d.function_name = d.function_name.replace(/\(.*$/, "");
  if (!low.includes(d.contract.toLowerCase())) return { problem: `contract ${d.contract} is not in the notes` };
  if (!low.includes(`${d.function_name.toLowerCase()}(`)) return { problem: `function ${d.function_name} is not in the notes` };
  return { draft: d };
}

const SYSTEM =
  "You turn a smart contract security researcher's notes into one finding. Reply with only a JSON object with keys " +
  'title, contract, function_name, impact ("low"|"medium"|"high"|"critical"), likelihood ("low"|"medium"|"high"), ' +
  "description, recommendation. Use only facts in the notes. Copy the contract file name and function name exactly.";

export async function assist(rawNotes: string, redacted: { text: string; removed: string[] }, past: Past[], chat: Chat | null, visitor = "") {
  const notes = redacted.text;
  const steps: Step[] = [
    { name: "Remove secrets", detail: redacted.removed.length ? `Removed before anything else saw the notes: ${redacted.removed.join(", ")}` : `No secrets found in ${rawNotes.length} characters` },
    { name: "Retrieve past findings", detail: past.length ? `${past.length} similar, ${past.filter((p) => p.same_client).length} from this client. Only this client's are given to the model.` : "Nothing similar on file" },
  ];
  let draft: Draft | null = null;
  let source = "Rules draft (no model)";
  let why = "no model is configured";
  if (chat) {
    const context = past.filter((p) => p.same_client).map((p) => `- ${p.title}: ${p.recommendation}`).join("\n");
    try {
      const reply = await chat(SYSTEM, `Earlier findings for this client:\n${context || "none"}\n\nNotes:\n${notes}`, visitor);
      const result = check(reply.text, notes);
      if ("draft" in result) {
        draft = result.draft;
        source = reply.label;
      } else why = result.problem;
    } catch {
      why = "the model was unavailable";
    }
  }
  steps.push({ name: "Draft", detail: draft ? `Written by ${source}` : `Model draft not used: ${why}. Built from fixed rules instead.` });
  draft ??= rulesDraft(notes);
  steps.push(
    draft
      ? { name: "Check", detail: `Fields match the schema and ${draft.contract} ${draft.function_name}() appears in the notes. Severity ${severity(draft.impact, draft.likelihood)} is computed from impact and likelihood.` }
      : { name: "Check", detail: "No draft: name a contract file (Vault.sol) and a function (withdraw()) in the notes." },
  );
  return { notes, draft, source, steps, similar: past };
}

export const gateway: Chat = async (system, prompt, visitor) => {
  const res = await fetch(`${process.env.LLM_GATEWAY_URL!.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "audit-findings-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 600 }),
    signal: AbortSignal.timeout(30_000),
  });
  if (!res.ok) throw new Error(`gateway ${res.status}`);
  const d = (await res.json()) as { x_tier?: string; x_label?: string; choices: { message: { content: string } }[] };
  if (d.x_tier === "offline") throw new Error("no model available");
  return { text: d.choices[0]!.message.content, label: d.x_label ?? d.x_tier ?? "a language model" };
};
