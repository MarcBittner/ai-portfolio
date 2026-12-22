module Changes
  class LongStayDiscountBalanced < Charge
    def call
      return super if nights < 28

      off = Rational(dock, 10).round
      lines(dock: dock, discount: off, tax: tax_on(dock - off))
    end
  end
end
