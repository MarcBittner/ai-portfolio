class Policy < ApplicationRecord
  belongs_to :submission
  belongs_to :quote

  validates :number, :idempotency_key, presence: true
end
