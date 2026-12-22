module QueryPlan
  CARRIER_ID = 7
  INDEX = "idx_fuel_purchases_statement".freeze
  ADD_INDEX = "CREATE INDEX CONCURRENTLY IF NOT EXISTS #{INDEX} ON fuel_purchases (carrier_id, status, purchased_at DESC)".freeze

  def self.sql
    FuelPurchase.statement(CARRIER_ID).to_sql
  end

  def self.measure
    conn = ActiveRecord::Base.connection
    raw = conn.select_value("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) #{sql}")
    plan = (raw.is_a?(String) ? JSON.parse(raw) : raw).first
    nodes = walk(plan["Plan"])
    {
      ms: plan["Execution Time"].round(2),
      pages: plan["Plan"]["Shared Hit Blocks"].to_i + plan["Plan"]["Shared Read Blocks"].to_i,
      seq_scan: nodes.any? { |n| n["Node Type"].end_with?("Seq Scan") },
      discarded: nodes.sum { |n| n["Rows Removed by Filter"].to_i * n["Actual Loops"].to_i },
      steps: nodes.map { |n| [n["Node Type"], n["Index Name"] || n["Relation Name"]].compact.join(" on ") },
      indexed: conn.index_exists?(:fuel_purchases, nil, name: INDEX)
    }
  end

  def self.add_index!
    ActiveRecord::Base.connection.execute(ADD_INDEX)
  end

  def self.walk(node)
    [node] + Array(node["Plans"]).flat_map { |child| walk(child) }
  end
end
