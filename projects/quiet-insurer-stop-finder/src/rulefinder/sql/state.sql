-- Every bill as it stood on the morning of :day. Nothing that arrived later can be seen.
WITH sent AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY bill_no ORDER BY sent_day, rowid) AS copy
  FROM bills WHERE sent_day <= :day
),
bill AS (SELECT * FROM sent WHERE copy = 1),          -- a bill sent twice is one bill
line AS (                                             -- only answers that add up
  SELECT a.answer_id, a.bill_no, a.arrived_day, a.decided_day, a.kind, a.paid, a.allowed
  FROM answers a
  WHERE a.arrived_day <= :day
    AND a.billed - (SELECT COALESCE(SUM(r.amount), 0) FROM reductions r WHERE r.answer_id = a.answer_id) = a.paid
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY bill_no ORDER BY arrived_day DESC, answer_id DESC) AS newest,
         FIRST_VALUE(arrived_day) OVER w AS first_arrived,
         FIRST_VALUE(decided_day) OVER w AS first_decided
  FROM line
  WINDOW w AS (PARTITION BY bill_no ORDER BY arrived_day, answer_id)
),
last_answer AS (SELECT * FROM ranked WHERE newest = 1),
why AS (                                              -- the reason of a refusal: not the price cut, not the patient's share
  SELECT l.bill_no, MIN(r.reason) AS reason
  FROM last_answer l JOIN reductions r ON r.answer_id = l.answer_id
  WHERE l.kind = 'answer' AND l.paid = 0 AND r.amount > 0 AND r.grp <> 'PR' AND NOT (r.grp = 'CO' AND r.reason = 45)
  GROUP BY l.bill_no
),
state_now AS (
  SELECT b.bill_no, b.insurer, b.site, b.test, b.test_day, b.received_day, b.addition, b.billed,
         CASE WHEN l.bill_no IS NULL OR l.kind = 'reversal' THEN 'open'
              WHEN why.bill_no IS NOT NULL THEN 'refused' ELSE 'paid' END AS status,
         why.reason AS reason,
         CASE WHEN l.kind = 'answer' THEN l.allowed END AS allowed,
         l.first_arrived, l.first_decided,
         julianday(:day) - julianday(b.received_day) >= :n AS counted,
         -- refused within :n days after the insurer got it, asked only of bills at least that old
         julianday(:day) - julianday(b.received_day) >= :n AND why.bill_no IS NOT NULL
           AND julianday(l.first_arrived) - julianday(b.received_day) <= :n AS hit,
         julianday(l.first_arrived) - julianday(b.received_day) <= :n AS answered_in_time
  FROM bill b
  LEFT JOIN last_answer l ON l.bill_no = b.bill_no
  LEFT JOIN why ON why.bill_no = b.bill_no
)
