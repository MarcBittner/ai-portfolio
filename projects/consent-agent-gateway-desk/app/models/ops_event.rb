class OpsEvent < ApplicationRecord
  def self.record(kind, detail, agent: nil) = create!(kind: kind, agent: agent, detail: detail.to_s.first(300))
end
