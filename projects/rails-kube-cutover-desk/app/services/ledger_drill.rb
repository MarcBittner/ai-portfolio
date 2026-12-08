# Runs a batch against a real table, kills it partway and reruns it from the start.
module LedgerDrill
  PAYMENTS = 200
  Report = Struct.new(:expected_count, :expected_cents, :posted_count, :posted_cents, :bank_calls, keyword_init: true) do
    def duplicates = posted_count - expected_count
    def ok? = duplicates.zero? && posted_cents == expected_cents
  end

  def self.run(keyed:, kill_after: 120)
    run_id = SecureRandom.hex(6)
    amounts = (1..PAYMENTS).map { |n| [n, 1_000 + (n * 7919) % 9_000] }
    calls = submit(run_id, amounts.first(kill_after), keyed) + submit(run_id, amounts, keyed)
    scope = LedgerEntry.where(run_id:)
    Report.new(expected_count: PAYMENTS, expected_cents: amounts.sum(&:last), posted_count: scope.count,
               posted_cents: scope.sum(:cents), bank_calls: calls).tap { scope.delete_all }
  end

  # insert_all skips rows that hit the unique index, which stands in for a bank honouring the key.
  def self.submit(run_id, amounts, keyed)
    rows = amounts.map { |n, cents| { run_id:, payment_no: n, cents:, idempotency_key: keyed ? "#{run_id}:#{n}" : nil } }
    LedgerEntry.insert_all(rows) if rows.any?
    rows.size
  end
end
