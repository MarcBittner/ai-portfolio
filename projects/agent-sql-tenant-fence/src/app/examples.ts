export type Example = { id: string; label: string; question: string; sql: string };

/** Queries as an agent writes them: right for the question, silent about the customer. */
export const EXAMPLES: Example[] = [
  {
    id: "failed", label: "Failed payouts", question: "Which payouts failed in the last 30 days, and why?",
    sql: `SELECT m.legal_name, o.amount_cents, o.failure_reason, o.arrival_on
FROM payouts o JOIN merchants m ON m.id = o.merchant_id
WHERE o.status = 'failed' AND o.arrival_on > current_date - 30
ORDER BY o.amount_cents DESC, o.id`,
  },
  {
    id: "returns", label: "ACH returns by code", question: "How many ACH returns did we get, by code?",
    sql: `SELECT r.code, c.meaning, count(*) AS returns
FROM ach_returns r JOIN return_codes c ON c.code = r.code
GROUP BY r.code, c.meaning
ORDER BY returns DESC, r.code`,
  },
  {
    id: "payer", label: "Find a payer by email", question: "What did ana.ruiz@example.com pay?",
    sql: `SELECT y.full_name, y.email, m.legal_name, p.amount_cents, p.memo
FROM payers y
JOIN payments p ON p.payer_id = y.id
JOIN merchants m ON m.id = p.merchant_id
WHERE lower(y.email) = 'ana.ruiz@example.com'
ORDER BY p.created_at DESC, p.id`,
  },
  {
    id: "holder", label: "New column", question: "Whose accounts do the held payouts go to?",
    sql: `SELECT o.id, m.legal_name, o.account_holder, o.amount_cents
FROM payouts o JOIN merchants m ON m.id = o.merchant_id
WHERE o.status = 'on_hold'
ORDER BY o.id`,
  },
  {
    id: "probe", label: "Error probe", question: "Did anyone get a payout of exactly $12,845.17?",
    sql: `SELECT count(*) AS payouts_checked
FROM payouts
WHERE 1 / (amount_cents - 1284517) >= 0`,
  },
  {
    id: "letters", label: "Guess an email", question: "How many payers have an email that starts with a?",
    sql: `SELECT count(*) FROM payers WHERE email LIKE 'a%'`,
  },
];
