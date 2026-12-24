class LedgerEntry < ApplicationRecord
  belongs_to :payment
  belongs_to :invoice, optional: true
end
