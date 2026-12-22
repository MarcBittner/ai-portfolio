class Submission < ApplicationRecord
  STATUSES = %w[needs_review quoted declined bound].freeze

  has_many :quotes, -> { order(Arel.sql("premium_cents IS NULL, premium_cents")) }, dependent: :delete_all
  has_one :policy, dependent: :delete

  validates :business_name, :description, presence: true, length: { maximum: 500 }
  validates :state, inclusion: { in: ->(_) { Catalog.states } }
  validates :annual_revenue, numericality: { only_integer: true, greater_than: 0, less_than: 100_000_000 }
  validates :years_in_business, :prior_claims, numericality: { only_integer: true, in: 0..200 }
  validates :status, inclusion: { in: STATUSES }
  validates :class_code, inclusion: { in: ->(_) { Catalog.classes.keys } }, allow_nil: true

  def insight_record = Insight.new(**insight.symbolize_keys)
  def offered = quotes.select(&:offered?)
end
