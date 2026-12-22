# The same supporter table built two ways, with the SQL statements counted as they run.
class QueryReport
  Row = Struct.new(:name, :gifts, :lifetime_cents, :monthly, keyword_init: true)
  Run = Struct.new(:rows, :queries, :ms, :sample_sql, keyword_init: true)
  LIMIT = 25

  def self.naive = measure do
    Supporter.order(:id).limit(LIMIT).map do |s|
      gifts = s.donations.succeeded
      Row.new(name: s.name, gifts: gifts.count, lifetime_cents: gifts.sum(:amount_cents),
              monthly: s.recurring_plans.active.where(cadence: "monthly").exists?)
    end
  end

  def self.joined = measure do
    Supporter.order(:id).limit(LIMIT)
             .left_joins(:donations)
             .group("supporters.id")
             .pluck(
               "supporters.name",
               Arel.sql("COUNT(donations.id) FILTER (WHERE donations.status = 'succeeded')"),
               Arel.sql("COALESCE(SUM(donations.amount_cents) FILTER (WHERE donations.status = 'succeeded'), 0)"),
               Arel.sql("EXISTS (SELECT 1 FROM recurring_plans p WHERE p.supporter_id = supporters.id AND p.status = 'active' AND p.cadence = 'monthly')")
             )
             .map { |name, gifts, cents, monthly| Row.new(name:, gifts:, lifetime_cents: cents, monthly:) }
  end

  def self.measure
    statements = []
    subscriber = lambda do |*, payload|
      statements << payload[:sql] unless %w[SCHEMA TRANSACTION].include?(payload[:name])
    end
    started = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    rows = ActiveSupport::Notifications.subscribed(subscriber, "sql.active_record") do
      ActiveRecord::Base.uncached { yield }
    end
    ms = ((Process.clock_gettime(Process::CLOCK_MONOTONIC) - started) * 1000).round(1)
    Run.new(rows:, queries: statements.size, ms:, sample_sql: statements.last)
  end
end
