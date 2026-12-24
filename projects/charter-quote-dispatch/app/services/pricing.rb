# Cost first, then adjustments that each say why. The price never goes under the floor.
class Pricing
  MARGIN = 0.18
  FLOOR_MARGIN = 0.08
  OVERNIGHT = 1800
  SHORT_NOTICE = 0.08
  DEMAND_MAX = 0.20
  BACKHAUL_DISCOUNT = 0.10

  def initialize(spec, live:, ferry:, back:, departs_at:, arrives_at:, clock:, busy_share:, backhaul:)
    @spec = spec
    @live = live
    @ferry = ferry
    @back = back
    @departs_at = departs_at
    @arrives_at = arrives_at
    @clock = clock
    @busy_share = busy_share
    @backhaul = backhaul
  end

  def call
    lines = []
    add = ->(label, amount, why) { lines << { label: label, amount: amount.round, why: why } unless amount.round.zero? }
    add.call("Passenger flying", hours(@live) * rate, "#{hours(@live).round(1)} h at $#{rate} an hour")
    add.call("Positioning to pickup", hours(@ferry) * rate, "#{hours(@ferry).round(1)} h empty")
    add.call("Positioning afterwards", hours(@back) * rate, "#{hours(@back).round(1)} h empty")
    fees = (@ferry + @live + @back).sum { |leg| Catalog.airport(leg.to).landing_fee }
    add.call("Landing fees", fees, "every landing, fuel stops included")
    add.call("Crew overnight", OVERNIGHT, "arrives after the departure day") if @arrives_at.to_date > @departs_at.to_date
    cost = lines.sum { |l| l[:amount] }
    floor = (cost * (1 + FLOOR_MARGIN)).round

    add.call("Base margin", cost * MARGIN, "#{pct(MARGIN)} on cost")
    add.call("Fleet demand that day", cost * DEMAND_MAX * @busy_share, "#{pct(@busy_share)} of tails already sold")
    add.call("Short notice", cost * SHORT_NOTICE, "leaves within 48 hours") if @departs_at - @clock < 48.hours
    add.call("Empty leg match", -cost * BACKHAUL_DISCOUNT, "fills a leg that would have flown empty") if @backhaul

    price = lines.sum { |l| l[:amount] }
    add.call("Floor protection", floor - price, "never below cost plus #{pct(FLOOR_MARGIN)}") if price < floor
    { lines: lines, cost: cost, floor: floor, price: [price, floor].max }
  end

  private

  def rate = @spec[:hourly]
  def hours(legs) = legs.sum(&:hours)
  def pct(share) = "#{(share * 100).round}%"
end
