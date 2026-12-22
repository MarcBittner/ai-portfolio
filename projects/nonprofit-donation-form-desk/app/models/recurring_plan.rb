class RecurringPlan < ApplicationRecord
  CADENCES = { "monthly" => 1.month, "yearly" => 1.year }.freeze

  belongs_to :supporter
  belongs_to :campaign
  has_many :donations
  has_secure_token :token

  scope :active, -> { where(status: "active") }

  def active? = status == "active"
end
