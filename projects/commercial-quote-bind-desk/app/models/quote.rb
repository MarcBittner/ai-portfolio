class Quote < ApplicationRecord
  VALID_DAYS = 30

  belongs_to :submission

  def offered? = premium_cents.present?
  def expired? = offered? && expires_on < Date.current
end
