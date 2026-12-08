class OpsEvent < ApplicationRecord
  def self.record(kind, message, detail = nil)
    create!(kind: kind, message: message, detail: detail&.to_json)
  end
end
