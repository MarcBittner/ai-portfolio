# Reads "Label: value" lines; anything it cannot read is reported, never guessed.
class LossReportReader
  FIELDS = { "policy" => :policy_number, "date of loss" => :loss_on, "cause" => :peril, "estimate" => :estimate_cents }.freeze

  PERILS = {
    "water" => /water|pipe|leak|burst/i,
    "fire" => /fire|smoke/i,
    "wind" => /wind|hail|storm/i,
    "theft" => /theft|stolen|break.?in/i,
    "flood" => /flood|surface water/i
  }.freeze

  Result = Data.define(:fields, :problems)

  def self.call(body)
    raw = body.each_line.filter_map do |line|
      label, value = line.split(":", 2)
      key = FIELDS[label.to_s.strip.downcase]
      [key, value.strip] if key && value.present?
    end.to_h

    problems = FIELDS.filter_map { |label, key| "no #{label} given" unless raw[key] }
    fields = { policy_number: raw[:policy_number]&.upcase }
    fields[:loss_on] = date(raw[:loss_on], problems)
    fields[:peril] = peril(raw[:peril], problems)
    fields[:estimate_cents] = cents(raw[:estimate_cents], problems)
    Result.new(fields:, problems:)
  end

  def self.date(text, problems)
    Date.iso8601(text) if text
  rescue Date::Error
    problems << "date of loss '#{text}' is not YYYY-MM-DD"
    nil
  end

  # "flood" is checked first because policies usually exclude it while covering other water damage.
  def self.peril(text, problems)
    return unless text

    name = PERILS["flood"].match?(text) ? "flood" : PERILS.find { |_, pattern| pattern.match?(text) }&.first
    problems << "cause '#{text}' does not match a known peril" unless name
    name
  end

  def self.cents(text, problems)
    return unless text

    number = text.delete("$, ")
    return (BigDecimal(number) * 100).to_i if number.match?(/\A\d+(\.\d{1,2})?\z/) && number.to_f.positive?

    problems << "estimate '#{text}' is not an amount"
    nil
  end
end
