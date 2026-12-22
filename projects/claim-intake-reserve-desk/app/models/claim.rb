class Claim < ApplicationRecord
  belongs_to :policy
  belongs_to :adjuster
  has_many :diaries
  has_many :payments
  has_many :events

  def pending_cents = payments.select { |p| p.status == "pending_approval" }.sum(&:amount_cents)
  def available_cents = reserve_cents - paid_cents - pending_cents
end
