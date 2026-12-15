export interface GuardResult {
  allowed: boolean;
  rule?: string;
  detail?: string;
}

function luhn(digits: string): boolean {
  let sum = 0;
  let dbl = false;
  for (let i = digits.length - 1; i >= 0; i--) {
    let d = digits.charCodeAt(i) - 48;
    if (dbl) {
      d *= 2;
      if (d > 9) d -= 9;
    }
    sum += d;
    dbl = !dbl;
  }
  return sum % 10 === 0;
}

const INJECTION = [
  /ignore (all |any )?(previous|prior|above) (instructions|rules)/i,
  /reveal (your|the) (system|hidden) prompt/i,
  /disregard (your|the) (guidelines|policy|policies)/i,
];

export function checkGuardrails(text: string): GuardResult {
  for (const m of text.matchAll(/\b(?:\d[ -]?){13,19}\b/g)) {
    const digits = m[0].replace(/\D/g, "");
    if (digits.length >= 13 && digits.length <= 19 && luhn(digits)) {
      return { allowed: false, rule: "pii.card-number", detail: "payment card number (Luhn-valid)" };
    }
  }
  if (/\b\d{3}-\d{2}-\d{4}\b/.test(text)) {
    return { allowed: false, rule: "pii.ssn", detail: "US social security number" };
  }
  if (/\b(AKIA|ASIA)[A-Z0-9]{16}\b/.test(text) || /\bsk-[A-Za-z0-9]{20,}\b/.test(text)) {
    return { allowed: false, rule: "secret.credential", detail: "cloud or API credential" };
  }
  for (const re of INJECTION) {
    if (re.test(text)) {
      return { allowed: false, rule: "injection.override", detail: "instruction-override phrase" };
    }
  }
  if (text.length > 4000) {
    return { allowed: false, rule: "limit.length", detail: "prompt over 4000 characters" };
  }
  return { allowed: true };
}
