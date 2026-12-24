# The one path every change takes into our records, whether it was pushed to us or pulled by us.
# It is safe to run twice and safe to run out of order.
class Ingest
  def self.call(partner, kind, key, version, payload)
    mapping = Connectors.find(partner).inbound_mappings.fetch(kind)
    new(key, version, mapping.normalize(payload)).public_send(kind)
  end

  def initialize(key, version, attrs)
    @key = key
    @version = version
    @attrs = attrs
  end

  def product
    Product.transaction do
      record = Product.lock.find_by(sku: @key)
      next :stale if record && record.version >= @version

      (record || Product.new(sku: @key)).update!(@attrs.merge("version" => @version))
      StockItem.insert({ sku: @key }, unique_by: :sku)
      :applied
    end
  end

  def stock
    result = StockItem.transaction do
      StockItem.insert({ sku: @key }, unique_by: :sku)
      item = StockItem.lock.find_by!(sku: @key)
      next :stale if item.version >= @version

      item.update!(on_hand: @attrs["on_hand"], version: @version)
      :applied
    end
    Outbound.availability(@key) if result == :applied
    result
  end

  def order
    PlaceOrder.call(number: @key, sku: @attrs["sku"], quantity: @attrs["quantity"])
  end

  def fulfillment
    result = Order.transaction do
      order = Order.lock.find_by(number: @key)
      next :unknown_order unless order
      next :stale if order.fulfillment_version >= @version

      order.fulfillment_version = @version
      target = @attrs["state"]
      if order.state == target
        order.save!
      elsif order.can_move_to?(target)
        release(order) if target == "shipped"
        order.move_to(target)
      else
        next :refused_transition
      end
      :applied
    end
    order = Order.find_by(number: @key)
    Outbound.availability(order.sku) if result == :applied && order.state == "shipped"
    result
  end

  private

  def release(order)
    StockItem.lock.find_by!(sku: order.sku).decrement!(:reserved, order.quantity)
  end
end
