import type { Chunk, CodeModel } from "./model.ts";
import { buildModel, methodSymbols, tokenize } from "./model.ts";
import { hybridRetrieve, queryTerms } from "./retrieval.ts";
import type { RetrievalResult, ScoredChunk } from "./retrieval.ts";
import { ToolRunner } from "./tools.ts";
import type { ToolCallRecord } from "./tools.ts";

export interface Citation {
  file: string;
  line: number;
}

export interface Claim {
  id: string;
  kind: "definition" | "usage" | "sibling" | "rule-row" | "fee-row" | "enforcement";
  text: string;
  citations: Citation[];
  tokens: string[];
}

export interface Plan {
  patternId: "retrieve-verify-answer" | "impact-analysis" | "table-lookup";
  intent: "explain" | "impact" | "lookup";
  question: string;
  keyTerms: string[];
  procedureCode?: string;
  targetSymbol?: string;
  reasoning: string;
}

export interface TraceStep {
  id: string;
  title: string;
  agent: string;
  status: "done" | "skipped";
  detail: string;
  data?: unknown;
}

const STOP_ABOUT = new Set(["what", "where", "when", "why", "how", "which"]);

export function planQuestion(model: CodeModel, question: string): Plan {
  const q = question.trim();
  const terms = queryTerms(q);
  const codeMatch = q.toUpperCase().match(/\b([A-Z]?\d{4,5})\b/);
  const asksAboutCode = codeMatch !== null && /\b(procedure|code|covered|fee|prior|auth|excluded|pay)\b/i.test(q);
  const impactWords = /\b(impact|affect\w*|what else|downstream|breaks?|depends? on|callers?)\b/i.test(q);
  let intent: Plan["intent"] = "explain";
  let reasoning = "The question asks for an explanation or location in the code, so the retrieve-verify-answer pattern is used.";
  if (asksAboutCode) {
    intent = "lookup";
    reasoning = `The question names procedure ${codeMatch[1]}, so the table-lookup pattern queries the structured rule and fee tables.`;
  } else if (impactWords) {
    intent = "impact";
    reasoning = "The question asks what else is affected by a change, so the impact-analysis pattern expands the call graph and drafts a plan for approval.";
  }
  const patternId: Plan["patternId"] =
    intent === "lookup" ? "table-lookup" : intent === "impact" ? "impact-analysis" : "retrieve-verify-answer";
  const plan: Plan = { patternId, intent, question: q, keyTerms: terms, reasoning };
  if (intent === "lookup" && codeMatch) plan.procedureCode = codeMatch[1];
  if (intent === "impact") {
    const target = pickTargetSymbol(model, terms);
    if (target) plan.targetSymbol = target;
    reasoning += target ? ` Target symbol: ${target}.` : " No matching symbol was found in the repository.";
  }
  return plan;
}

export function pickTargetSymbol(model: CodeModel, terms: string[]): string | undefined {
  let best: string | undefined;
  let bestScore = 0;
  for (const s of methodSymbols(model)) {
    const name = s.name.toLowerCase();
    const parts = tokenize(s.name);
    let score = 0;
    for (const t of terms) {
      if (STOP_ABOUT.has(t)) continue;
      if (t === name) score += 3;
      else if (t.length >= 4 && (name.includes(t) || t.includes(name))) score += 2;
      else if (parts.includes(t)) score += 1;
    }
    if (score > bestScore || (score === bestScore && score > 0 && best !== undefined && s.name < best)) {
      best = s.name;
      bestScore = score;
    }
  }
  return bestScore > 0 ? best : undefined;
}

export interface RetrievalAgentResult {
  retrieval: RetrievalResult;
  trace: TraceStep;
}

