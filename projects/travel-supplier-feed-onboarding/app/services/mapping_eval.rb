# Offline, deterministic: scores the header-rules baseline on labelled feeds. The model path
# is judged live on the import page; its output is always re-validated by MappingValidator.
class MappingEval
  HOLDOUT = [
    { name: "rail", columns: ["Ticket Ref", "Passenger Name", "Departure Date", "Fare Total", "Agent Commission", "Ccy"],
      expected: { "ref" => "Ticket Ref", "traveler" => "Passenger Name", "start_on" => "Departure Date", "gross" => "Fare Total", "commission" => "Agent Commission", "currency" => "Ccy" } },
    { name: "car-rental", columns: ["Reservation", "Driver", "Pick-up", "Rental Price", "Commission Amount", "Currency Code"],
      expected: { "ref" => "Reservation", "traveler" => "Driver", "start_on" => "Pick-up", "gross" => "Rental Price", "commission" => "Commission Amount", "currency" => "Currency Code" } },
    { name: "villa", columns: %w[id guest_name arrival total_amount payout currency],
      expected: { "ref" => "id", "traveler" => "guest_name", "start_on" => "arrival", "gross" => "total_amount", "commission" => "payout", "currency" => "currency" } },
    { name: "cruise-alt (hard)", columns: ["Locator", "Lead Pax", "Cruise Date", "Fare", "Your Earnings", "Ccy"],
      expected: { "ref" => "Locator", "traveler" => "Lead Pax", "start_on" => "Cruise Date", "gross" => "Fare", "commission" => "Your Earnings", "currency" => "Ccy" } }
  ].freeze

  GATE = 40 # of 42 fields: measured baseline, must not regress

  Row = Struct.new(:name, :correct, :total, :misses, keyword_init: true)

  def self.feeds
    FeedSample::ALL.map { |s| { name: s.key, columns: FeedSample.columns(s), expected: s.expected } } + HOLDOUT
  end

  def self.run
    feeds.map do |feed|
      got = MappingRules.map(feed[:columns])
      misses = feed[:expected].reject { |f, col| got[f] == col }.keys
      Row.new(name: feed[:name], correct: feed[:expected].size - misses.size, total: feed[:expected].size, misses: misses)
    end
  end

  def self.score(rows = run) = rows.sum(&:correct)
  def self.total(rows = run) = rows.sum(&:total)
  def self.passes?(rows = run) = score(rows) >= GATE
end
