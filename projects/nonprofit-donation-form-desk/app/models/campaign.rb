class Campaign < ApplicationRecord
  has_many :donations
  has_many :recurring_plans

  def to_param = slug
  def raised_cents = donations.succeeded.sum(:amount_cents)
end
