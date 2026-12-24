class Desk < ApplicationRecord
  ERP_MODES = {
    "ok" => "ERP accepts",
    "lost_reply" => "ERP saves, reply is lost",
    "down" => "ERP down for two tries",
    "closed" => "ERP rejects: period closed"
  }.freeze
  KEEP = 200

  has_many :invoices
  has_many :payments
  has_many :erp_syncs
  has_many :erp_receipts
  has_many :audit_events
  has_many :ledger_entries

  def self.open!
    desk = create!(token: SecureRandom.hex(16))
    SampleData.load!(desk)
    where(id: order(id: :desc).offset(KEEP).pluck(:id)).delete_all
    desk
  end

  def log!(actor, message, payment = nil)
    audit_events.create!(actor:, message: message.truncate(250), payment_id: payment&.id)
  end
end
