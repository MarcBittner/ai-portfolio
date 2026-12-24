# Two marketplace orders for the last bag, placed at the same moment from two threads.
class LastItemRace
  def self.call(sku = "BAG-01")
    item = StockItem.find_by!(sku: sku)
    shelf = item.reserved + 1
    record = Simulator.set_shelf(sku, shelf)
    Ingest.call("warehouse", "stock", sku, record.version, record.data)
    PartnerEvent.where(partner: "warehouse", pushed: false, key: sku).update_all(pushed: true)

    numbers = Array.new(2) { Simulator.marketplace_order(sku) }
    PartnerEvent.where(partner: "marketplace", key: numbers).update_all(pushed: true)
    gate = Queue.new
    threads = numbers.map do |number|
      Thread.new do
        gate.pop
        Rails.application.executor.wrap { PlaceOrder.call(number: number, sku: sku, quantity: 1) }
      end
    end
    2.times { gate << true }
    results = ActiveSupport::Dependencies.interlock.permit_concurrent_loads { threads.map(&:value) }
    JournalEntry.note("checkout", "last #{sku}: " + numbers.zip(results).map { |n, r| "#{n} #{r.to_s.tr('_', ' ')}" }.join(", "))
    results
  end
end
