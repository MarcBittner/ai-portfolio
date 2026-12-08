require "bigdecimal"

module Normalizer
  class Invalid < StandardError; end

  def self.cents(value, column)
    str = value.to_s.strip.delete(" ")
    raise Invalid, "missing amount" if str.empty?
    return (Integer(str, exception: false) or raise Invalid, "bad amount '#{value}'") if column.to_s.match?(/minor|cents/i)

    str = decimal_comma?(str) ? str.delete(".").tr(",", ".") : str.delete(",")
    raise Invalid, "bad amount '#{value}'" unless str.match?(/\A-?\d+(\.\d+)?\z/)

    (BigDecimal(str) * 100).round.to_i
  end

  def self.decimal_comma?(str)
    return str.rindex(",") > str.rindex(".") if str.include?(",") && str.include?(".")

    str.match?(/,\d{1,2}\z/)
  end

  def self.date(value)
    str = value.to_s.strip
    raise Invalid, "missing date" if str.empty?

    case str
    when %r{\A(\d{4})-(\d{2})-(\d{2})\z} then Date.new($1.to_i, $2.to_i, $3.to_i)
    when %r{\A(\d{1,2})/(\d{1,2})/(\d{4})\z} then Date.new($3.to_i, $1.to_i, $2.to_i)
    when %r{\A(\d{1,2})\.(\d{1,2})\.(\d{4})\z} then Date.new($3.to_i, $2.to_i, $1.to_i)
    else raise Invalid, "unrecognised date '#{str}'"
    end
  rescue Date::Error
    raise Invalid, "impossible date '#{str}'"
  end

  def self.format_cents(cents, currency = nil)
    sign = cents.negative? ? "-" : ""
    whole, frac = cents.abs.divmod(100)
    "#{sign}#{whole.to_s.reverse.scan(/\d{1,3}/).join(",").reverse}.#{format('%02d', frac)}#{currency ? " #{currency}" : ''}"
  end
end
