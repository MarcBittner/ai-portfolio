require "json"
require_relative "models"
require_relative "changes"

module Gate
  BUDGETS = { "queries" => 5, "records" => 500, "rows_read" => 5_000, "seq_scan" => 10_000 }.freeze
  LABELS = {
    "queries" => "Queries per request",
    "records" => "Ruby objects loaded",
    "rows_read" => "Rows the database read",
    "seq_scan" => "Largest full table scan (rows)"
  }.freeze
  MAX_EXPLAINS = 100
  LOCK = Mutex.new

  module_function

  def run(change, variant)
    code = change.public_send(variant)
    raise ArgumentError, "no #{variant} for #{change.id}" unless code

    migration = variant.to_s == "fix" ? change.fix_migration : nil
    LOCK.synchronize { measure(code, migration) }
  end

  def measure(code, migration)
    out = nil
    ActiveRecord::Base.connection_pool.with_connection do |conn|
      conn.transaction(requires_new: true) do
        if migration
          conn.execute(migration)
          conn.execute("ANALYZE fuel_entries")
        end
        statements, records, result = capture { eval(code, TOPLEVEL_BINDING.dup) }
        out = report(conn, statements, records, result)
        # The sample migration must never outlive the run.
        raise ActiveRecord::Rollback
      end
    end
    out
  end

  def capture
    statements = []
    records = 0
    sql = lambda do |*, payload|
      statements << payload[:sql] unless %w[SCHEMA TRANSACTION].include?(payload[:name]) || payload[:cached]
    end
    inst = ->(*, payload) { records += payload[:record_count] }
    result = nil
    ActiveSupport::Notifications.subscribed(sql, "sql.active_record") do
      ActiveSupport::Notifications.subscribed(inst, "instantiation.active_record") do
        ActiveRecord::Base.uncached { result = yield.as_json }
      end
    end
    [statements.grep(/\A\s*SELECT/i), records, result]
  end

  def report(conn, statements, records, result)
    explained = statements.first(MAX_EXPLAINS).map do |s|
      json = conn.select_value("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) #{s}")
      json = JSON.parse(json) if json.is_a?(String)
      top = json.first
      scans = scan_nodes(top["Plan"])
      { sql: s, ms: top["Execution Time"], rows_read: scans.sum { |n| n[:rows] }, scans: scans }
    end
    seq = explained.flat_map { |e| e[:scans] }.select { |n| n[:type] == "Seq Scan" }.max_by { |n| n[:rows] }
    measured = {
      "queries" => statements.size,
      "records" => records,
      "rows_read" => explained.sum { |e| e[:rows_read] },
      "seq_scan" => seq ? seq[:rows] : 0
    }
    checks = BUDGETS.map do |key, budget|
      { key: key, label: LABELS[key], value: measured[key], budget: budget, ok: measured[key] <= budget }
    end
    shapes = statements.map { |s| shape(s) }.tally
    repeated_shape, times = shapes.max_by { |_, n| n }
    worst = if times && times > 1 && statements.size > BUDGETS["queries"]
      explained.find { |e| shape(e[:sql]) == repeated_shape }
    else
      explained.max_by { |e| e[:rows_read] }
    end
    plan = worst && conn.select_values("EXPLAIN (ANALYZE, BUFFERS) #{worst[:sql]}").join("\n")
    {
      passed: checks.all? { |c| c[:ok] },
      checks: checks,
      sql: worst && worst[:sql],
      repeated: times.to_i > 1 ? times : nil,
      plan: plan,
      seq_table: seq && seq[:rows] > BUDGETS["seq_scan"] ? seq[:table] : nil,
      db_ms: explained.sum { |e| e[:ms] }.round(2),
      result: result
    }
  end

  def shape(sql) = sql.gsub(/'[^']*'|\b\d+\b/, "?")

  def scan_nodes(node)
    mine = []
    if node["Relation Name"] || node["Node Type"] == "Bitmap Index Scan"
      loops = node["Actual Loops"].to_i
      rows = node["Actual Rows"].to_f + node["Rows Removed by Filter"].to_f + node["Rows Removed by Index Recheck"].to_f
      if node["Relation Name"]
        mine << { type: node["Node Type"], table: node["Relation Name"], rows: (rows * loops).round }
      end
    end
    mine + Array(node["Plans"]).flat_map { |p| scan_nodes(p) }
  end

  def failed_keys(result) = result[:checks].reject { |c| c[:ok] }.map { |c| c[:key] }

  # Every sample is labelled with the rule it should trip (or none); every fix must pass and return the same answer.
  def evaluate
    rows = Changes::ALL.map do |c|
      head = run(c, :head)
      row = { id: c.id, number: c.number, title: c.title, expected: c.expect || "pass",
              got: head[:passed] ? "pass" : failed_keys(head).join(", ") }
      row[:head_ok] = c.expect ? failed_keys(head).include?(c.expect) : head[:passed]
      if c.fix
        fixed = run(c, :fix)
        row[:fix_passes] = fixed[:passed]
        row[:same_answer] = fixed[:result] == head[:result]
      end
      row
    end
    ok = rows.all? { |r| r[:head_ok] && r.fetch(:fix_passes, true) && r.fetch(:same_answer, true) }
    { ok: ok, rows: rows }
  end

  def comment(change, res)
    lines = ["Query gate: #{res[:passed] ? 'PASS' : 'FAIL'} for ##{change.number} #{change.title} (#{change.endpoint})", ""]
    res[:checks].each { |c| lines << "- #{c[:ok] ? 'ok  ' : 'OVER'} #{c[:label]}: #{c[:value]} (budget #{c[:budget]})" }
    unless res[:passed]
      lines.push("", "Worst query#{res[:repeated] ? " (shape ran #{res[:repeated]} times)" : ''}:", "```sql", res[:sql], "```",
                 "```", res[:plan], "```")
      lines.push("Suggested fix: #{change.fix_note}") if change.fix_note
    end
    lines.join("\n")
  end
end
