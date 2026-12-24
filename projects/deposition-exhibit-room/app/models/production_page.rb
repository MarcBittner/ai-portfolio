class ProductionPage < ApplicationRecord
  PAGES = 20_000
  CUSTODIANS = [ "Alvarez", "Delmar dispatch", "Delmar sales", "Harbor Point accounting", "Site foreman" ].freeze
  WORDS = %w[steel delivery crane schedule invoice crew drawing revision mill tonnage beam column anchor bolt inspection
             weather permit concrete pour freight truck gate receipt payment retainage submittal approval erection
             weld galvanized shipment estimate meeting minutes safety hoist foundation deck joist girder].freeze
  # Rare phrases planted at fixed intervals so a search has something to find.
  PLANTED = { 1_700 => "Hold off telling them until the second mill answers.",
              950 => "Written notice of delay was not sent.",
              410 => "Liquidated damages accrue from the delivery date." }.freeze

  Result = Struct.new(:hits, :total, :index_ms, :scan_ms, keyword_init: true)

  def self.fill!(count = PAGES)
    cases = PLANTED.map { |every, line| "CASE WHEN n % #{every} = 0 THEN ' ' || #{connection.quote(line)} ELSE '' END" }
    list = ->(values) { "ARRAY[#{values.map { connection.quote(_1) }.join(',')}]" }
    connection.execute(<<~SQL)
      SELECT setseed(0.42);
      INSERT INTO production_pages (bates, custodian, body)
      SELECT 'PX-' || lpad(n::text, 6, '0'),
             (#{list.(CUSTODIANS)})[1 + floor(random() * #{CUSTODIANS.size})::int],
             (SELECT string_agg((#{list.(WORDS)})[1 + floor(random() * #{WORDS.size})::int], ' ')
                FROM generate_series(1, 60 + n % 7)) || '.' || #{cases.join(' || ')}
        FROM generate_series(1, #{count.to_i}) AS n;
      ANALYZE production_pages;
    SQL
  end

  def self.matching(query) = where("words @@ websearch_to_tsquery('english', ?)", query)

  def self.search(query)
    matches = matching(query)
    hits = matches.order(:bates).limit(10).pluck(:bates, :custodian, Arel.sql(sanitize_sql([
      "ts_headline('english', body, websearch_to_tsquery('english', ?), 'StartSel=[[, StopSel=]], MaxWords=22, MinWords=10')", query
    ])))
    Result.new(hits: hits, total: matches.count, index_ms: timed(matches, use_index: true),
               scan_ms: timed(matches, use_index: false))
  end

  # SET LOCAL ends with the transaction, so the planner settings do not leak to the next request.
  def self.timed(relation, use_index:)
    ms = nil
    transaction(requires_new: true) do
      settings = use_index ? %w[enable_seqscan] : %w[enable_bitmapscan enable_indexscan]
      settings.each { connection.execute("SET LOCAL #{_1} = off") }
      plan = connection.select_value("EXPLAIN (ANALYZE, FORMAT JSON) #{relation.select('count(*)').to_sql}")
      plan = JSON.parse(plan) if plan.is_a?(String)
      ms = plan.first["Execution Time"]
      raise ActiveRecord::Rollback
    end
    ms
  end
end
