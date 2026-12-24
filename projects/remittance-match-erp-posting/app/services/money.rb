module Money
  def self.format(cents)
    whole, frac = cents.abs.divmod(100)
    "#{"-" if cents.negative?}$#{whole.to_s.gsub(/(\d)(?=(\d{3})+\z)/, '\1,')}.#{frac.to_s.rjust(2, "0")}"
  end
end
