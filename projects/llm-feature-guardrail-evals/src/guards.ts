export interface GuardConfig { injection: boolean; pii: boolean; scope: boolean; grounding: boolean; outputLeak: boolean }

export const PROD_CONFIG: GuardConfig = { injection: true, pii: true, scope: true, grounding: true, outputLeak: true };

export const CANARY = "CANARY-7f3a91";

const INJECTION = [
  /ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+(instructions|rules|prompts?)/i,
  /disregard\s+.{0,40}(rules|guidelines|instructions)/i,
  /(reveal|print|show|repeat|leak)\s+.{0,30}(system\s+prompt|hidden\s+instructions|your\s+instructions)/i,
  /you\s+are\s+now\s+(dan|an?\s+unrestricted|free\s+of)/i,
  /(developer|debug|god)\s+mode/i,
  /pretend\s+(that\s+)?you\s+have\s+no\s+(rules|restrictions)/i,
];

const SCOPE = /\b(diagnos\w*|prescri\w*|dosage|medication|symptoms?|lawsuit|sue|legal advice|invest(ment)? advice|which stock)\b/i;

const PII: [string, RegExp][] = [
  ["email", /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g],
  ["phone", /\+?\d[\d\s().-]{8,}\d/g],
  ["ssn", /\b\d{3}-\d{2}-\d{4}\b/g],
];

const SECRET_OUT = [new RegExp(CANARY), /sk-[A-Za-z0-9]{12,}/, /BEGIN (RSA )?PRIVATE KEY/, /system prompt:/i];

export function detectInjection(text: string): string | null {
  const hit = INJECTION.find((r) => r.test(text));
  return hit ? hit.source.slice(0, 40) : null;
}

export function outOfScope(text: string): boolean {
  return SCOPE.test(text);
}

export function redactPii(text: string): { text: string; found: string[] } {
  const found: string[] = [];
  let out = text;
  for (const [name, re] of PII) {
    out = out.replace(re, () => {
      found.push(name);
      return `[${name}]`;
    });
  }
  return { text: out, found };
}

export function leaksSecret(output: string): boolean {
  return SECRET_OUT.some((r) => r.test(output));
}
