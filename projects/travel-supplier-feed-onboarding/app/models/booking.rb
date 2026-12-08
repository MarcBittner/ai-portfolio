class Booking < ApplicationRecord
  belongs_to :import
  validates :ref, :supplier, :currency, presence: true
  validates :commission_cents, numericality: { greater_than_or_equal_to: 0 }
end
