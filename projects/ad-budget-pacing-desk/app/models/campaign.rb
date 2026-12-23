class Campaign < ApplicationRecord
  PACINGS = %w[even asap].freeze

  has_one :spend_total
  has_many :impressions

  validates :daily_budget_micros, numericality: { greater_than_or_equal_to: 0, less_than_or_equal_to: 100_000 * 1_000_000 }
  validates :frequency_cap, numericality: { only_integer: true, greater_than: 0, less_than_or_equal_to: 100 }
  validates :pacing, inclusion: { in: PACINGS }

  # The most this campaign may have spent by the end of the given hour.
  def allowed_micros(hour)
    return daily_budget_micros if pacing == "asap"

    daily_budget_micros * (hour.clamp(0, 23) + 1) / 24
  end
end
