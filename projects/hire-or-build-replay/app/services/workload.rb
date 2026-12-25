# Where a team's hours go, answered by one query over its case log.
class Workload
  SQL = <<~SQL
    SELECT kind,
           COUNT(*) * 1.0 / weeks.n AS cases_a_week,
           AVG(minutes) AS minutes_each,
           SUM(minutes) / 60.0 / weeks.n AS hours_a_week,
           SUM(minutes) * 1.0 / SUM(SUM(minutes)) OVER () AS share
    FROM work_items,
         (SELECT COUNT(DISTINCT week) AS n FROM work_items WHERE team = :team) AS weeks
    WHERE team = :team
    GROUP BY kind, weeks.n
    ORDER BY hours_a_week DESC
  SQL

  def self.for(team)
    rows = WorkItem.connection.select_all(WorkItem.sanitize_sql([SQL, { team: }])).to_a
    { rows:, hours: rows.sum { _1["hours_a_week"] } }
  end
end
