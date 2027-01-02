-- One row a kind, per week. "checked" is the share of drafted repairs a person looks at: 1, 0.1 or 0.
-- A wrong repair that is checked is done again by hand; one that is not comes back and is worked again.
WITH weekly AS (
  SELECT kind,
         SUM(outcome <> 'passed') * 1.0 / COUNT(DISTINCT week) AS drafted,
         SUM(outcome = 'wrong')   * 1.0 / COUNT(DISTINCT week) AS wrong,
         SUM(outcome = 'passed')  * 1.0 / COUNT(DISTINCT week) AS passed
  FROM trial
  GROUP BY kind
),
minutes AS (
  SELECT w.kind, w.drafted, w.passed, c.checked, a.hand_minutes,
         (w.drafted + w.passed) * a.hand_minutes AS by_hand,
         w.drafted * c.checked * a.check_minutes AS checking,
         w.wrong * c.checked * a.hand_minutes + w.wrong * (1 - c.checked) * :rework AS working_again,
         w.passed * a.hand_minutes AS passed_on
  FROM weekly w
  JOIN assumption a USING (kind)
  JOIN choice c USING (kind)
)
SELECT kind, drafted, checked,
       by_hand / 60.0 AS hours_by_hand,
       checking / 60.0 AS hours_checking,
       working_again / 60.0 AS hours_again,
       passed_on / 60.0 AS hours_passed_on,
       (by_hand - checking - working_again - passed_on) / 60.0 AS hours_saved,
       :model_price + (checking + working_again + passed_on) / 60.0 * :wage / (drafted + passed) AS cost_per_bill,
       :wage * hand_minutes / 60.0 AS cost_by_hand
FROM minutes
ORDER BY kind;
