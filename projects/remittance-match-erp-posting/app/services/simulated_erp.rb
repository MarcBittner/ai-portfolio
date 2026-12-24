# Stand-in for the customer's ERP. A receipt is looked up by our external id before it is created.
class SimulatedErp
  class Timeout < StandardError; end
  class Rejected < StandardError; end

  def self.create_receipt!(desk, external_id:, amount_cents:, attempt:)
    existing = desk.erp_receipts.find_by(external_id:)
    return ["CR-#{existing.id}", true] if existing

    case desk.erp_mode
    when "down" then raise Timeout, "ERP did not answer" if attempt <= 2
    when "closed" then raise Rejected, "Accounting period is closed"
    end
    receipt = desk.erp_receipts.create!(external_id:, amount_cents:)
    raise Timeout, "Connection dropped before the reply arrived" if desk.erp_mode == "lost_reply" && attempt == 1

    ["CR-#{receipt.id}", false]
  end
end
