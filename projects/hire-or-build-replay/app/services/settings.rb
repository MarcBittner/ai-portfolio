class Settings
  ENGINEER_HOUR = 90
  RANGES = {
    people: ["People on the team", 1, 200], case_hours: ["Case hours each, a week", 1, 60],
    growth: ["Growth of cases a month, %", 0, 50], tolerance: ["Accepted rate of wrong actions, %", 0.5, 50],
    approve_minutes: ["Minutes to approve one case", 0, 60], fix_minutes: ["Minutes to fix a wrong action", 0, 600],
    limit: ["Highest amount the tool may handle, $", 0, 100_000], hire_cost: ["Cost of the hire a year, $", 1_000, 1_000_000],
    build_days: ["Days to build the tool", 0, 400], upkeep_hours: ["Hours of upkeep a week", 0, 80]
  }.freeze

  attr_reader :stops, *RANGES.keys

  def self.parse(ask, given) = new(ask, given)

  def initialize(ask, given)
    raise InvalidInput, "The settings must be a list of names and values." unless given.is_a?(Hash)

    RANGES.each do |key, (label, low, high)|
      value = given.key?(key.to_s) ? number(label, given[key.to_s]) : ask.defaults.fetch(key)
      raise InvalidInput, "#{label}: enter a number from #{low} to #{high}." unless value.between?(low, high)

      instance_variable_set(:"@#{key}", value)
    end
    known = ask.tool::STOPS.map(&:key)
    @stops = Array(given["stops"]).map(&:to_s).uniq
    unknown = @stops - known
    raise InvalidInput, "Unknown stop: #{unknown.first.truncate(40)}." if unknown.any?

    @stops = known & @stops
  end

  # Names the rule a replay was run with, so a later change to it can be seen.
  def signature = "#{stops.join('.')}~#{format('%g', limit)}"

  def capacity = people * case_hours

  def tool_cost = ((build_days * 8 + upkeep_hours * 52) * ENGINEER_HOUR).round

  def to_h = RANGES.keys.to_h { [_1, public_send(_1)] }.merge(stops:)

  private

  def number(label, value)
    parsed = value.is_a?(Numeric) ? value : Float(value.to_s.strip, exception: false)
    raise InvalidInput, "#{label}: enter a number." if parsed.nil? || !parsed.to_f.finite?

    parsed
  end
end
