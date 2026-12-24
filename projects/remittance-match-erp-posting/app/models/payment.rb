class Payment < ApplicationRecord
  belongs_to :desk
  has_one :erp_sync
  has_many :ledger_entries
end