export function runRetrievalAgent(model: CodeModel, plan: Plan): RetrievalAgentResult {
  const retrieval = hybridRetrieve(model, plan.question, { intent: plan.intent });
  const top = retrieval.hits.slice(0, 5).map((h) => ({
    id: h.chunk.id,
    symbol: h.chunk.symbol,
    file: h.chunk.file,
    lines: `${h.chunk.startLine}-${h.chunk.endLine}`,
    score: h.score,
    bm25: h.bm25,
    symbolBoost: h.symbol,
    graphBoost: h.graph,
    matchedTerms: h.matchedTerms,
  }));
  const trace: TraceStep = {
    id: "retrieve",
    title: "Hybrid retrieval and rerank",
    agent: "retrieval-agent",
    status: "done",
    detail:
      retrieval.hits.length === 0
        ? `No chunk matched any key term (${retrieval.terms.join(", ") || "none"}).`
        : `${retrieval.hits.length} of ${retrieval.indexSize} chunks matched; top ${top.length} kept after BM25 + symbol + call-graph rerank.`,
    data: { terms: retrieval.terms, top },
  };
  return { retrieval, trace };
}

function matchedTermsInLine(code: string, terms: string[]): string[] {
  const lower = code.toLowerCase();
  const tokens = tokenize(code);
  return terms.filter((t) => {
    if (t.length < 2) return false;
    if (lower.includes(t)) return true;
    if (t.length >= 4 && tokens.some((tok) => tok.startsWith(t))) return true;
    return false;
  });
}

function claimsFromChunk(chunk: Chunk, terms: string[], startIndex: number, allowReturn: boolean): Claim[] {
  const lines = chunk.text.split("\n");
  const scored: { line: number; code: string; matched: string[] }[] = [];
  for (let i = 0; i < lines.length; i++) {
    const code = lines[i].trim();
    if (!code || code === "{" || code === "}") continue;
    const matched = matchedTermsInLine(code, terms);
    if (matched.length > 0) scored.push({ line: chunk.startLine + i, code, matched });
  }
  scored.sort((a, b) => b.matched.length - a.matched.length || a.line - b.line);
  const claims: Claim[] = [];
  for (const entry of scored.slice(0, 2)) {
    claims.push({
      id: `c${startIndex + claims.length}`,
      kind: chunk.kind === "row" ? "rule-row" : "definition",
      text: `${chunk.symbol} in ${chunk.file}, line ${entry.line}: ${entry.code}`,
      citations: [{ file: chunk.file, line: entry.line }],
      tokens: entry.matched,
    });
  }
  // A method's final return shows the outcome the question asks about even when the line repeats no key term.
  if (allowReturn && chunk.kind === "method") {
    for (let i = lines.length - 1; i >= 0; i--) {
      const code = lines[i].trim();
      if (!code.startsWith("return ") || code.length > 120) continue;
      const lineNo = chunk.startLine + i;
      if (!claims.some((c) => c.citations.some((x) => x.line === lineNo))) {
        const tokens = tokenize(code).filter((t) => t.length >= 4);
        if (tokens.length > 0) {
          claims.push({
            id: `c${startIndex + claims.length}`,
            kind: "definition",
            text: `${chunk.symbol} in ${chunk.file}, line ${lineNo}: ${code}`,
            citations: [{ file: chunk.file, line: lineNo }],
            tokens,
          });
        }
      }
      break;
    }
  }
  return claims;
}

export interface TracerResult {
  claims: Claim[];
  toolCalls: ToolCallRecord[];
  trace: TraceStep[];
  changePlan: { action: string; citations: Citation[] }[];
}

function dedupeClaims(claims: Claim[]): Claim[] {
  const seen = new Set<string>();
  const out: Claim[] = [];
  for (const c of claims) {
    const key = c.citations.map((x) => `${x.file}:${x.line}`).sort().join("|");
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(c);
    if (out.length >= 8) break;
  }
  return out.map((c, i) => ({ ...c, id: `c${i}` }));
}

