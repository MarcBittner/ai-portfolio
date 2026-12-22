module Changes
  # European list prices already contain VAT, so the boater pays the list price.
  class EuroVatByCurrency < Charge
    def call
      return super unless marina.currency == "EUR"

      vat = Rational(dock * marina.tax_bps, 10_000 + marina.tax_bps).round
      lines(dock: dock - vat, discount: 0, tax: vat)
    end
  end
end
