# One carrier's appetite and price for one risk. A new carrier is a catalog entry, not new code.
class Rating
  Result = Data.define(:premium_cents, :breakdown, :decline_reason)

  def initialize(carrier, rules = Catalog.underwriting)
    @carrier = carrier
    @rules = rules
  end

  def call(submission)
    reason = decline_reason(submission)
    return Result.new(premium_cents: nil, breakdown: [], decline_reason: reason) if reason

    price(submission)
  end

  private

  def decline_reason(s)
    min_years = @rules.dig(s.class_code, "minimum_years")
    if !@carrier["rates_per_thousand"].key?(s.class_code) then "Does not write this class: #{Catalog.label(s.class_code)}."
    elsif !@carrier["state_factors"].key?(s.state) then "Does not write business in #{s.state}."
    elsif s.prior_claims > @rules["max_prior_claims"] then "More than #{@rules['max_prior_claims']} prior claims."
    elsif s.annual_revenue > @rules["max_revenue"] then "Revenue is above the small business limit."
    elsif min_years && s.years_in_business < min_years then "Needs #{min_years} years in business."
    end
  end

  def price(s)
    rate = @carrier["rates_per_thousand"].fetch(s.class_code)
    base = (BigDecimal(rate.to_s) * s.annual_revenue / 1000 * 100).round
    lines = [ [ "Base: $#{rate} per $1,000 of revenue", base ] ]
    total = factors(s).reduce(base) do |running, (name, factor)|
      adjusted = (running * BigDecimal(factor.to_s)).round
      lines << [ "#{name} x #{factor}", adjusted - running ] unless factor == 1
      adjusted
    end
    minimum = @carrier["minimum_premium"] * 100
    lines << [ "Raised to the minimum premium", minimum - total ] if total < minimum
    Result.new(premium_cents: [ total, minimum ].max, breakdown: lines, decline_reason: nil)
  end

  def factors(s)
    [
      [ "#{s.state} state factor", @carrier["state_factors"].fetch(s.state) ],
      [ "Prior claims", 1 + 0.15 * s.prior_claims ],
      [ "New business (under 3 years)", s.years_in_business < 3 ? 1.1 : 1 ]
    ].map { |name, f| [ name, f.round(2) ] }
  end
end
