const THREATS = /\b(arrest|jail|police|sue|lawsuit|garnish|repossess|ruin|wreck|destroy|legal action|or else|immediately or)\b/i;
const PROMISES = /\b(waived?|forgiven?|written off|no longer owe|guarantee)\b/i;
const DISCLOSURE = /\b(past due|overdue|owe|loan|balance|debt|payment|delinquent)\b|\$|\d/i;

export interface Facts { verified: boolean; amounts: string[]; numbers: string[] }

// Every model sentence is checked against what code computed; a failed check means the scripted line is sent instead.
export function checkReply(text: string, facts: Facts): string[] {
  const bad: string[] = [];
  if (!text.trim() || text.length > 400) bad.push("empty or too long");
  if (THREATS.test(text)) bad.push("threatening language");
  if (PROMISES.test(text)) bad.push("promises forgiveness or an outcome");
  if (!facts.verified && DISCLOSURE.test(text)) bad.push("debt detail before identity is verified");
  const money = text.match(/\$\s?\d[\d,]*(\.\d\d)?/g) ?? [];
  if (money.some((m) => !facts.amounts.includes(m.replace(/\s/g, "")))) bad.push("amount that code did not compute");
  const rest = money.reduce((t, m) => t.replace(m, ""), text).match(/\d+/g) ?? [];
  if (rest.some((n) => !facts.numbers.includes(n))) bad.push("number that code did not compute");
  return bad;
}
