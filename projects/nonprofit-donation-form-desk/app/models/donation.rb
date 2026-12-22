class Donation < ApplicationRecord
  belongs_to :campaign
  belongs_to :supporter
  belongs_to :recurring_plan, optional: true

  scope :succeeded, -> { where(status: "succeeded") }

  def receipt_number = format("R-%06d", id)
end