export function runTracerAgent(model: CodeModel, plan: Plan, retrieval: RetrievalResult | null): TracerResult {
  const tools = new ToolRunner(model);
  const trace: TraceStep[] = [];
  let claims: Claim[] = [];
  let draft: { action: string; citations: Citation[] }[] = [];

  if (plan.intent === "lookup") {
    const code = plan.procedureCode;
    if (code) {
      const rule = tools.lookupProcedureRule(code);
      if (rule) {
        claims.push({
          id: "",
          kind: "rule-row",
          text: `Procedure ${rule.code} (${rule.description}) in ${rule.file}, line ${rule.line}: excluded ${rule.excluded ? "yes" : "no"}; prior authorization ${rule.priorAuth ? "required" : "not required"}; annual visit limit ${rule.maxVisitsPerYear === 0 ? "none" : rule.maxVisitsPerYear}.`,
          citations: [{ file: rule.file, line: rule.line }],
          tokens: [rule.code],
        });
      }
      const fee = tools.lookupFee(code, "NATIONAL");
      if (fee) {
        claims.push({
          id: "",
          kind: "fee-row",
          text: `The national fee for procedure ${fee.code} is ${fee.feeCents} cents ($${(fee.feeCents / 100).toFixed(2)}) in ${fee.file}, line ${fee.line}.`,
          citations: [{ file: fee.file, line: fee.line }],
          tokens: [fee.code],
        });
      }
      if (rule && (rule.priorAuth || rule.excluded)) {
        const toolName = rule.priorAuth ? "requiresPriorAuth" : "isExcluded";
        const sites = tools.findCallers(toolName).slice(0, 1);
        for (const s of sites) {
          claims.push({
            id: "",
            kind: "enforcement",
            text: `${s.caller} calls ${toolName} in ${s.file}, line ${s.line}: ${s.code}`,
            citations: [{ file: s.file, line: s.line }],
            tokens: [toolName],
          });
        }
      }
    }
    trace.push({
      id: "lookup",
      title: "Structured table lookups",
      agent: "tracer-agent",
      status: "done",
      detail: tools.calls.map((c) => `${c.tool}(${JSON.stringify(c.args)}) -> ${c.summary}`).join("; ") || "No code or procedure named in the question.",
      data: tools.calls,
    });
    claims = dedupeClaims(claims);
    return { claims, toolCalls: tools.calls, trace, changePlan: [] };
  }

  if (plan.intent === "impact") {
    const target = plan.targetSymbol;
    if (target) {
      const def = tools.findSymbol(target);
      if (def) {
        claims.push({
          id: "",
          kind: "definition",
          text: `${def.name} is defined in ${def.file}, line ${def.line}: ${def.code}`,
          citations: [{ file: def.file, line: def.line }],
          tokens: [def.name],
        });
        const callers = tools.findCallers(target).slice(0, 3);
        for (const c of callers) {
          claims.push({
            id: "",
            kind: "usage",
            text: `${c.caller} calls ${target} in ${c.file}, line ${c.line}: ${c.code}`,
            citations: [{ file: c.file, line: c.line }],
            tokens: [target],
          });
        }
        const callees = tools.findCallees(target).slice(0, 3);
        for (const c of callees) {
          claims.push({
            id: "",
            kind: "sibling",
            text: `${target} calls ${c.name} in ${c.file}, line ${c.line}: ${c.code}`,
            citations: [{ file: c.file, line: c.line }],
            tokens: [c.name],
          });
        }
        const sym = model.symbols.find((s) => s.name === target);
        if (sym?.className) {
          const siblings = tools.findClassMethods(sym.className).filter((m) => m.name !== target).slice(0, 2);
          for (const m of siblings) {
            const mdef = tools.findSymbol(m.name);
            if (mdef) {
              claims.push({
                id: "",
                kind: "sibling",
                text: `${m.name} shares state with ${target} in ${mdef.file}, line ${mdef.line}: ${mdef.code}`,
                citations: [{ file: mdef.file, line: mdef.line }],
                tokens: [m.name],
              });
            }
            for (const c of tools.findCallers(m.name).slice(0, 2)) {
              claims.push({
                id: "",
                kind: "usage",
                text: `${c.caller} calls ${m.name} in ${c.file}, line ${c.line}: ${c.code}`,
                citations: [{ file: c.file, line: c.line }],
                tokens: [m.name],
              });
            }
          }
        }
      }
    }
    claims = dedupeClaims(claims);
    draft = claims.map((c) => ({
      action:
        c.kind === "definition"
          ? `Change ${target}: ${c.text}`
          : c.kind === "usage"
            ? `Update caller so the new behaviour holds: ${c.text}`
            : c.kind === "sibling"
              ? `Re-check shared-state path before release: ${c.text}`
              : c.text,
      citations: c.citations,
    }));
    trace.push({
      id: "expand",
      title: "Call-graph expansion with tools",
      agent: "tracer-agent",
      status: claims.length > 0 ? "done" : "skipped",
      detail: tools.calls.map((c) => `${c.tool}(${JSON.stringify(c.args)}) -> ${c.summary}`).join("; ") || "No target symbol matched the question.",
      data: tools.calls,
    });
    return { claims, toolCalls: tools.calls, trace, changePlan: draft };
  }

  const hits = (retrieval?.hits ?? []).slice(0, 3);
  const collected: Claim[] = [];
  for (let hi = 0; hi < hits.length; hi++) {
    const hit = hits[hi];
    collected.push(...claimsFromChunk(hit.chunk, retrieval!.terms, collected.length, hi < 2));
    if (hit.chunk.kind === "method" && collected.length < 6) {
      const callers = tools.findCallers(hit.chunk.symbol).slice(0, 1);
      for (const c of callers) {
        collected.push({
          id: "",
          kind: "usage",
          text: `${c.caller} calls ${hit.chunk.symbol} in ${c.file}, line ${c.line}: ${c.code}`,
          citations: [{ file: c.file, line: c.line }],
          tokens: [hit.chunk.symbol],
        });
      }
    }
  }
  claims = dedupeClaims(collected);
  trace.push({
    id: "gather",
    title: "Evidence gathering with tools",
    agent: "tracer-agent",
    status: claims.length > 0 ? "done" : "skipped",
    detail: claims.length === 0 ? "No evidence chunk matched, so no tools were called." : `${claims.length} candidate claim(s) built from ${hits.length} chunk(s).`,
    data: tools.calls,
  });
  return { claims, toolCalls: tools.calls, trace, changePlan: [] };
}

