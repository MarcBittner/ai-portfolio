module Changes
  class LongStayDiscount < Charge
    def call
      return super if nights < 28

      off = Rational(dock, 10).round
      charged = super
      charged.merge(discount: off, boater_total: charged[:boater_total] - off)
    end
  end
end
