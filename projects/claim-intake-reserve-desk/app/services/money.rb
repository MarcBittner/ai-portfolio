module Money
  def self.format(cents) = ActiveSupport::NumberHelper.number_to_currency(BigDecimal(cents) / 100)
end