export interface RejectedClaim {
  claim: Claim;
  reasons: string[];
}

export interface VerifyResult {
  verified: Claim[];
  rejected: RejectedClaim[];
  citationsTotal: number;
  citationsOk: number;
}

export function verifyClaims(model: CodeModel, claims: Claim[]): VerifyResult {
  const verified: Claim[] = [];
  const rejected: RejectedClaim[] = [];
  let citationsTotal = 0;
  let citationsOk = 0;
  for (const claim of claims) {
    const reasons: string[] = [];
    if (claim.citations.length === 0) reasons.push("no citation given");
    if (claim.tokens.length === 0) reasons.push("no anchor token to check against the cited line");
    for (const cite of claim.citations) {
      citationsTotal++;
      const lines = model.files.get(cite.file);
      if (!lines) {
        reasons.push(`${cite.file} does not exist in the repository`);
        continue;
      }
      if (cite.line < 1 || cite.line > lines.length) {
        reasons.push(`${cite.file}:${cite.line} is outside the file`);
        continue;
      }
      const text = lines[cite.line - 1].toLowerCase();
      const anchored = claim.tokens.some((t) => text.includes(t.toLowerCase()));
      if (!anchored) {
        reasons.push(`${cite.file}:${cite.line} does not contain any of [${claim.tokens.join(", ")}]`);
        continue;
      }
      citationsOk++;
    }
    if (reasons.length === 0) verified.push(claim);
    else rejected.push({ claim, reasons });
  }
  return { verified, rejected, citationsTotal, citationsOk };
}

export function defaultModel(): CodeModel {
  return buildModel();
}
