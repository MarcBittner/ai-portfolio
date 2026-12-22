# The charge code in production today. Amounts are integers in the currency's minor unit.
class Charge
  FEE_BPS = 800

  def self.call(marina, nights:, length_ft:)
    new(marina, nights, length_ft).call
  end

  def initialize(marina, nights, length_ft)
    @marina = marina
    @nights = nights
    @length_ft = length_ft
  end

  attr_reader :marina, :nights, :length_ft

  def call
    lines(dock: dock, discount: 0, tax: tax_on(dock))
  end

  private

  def dock
    marina.rate_per_foot_night * length_ft * nights
  end

  def tax_on(amount)
    exact = Rational(amount * marina.tax_bps, 10_000)
    # Florida marinas have always had tax cut off at the cent, not rounded.
    marina.region == "Florida" ? exact.floor : exact.round
  end

  def fee_on(amount)
    Rational(amount * FEE_BPS, 10_000).round
  end

  def lines(dock:, discount:, tax:, boater_total: dock - discount + tax, fee: fee_on(dock - discount))
    { dock: dock, discount: discount, tax: tax, boater_total: boater_total,
      platform_fee: fee, marina_payout: boater_total - fee }
  end
end
