# Stands in for the three third parties. Each keeps its own records and a numbered change feed
# (what we pull) and owes us a webhook for each change (what they push). Everything is invented.
class Simulator
  PRODUCTS = [
    ["BAG-01", "Leather shoulder bag", "1150.00", 6],
    ["BOOT-07", "Suede ankle boot", "640.00", 9],
    ["KNIT-12", "Cashmere crew knit", "395.00", 14]
  ].freeze

  class << self
    def change(partner, kind, key, data, feed: true)
      record = PartnerRecord.find_or_initialize_by(partner: partner, kind: kind, key: key)
      record.version = record.new_record? ? 1 : record.version + 1
      record.data = data
      record.save!
      PartnerEvent.create!(partner: partner, kind: kind, key: key, data: data, version: record.version) if feed
      record
    end

    def reset!
      ActiveRecord::Base.transaction do
        [Product, StockItem, Order, PartnerRecord, PartnerEvent, InboxEvent, Cursor, OutboundMessage, JournalEntry, Switch].each(&:delete_all)
        PRODUCTS.each do |sku, title, price, quantity|
          change("catalog", "product", sku, { "style_code" => sku, "name" => title, "retail_price" => price, "ccy" => "usd" })
          change("warehouse", "stock", sku, { "item_code" => sku, "qty_on_shelf" => quantity.to_s })
          change("marketplace", "availability", sku, { "sku" => sku, "sellableQty" => quantity }, feed: false)
          Product.create!(sku: sku, title: title, price_cents: (BigDecimal(price) * 100).to_i, currency: "USD", version: 1)
          StockItem.create!(sku: sku, on_hand: quantity, version: 1)
        end
        PartnerEvent.update_all(pushed: true)
        Cursor.create!(partner: "catalog", position: PartnerEvent.where(partner: "catalog").maximum(:id))
        Cursor.create!(partner: "warehouse", position: PartnerEvent.where(partner: "warehouse").maximum(:id))
        JournalEntry.note("start", "all three third parties agree with us")
      end
    end

    def reprice_and_add_style
      record = PartnerRecord.find_by!(partner: "catalog", kind: "product", key: "BAG-01")
      price = format("%.2f", BigDecimal(record.data["retail_price"]) + 100)
      change("catalog", "product", "BAG-01", record.data.merge("retail_price" => price))
      sku = "SCARF-#{format('%02d', PartnerRecord.where(partner: 'catalog').count - 2)}"
      change("catalog", "product", sku, { "style_code" => sku, "name" => "Silk twill scarf", "retail_price" => "290.00", "ccy" => "usd" })
      JournalEntry.note("product system", "repriced BAG-01 to #{price} and added #{sku}")
    end

    def recount(sku, delta)
      shelf = Integer(PartnerRecord.find_by!(partner: "warehouse", kind: "stock", key: sku).data["qty_on_shelf"])
      set_shelf(sku, [shelf + delta, 0].max)
    end

    def set_shelf(sku, quantity)
      change("warehouse", "stock", sku, { "item_code" => sku, "qty_on_shelf" => quantity.to_s })
    end

    def warehouse_recounts
      recount("KNIT-12", -2)
      recount("KNIT-12", -1)
      JournalEntry.note("warehouse", "counted KNIT-12 twice: two changes to tell us about")
    end

    def marketplace_order(sku = "BOOT-07", quantity = 1)
      number = "MK-#{1001 + PartnerRecord.where(partner: 'marketplace', kind: 'order').count}"
      change("marketplace", "order", number, { "orderId" => number, "lineSku" => sku, "units" => quantity })
      number
    end

    def warehouse_accepts(number)
      change("warehouse", "fulfillment", number, { "order_ref" => number, "status" => "ALLOCATED" }, feed: false)
    end

    # The warehouse ships everything it holds: the shelf count drops first, then the status says dispatched.
    def warehouse_ships
      shipped = PartnerRecord.where(partner: "warehouse", kind: "fulfillment").order(:key)
        .reject { _1.data["status"] == "DISPATCHED" }
      shipped.each do |record|
        order = Order.find_by!(number: record.key)
        recount(order.sku, -order.quantity)
        change("warehouse", "fulfillment", record.key, record.data.merge("status" => "DISPATCHED"))
      end
      JournalEntry.note("warehouse", "shipped #{shipped.size} order(s)")
    end

    def marketplace_receives(sku, body)
      change("marketplace", "availability", sku, body, feed: false)
    end

    # Push. :messy sends every webhook twice, newest first. :lost drops them on the floor.
    def deliver(mode = :normal)
      events = PartnerEvent.where(pushed: false, partner: %w[warehouse marketplace]).order(:id).to_a
      PartnerEvent.where(id: events.map(&:id)).update_all(pushed: true)
      if mode == :lost
        JournalEntry.note("webhook", "#{events.size} webhook(s) lost on the way to us")
        return []
      end
      events = events.reverse.flat_map { [_1, _1] } if mode == :messy
      events.map do |event|
        body = JSON.generate(id: "evt-#{event.id}", kind: event.kind, version: event.version, data: event.data)
        Inbox.receive(event.partner, body, Signature.sign(body))
      end
    end

    # Pull the whole current state and apply it through the same ingest, then resend anything they have wrong.
    def reconcile
      repaired = 0
      Parity.report[:drift].uniq { [_1.partner, _1.kind, _1.key] }.each do |drift|
        if drift.kind == "availability"
          Outbound.availability(drift.key)
        else
          record = PartnerRecord.find_by!(partner: drift.partner, kind: drift.kind, key: drift.key)
          Ingest.call(drift.partner, drift.kind, drift.key, record.version, record.data)
        end
        repaired += 1
      end
      JournalEntry.note("reconcile", "compared full snapshots, repaired #{repaired} record(s)")
      repaired
    end
  end
end
