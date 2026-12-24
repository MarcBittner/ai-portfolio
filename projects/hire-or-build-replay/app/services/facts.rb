# The case facts a rule reads, checked the same way for a log row and for a single case.
module Facts
  YES = %w[true yes y 1].freeze
  NO = ["false", "no", "n", "0", ""].freeze

  def self.parse(ask, given, prefix = "")
    facts = ask.tool::FACTS.to_h { |name, type| [name, value(name, type, given[name], prefix)] }
    raise InvalidInput, "#{prefix}clicks_promised must be more than 0." if facts["clicks_promised"]&.zero?

    facts
  end

  def self.value(name, type, raw, prefix)
    text = raw.to_s.strip
    case type
    when :flag
      return true if YES.include?(text.downcase)
      return false if NO.include?(text.downcase)

      raise InvalidInput, "#{prefix}#{name} must be yes or no."
    when :money
      number = Float(text.delete("$,"), exception: false)
      return number if number&.between?(0, 1_000_000)

      raise InvalidInput, "#{prefix}#{name} must be an amount from 0 to 1,000,000."
    else
      number = Integer(text, 10, exception: false)
      return number if number&.between?(0, 10_000_000)

      raise InvalidInput, "#{prefix}#{name} must be a whole number, 0 or more."
    end
  end
end
