class SettlementRun < ApplicationRecord
  JOBS = { "old" => SettleOldJob, "fixed" => SettleIdempotentJob }.freeze
  SIZE = 20

  def self.create_for!(kind)
    ids = FuelPurchase.where(status: "pending").order(:id).limit(SIZE).pluck(:id)
    if ids.size < SIZE
      Schema.replenish!
      return create_for!(kind)
    end
    FuelPurchase.where(id: ids).update_all(status: "settling")
    [create!(kind: kind, size: ids.size), ids]
  end

  def self.finish_one!(id)
    update_counters(id, done: 1)
  end

  def double_charged
    LedgerEntry.where(run_id: id).group(:fuel_purchase_id).having("count(*) > 1").sum(:amount_cents)
  end

  def summary
    extra = double_charged
    { kind: kind, size: size, done: done, finished: done >= size,
      double_charged: extra.size, overcharged_cents: extra.values.sum / 2 }
  end
end
