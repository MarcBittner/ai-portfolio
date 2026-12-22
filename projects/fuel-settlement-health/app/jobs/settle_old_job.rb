class SettleOldJob
  include Sidekiq::Job
  sidekiq_options queue: "settlement", retry: 3
  sidekiq_retry_in { 1 }

  def perform(purchase_id, run_id, attempt = nil)
    attempt ||= LedgerEntry.where(fuel_purchase_id: purchase_id, run_id: run_id).count
    purchase = FuelPurchase.find(purchase_id)
    LedgerEntry.create!(fuel_purchase: purchase, run_id: run_id, amount_cents: purchase.total_cents)
    Carrier.update_counters(purchase.carrier_id, balance_cents: -purchase.total_cents)
    CardNetwork.capture!(purchase_id, attempt)
    purchase.update!(status: "settled")
    SettlementRun.finish_one!(run_id)
  end
end
