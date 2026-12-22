class FuelPurchase < ApplicationRecord
  belongs_to :carrier
  has_many :ledger_entries

  scope :statement, ->(carrier_id) { where(carrier_id: carrier_id, status: "settled").order(purchased_at: :desc).limit(25) }
end
