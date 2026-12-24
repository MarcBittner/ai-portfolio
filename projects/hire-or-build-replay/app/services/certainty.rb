# How bad could the true rate be, given what was seen? One-sided 95 % Clopper-Pearson limit.
module Certainty
  CONFIDENCE = 0.95

  def self.worst_rate(wrong, seen)
    return 1.0 if seen.zero? || wrong >= seen

    low, high = 0.0, 1.0
    60.times do
      mid = (low + high) / 2
      at_most(wrong, seen, mid) > 1 - CONFIDENCE ? low = mid : high = mid
    end
    high
  end

  # Cases in a row without a difference before the limit drops to the rate that is accepted.
  def self.clean_run_needed(rate)
    (Math.log(1 - CONFIDENCE) / Math.log(1 - rate)).ceil
  end

  def self.at_most(wrong, seen, rate)
    log_choose = 0.0
    (0..wrong).sum do |k|
      log_choose += Math.log((seen - k + 1.0) / k) if k.positive?
      Math.exp(log_choose + k * Math.log(rate) + (seen - k) * Math.log(1 - rate))
    end
  end
  private_class_method :at_most
end
