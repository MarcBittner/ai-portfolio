# Ledger against ERP, payment by payment.
class Reconciliation
  def initialize(desk)
    @desk = desk
  end

  def cash_posted = @desk.ledger_entries.where(account: "cash").sum(:debit_cents)
  def cash_in_erp = @desk.erp_receipts.sum(:amount_cents)
  def balanced? = @desk.ledger_entries.sum(:debit_cents) == @desk.ledger_entries.sum(:credit_cents)

  def missing
    known = @desk.erp_receipts.pluck(:external_id).to_set
    @desk.payments.where(status: "posted").reject { known.include?("pay-#{_1.id}") }
  end
end
