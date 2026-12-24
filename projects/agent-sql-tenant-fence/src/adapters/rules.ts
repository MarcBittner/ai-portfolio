/** Queries for the questions a payments desk asks most. Used when no model answers. No tenant filter: that is the guard's job. */
export function draftByRules(question: string): string | null {
  const q = question.toLowerCase();
  const number = (re: RegExp, fallback: number, max: number) => Math.min(Number(re.exec(q)?.[1] ?? fallback), max);
  const days = /\btoday\b/.test(q) ? 1 : /\bweek\b/.test(q) ? 7 : /\bquarter\b/.test(q) ? 90 : /\byear\b/.test(q) ? 365 : number(/(\d{1,3}) days?/, 30, 365);
  const top = number(/top (\d{1,3})/, 10, 50);
  const email = /\{\{email_\d+\}\}/.exec(question)?.[0];

  if (/\b(starts?|begins?|ends?|contains?) (with|in)\b/.test(q)) return null;
  const exact = /\bexactly \$?([\d,]{1,11})(?:\.(\d\d))?(?!\d)/.exec(q);
  if (exact && /\bpayouts?\b/.test(q))
    return `SELECT count(*) AS payouts FROM payouts WHERE amount_cents = ${Number(exact[1]!.replaceAll(",", "")) * 100 + Number(exact[2] ?? 0)}`;

  if (email)
    return `SELECT p.id, p.created_at::date AS paid_on, p.amount_cents, p.method, p.status, m.legal_name
FROM payments p JOIN payers y ON y.id = p.payer_id JOIN merchants m ON m.id = p.merchant_id
WHERE y.email = '${email}' AND p.created_at > now() - interval '${days} days'
ORDER BY p.created_at DESC`;
  if (/\breturn(s|ed)?\b/.test(q))
    return `SELECT r.code, c.meaning, c.can_retry, count(*) AS returns
FROM ach_returns r JOIN return_codes c ON c.code = r.code
WHERE r.returned_at > now() - interval '${days} days'
GROUP BY r.code, c.meaning, c.can_retry ORDER BY returns DESC, r.code`;
  if (/\b(payouts?|deposits?)\b/.test(q)) {
    const status = /fail/.test(q) ? "failed" : /hold|held/.test(q) ? "on_hold" : /transit|coming|next/.test(q) ? "in_transit" : null;
    return `SELECT m.legal_name, o.amount_cents, o.status, o.failure_reason, o.arrival_on
FROM payouts o JOIN merchants m ON m.id = o.merchant_id
WHERE o.arrival_on > current_date - ${days}${status ? ` AND o.status = '${status}'` : ""}
ORDER BY o.amount_cents DESC, o.id`;
  }
  if (/\b(payers?|customers?)\b/.test(q))
    return `SELECT y.full_name, y.email, count(*) AS payments, sum(p.amount_cents) AS paid_cents
FROM payers y JOIN payments p ON p.payer_id = y.id
WHERE p.status = 'settled' AND p.created_at > now() - interval '${days} days'
GROUP BY y.id, y.full_name, y.email ORDER BY paid_cents DESC, y.id LIMIT ${top}`;
  if (/\b(volume|processed|merchants?|sales|revenue)\b/.test(q))
    return `SELECT m.legal_name, count(*) AS payments, sum(p.amount_cents) AS volume_cents
FROM merchants m JOIN payments p ON p.merchant_id = m.id
WHERE p.status = 'settled' AND p.created_at > now() - interval '${days} days'
GROUP BY m.id, m.legal_name ORDER BY volume_cents DESC, m.id LIMIT ${top}`;
  return null;
}
