# Compares canary and baseline error rates minute by minute.
module RollbackJudge
  MIN_REQUESTS = 200
  STREAK = 3
  FLOOR = 1.0

  # [canary requests, canary errors, baseline error %]
  SCENARIOS = {
    "bad_release" => ["Bad release: errors climb and stay up", [[420, 2, 0.4], [431, 3, 0.5], [415, 11, 0.4], [440, 17, 0.5], [428, 21, 0.4], [433, 24, 0.5]]],
    "one_blip" => ["One bad minute, then recovery", [[420, 2, 0.4], [431, 19, 0.5], [415, 2, 0.4], [440, 1, 0.5], [428, 2, 0.4], [433, 2, 0.5]]],
    "quiet_night" => ["3 a.m.: too little traffic to judge", [[31, 0, 0.4], [28, 2, 0.5], [22, 1, 0.4], [35, 2, 0.5], [19, 1, 0.4], [24, 1, 0.5]]]
  }.freeze

  Minute = Struct.new(:n, :requests, :errors, :rate, :threshold, :state, keyword_init: true)

  def self.judge(samples)
    streak = 0
    worst = 0
    minutes = samples.each_with_index.map do |(requests, errors, baseline), i|
      rate = (errors * 100.0 / requests).round(2)
      threshold = [baseline * 2, FLOOR].max.round(2)
      state = if requests < MIN_REQUESTS then "too few"
              elsif rate > threshold then "breach"
              else "ok"
              end
      streak = state == "breach" ? streak + 1 : 0
      worst = [worst, streak].max
      Minute.new(n: i + 1, requests:, errors:, rate:, threshold:, state:)
    end
    decision = if worst >= STREAK then "rollback"
               elsif minutes.count { |m| m.state != "too few" } < STREAK then "hold"
               else "promote"
               end
    { minutes:, decision:, streak: worst, peak: minutes.map(&:rate).max, breaches: minutes.count { |m| m.state == "breach" } }
  end

  SYSTEM = "Write a two-sentence release note for an on-call engineer. Use only the numbers given. Do not change the decision."

  def self.facts(result)
    "Decision: #{result[:decision]}. Minutes observed: #{result[:minutes].size}. Breaching minutes: #{result[:breaches]}. " \
      "Longest consecutive breach: #{result[:streak]}. Peak canary error rate: #{result[:peak]}%. Rollback needs #{STREAK} consecutive."
  end

  def self.unsupported_numbers(text, result)
    allowed = facts(result).scan(/\d+(?:\.\d+)?/).map(&:to_f)
    text.scan(/\d+(?:\.\d+)?/).reject { |n| allowed.include?(n.to_f) }
  end
end
