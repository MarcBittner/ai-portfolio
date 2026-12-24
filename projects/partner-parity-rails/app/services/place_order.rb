# Reserve and charge inside one transaction, holding a row lock on the stock line,
# so two buyers can never both get the last one and a replayed order is never charged twice.
class PlaceOrder
  def self.call(number:, sku:, quantity:)
    result = Order.transaction do
      item = StockItem.lock.find_by(sku: sku)
      next :unknown_sku unless item
      next :duplicate if Order.exists?(number: number)

      order = Order.create!(number: number, sku: sku, quantity: quantity)
      if item.available < quantity
        order.refused!
        next :refused_no_stock
      end

      item.increment!(:reserved, quantity)
      order.charged_cents = Product.find_by!(sku: sku).price_cents * quantity
      order.paid!
      :reserved
    end
    Outbound.availability(sku) if result == :reserved
    Simulator.warehouse_accepts(number) if result == :reserved
    result
  rescue ActiveRecord::RecordNotUnique
    :duplicate
  end
end
