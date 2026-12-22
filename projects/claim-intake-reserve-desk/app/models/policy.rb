class Policy < ApplicationRecord
  has_many :claims

  def covers?(peril) = perils.split(",").include?(peril)
  def in_force_on?(date) = date.between?(effective_on, expires_on)
end
