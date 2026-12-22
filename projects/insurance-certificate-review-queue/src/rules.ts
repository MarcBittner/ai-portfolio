export type Coverage = 'general' | 'auto' | 'workers' | 'umbrella';

export const COVERAGE_LABEL: Record<Coverage, string> = {
  general: 'General liability',
  auto: 'Auto liability',
  workers: "Workers' compensation",
  umbrella: 'Umbrella liability',
};

export interface Requirement {
  coverage: Coverage;
  minLimit: number;
}

export interface Policy {
  coverage: Coverage;
  limit: number;
  expiresOn: string;
  additionalInsured: boolean;
  waiverOfSubrogation: boolean;
}

export interface CustomerRules {
  holderName: string;
  requirements: Requirement[];
  needsAdditionalInsured: boolean;
  needsWaiver: boolean;
}

export interface Certificate {
  holderName: string;
  policies: Policy[];
}

export interface Check {
  requirement: string;
  needed: string;
  found: string;
  ok: boolean;
  fix: string | null;
}

const money = (n: number) => `$${n.toLocaleString('en-US')}`;

export function evaluate(cert: Certificate, rules: CustomerRules, startsOn: string): Check[] {
  const checks: Check[] = [];
  const holderOk = cert.holderName === rules.holderName;
  checks.push({
    requirement: 'Certificate holder',
    needed: rules.holderName,
    found: cert.holderName,
    ok: holderOk,
    fix: holderOk ? null : `Name ${rules.holderName} as certificate holder.`,
  });

  for (const need of rules.requirements) {
    const label = COVERAGE_LABEL[need.coverage];
    const policy = cert.policies.find((p) => p.coverage === need.coverage);
    const needed = need.coverage === 'workers' ? 'In force on the start date' : `${money(need.minLimit)} or more`;
    if (!policy) {
      checks.push({ requirement: label, needed, found: 'Not on the certificate', ok: false, fix: `Add ${label.toLowerCase()}.` });
      continue;
    }
    const problems: string[] = [];
    if (policy.limit < need.minLimit) problems.push(`Raise the ${label.toLowerCase()} limit to ${money(need.minLimit)}.`);
    if (policy.expiresOn < startsOn) problems.push(`Send the renewed ${label.toLowerCase()} policy: it ends before work starts on ${startsOn}.`);
    const limit = need.coverage === 'workers' ? 'Statutory' : money(policy.limit);
    checks.push({
      requirement: label,
      needed,
      found: `${limit}, ends ${policy.expiresOn}`,
      ok: problems.length === 0,
      fix: problems.join(' ') || null,
    });
  }

  const liability = cert.policies.find((p) => p.coverage === 'general');
  const endorsement = (needs: boolean, has: boolean | undefined, requirement: string, fix: string) => {
    if (!needs) return;
    checks.push({ requirement, needed: 'Endorsed', found: has ? 'Endorsed' : 'Not endorsed', ok: !!has, fix: has ? null : fix });
  };
  endorsement(rules.needsAdditionalInsured, liability?.additionalInsured, 'Additional insured', `Endorse the general liability policy to add ${rules.holderName} as additional insured.`);
  endorsement(rules.needsWaiver, liability?.waiverOfSubrogation, 'Waiver of subrogation', `Add a waiver of subrogation in favour of ${rules.holderName}.`);
  return checks;
}

export const problemCount = (checks: Check[]) => checks.filter((c) => !c.ok).length;

export function correctionRequest(vendor: string, checks: Check[], note: string): string {
  const fixes = checks.filter((c) => c.fix).map((c, i) => `${i + 1}. ${c.fix}`);
  return [`Please send a corrected certificate for ${vendor}.`, ...fixes, note.trim()].filter(Boolean).join('\n');
}
