class OpsEvent < ApplicationRecord
  def self.record(kind, detail) = create!(kind: kind, detail: detail.to_s.first(300))
end
