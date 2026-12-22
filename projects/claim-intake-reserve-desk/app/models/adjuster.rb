class Adjuster < ApplicationRecord
  has_many :claims

  def licensed_in?(state) = licensed_states.split(",").include?(state)
end
