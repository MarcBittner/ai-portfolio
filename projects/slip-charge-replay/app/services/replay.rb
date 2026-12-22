# Runs every past booking through a proposed calculator and compares it with the ledger.
class Replay
  EXAMPLES = 25

  def self.call(change, scope = Reservation.includes(:marina).order(:id))
    new(change, scope).call
  end

  def initialize(change, scope)
    @change = change
    @calculator = change.calculator.constantize
    @scope = scope
  end

  def call
    rows = @scope.map { |r| compare(r) }
    moved = rows.select { |row| row[:diff].any? }
    outside = moved.reject { |row| row[:allowed] }
    unbalanced = rows.reject { |row| row[:balanced] }
    { replayed: rows.size, changed: moved.size, expected: moved.size - outside.size,
      unexpected: outside.size, unbalanced: unbalanced.size,
      passed: outside.empty? && unbalanced.empty?,
      totals: totals(rows),
      examples: (unbalanced + outside + moved).uniq.first(EXAMPLES).map { |row| row.except(:before, :after) } }
  end

  private

  def compare(res)
    before = Change::COLUMNS.index_with { |c| res[c] }
    after = @calculator.call(res.marina, nights: res.nights, length_ft: res.length_ft)
    diff = Change::COLUMNS.filter_map { |c| [c, [before[c], after[c]]] if before[c] != after[c] }.to_h
    allowed = diff.empty? || (@change.allows?(res) && (diff.keys - @change.columns).empty?)
    { reference: res.reference, marina: res.marina.name, region: res.marina.region, currency: res.marina.currency,
      nights: res.nights, diff: diff, allowed: allowed, balanced: balanced?(after), before: before, after: after }
  end

  def balanced?(line)
    line[:boater_total] == line[:dock] - line[:discount] + line[:tax] &&
      line[:boater_total] == line[:platform_fee] + line[:marina_payout]
  end

  # Currencies are never added together.
  def totals(rows)
    rows.group_by { |row| row[:currency] }.sort.map do |currency, group|
      { currency: currency,
        columns: %i[boater_total tax platform_fee marina_payout].map do |c|
          { column: c, before: group.sum { |row| row[:before][c] }, after: group.sum { |row| row[:after][c] } }
        end }
    end
  end
end
