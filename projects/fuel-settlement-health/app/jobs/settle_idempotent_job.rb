class SettleIdempotentJob
  include Sidekiq::Job
  sidekiq_options queue: "settlement", retry: 3
  sidekiq_retry_in { 1 }

  def perform(purchase_id, run_id, attempt = nil)
    purchase = FuelPurchase.find(purchase_id)
    key = "settle:#{run_id}:#{purchase_id}"
    first_try = false
    FuelPurchase.transaction do
      inserted = LedgerEntry.insert_all(
        [{ fuel_purchase_id: purchase_id, run_id: run_id, amount_cents: purchase.total_cents, idempotency_key: key }],
        unique_by: :idempotency_key
      )
      first_try = inserted.length == 1
      Carrier.update_counters(purchase.carrier_id, balance_cents: -purchase.total_cents) if first_try
    end
    CardNetwork.capture!(purchase_id, attempt || (first_try ? 0 : 1))
    purchase.update!(status: "settled")
    SettlementRun.finish_one!(run_id)
  end
end
