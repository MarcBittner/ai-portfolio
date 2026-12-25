# A tool is a rule that may act, plus stops that make it hand the case to a person instead.
class CaseTool
  Stop = Data.define(:key, :label, :why, :test)
  Decision = Data.define(:action, :reason, :stop) do
    def acted? = action != "hand over"
  end

  attr_reader :limit, :stops_on

  def initialize(stops_on:, limit:)
    @stops_on = stops_on
    @limit = limit
  end

  def self.stop(key) = self::STOPS.find { _1.key == key }

  def decide(message, facts, wants_more: self.class.reads_more?(message))
    self.class::STOPS.each do |stop|
      next unless stops_on.include?(stop.key)

      return hand_over(stop.why, stop.key) if stop.test.call(facts, wants_more)
    end
    value = facts[self.class::VALUE]
    return hand_over("#{self.class.dollars(value)} is over the limit of #{self.class.dollars(limit)}", "limit") if value > limit

    act(facts)
  end

  def self.reads_more?(message) = self::MORE.match?(message.to_s)
  def self.more_quote(message) = message.to_s[self::MORE]

  def self.dollars(value)
    whole = value.round.to_s.reverse.scan(/\d{1,3}/).join(",").reverse
    "$#{whole}"
  end

  private

  def hand_over(reason, stop) = Decision.new("hand over", reason, stop)
end
