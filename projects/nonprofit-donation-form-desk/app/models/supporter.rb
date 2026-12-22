class Supporter < ApplicationRecord
  has_many :donations
  has_many :recurring_plans

  normalizes :email, with: ->(e) { e.strip.downcase }
end
