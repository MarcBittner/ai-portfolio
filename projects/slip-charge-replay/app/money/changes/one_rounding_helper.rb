module Changes
  class OneRoundingHelper < Charge
    private

    def money(rational)
      rational.round
    end

    def tax_on(amount)
      money(Rational(amount * marina.tax_bps, 10_000))
    end

    def fee_on(amount)
      money(Rational(amount * FEE_BPS, 10_000))
    end
  end
end
