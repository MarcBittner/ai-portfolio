require "json"
require "openssl"

module Parity
  # Stands in for the third-party commerce platform: it owns its own catalog, stock and orders,
  # keeps a numbered change log (what a pull API serves) and an outbox of webhooks (what a push model sends).
  class Partner
    SECRET = "partner-shared-secret".freeze
    Event = Struct.new(:seq, :id, :type, :key, :version, :data, keyword_init: true) do
      def to_h = { seq: seq, id: id, type: type, key: key, version: version, data: data }
    end

    attr_reader :log, :outbox

    def self.sign(body) = OpenSSL::HMAC.hexdigest("SHA256", SECRET, body)

    def initialize
      @mutex = Mutex.new
      reset
    end

    def reset
      @log = []
      @outbox = []
      @state = { "product" => {}, "stock" => {}, "order" => {} }
      @order_seq = 1000
      [["SKU-100", "Silk wrap dress", 42_000, 14], ["SKU-200", "Leather ankle boot", 61_500, 6],
       ["SKU-300", "Cashmere scarf", 18_900, 30]].each do |sku, title, price, qty|
        write("product", sku, { "title" => title, "price_cents" => price }, push: false)
        write("stock", sku, { "on_hand" => qty }, push: false)
      end
      self
    end

    def synchronized(&block) = @mutex.synchronize(&block)

    def snapshot
      synchronized { @state.transform_values { |h| h.transform_values { |e| e.dup } } }
    end

    def changes_since(cursor, limit: 50)
      synchronized do
        batch = @log.select { |e| e.seq > cursor }.first(limit)
        { events: batch.map(&:to_h), next_cursor: batch.empty? ? cursor : batch.last.seq, has_more: @log.last && batch.any? && batch.last.seq < @log.last.seq }
      end
    end

    def set_stock(sku, on_hand)
      synchronized { write("stock", sku, { "on_hand" => on_hand }) }
    end

    def set_price(sku, price_cents)
      synchronized do
        cur = @state["product"].fetch(sku)["data"]
        write("product", sku, cur.merge("price_cents" => price_cents))
      end
    end

    def place_order(sku, qty)
      synchronized do
        stock = @state["stock"].fetch(sku)["data"]["on_hand"]
        write("stock", sku, { "on_hand" => stock - qty })
        @order_seq += 1
        id = "ORD-#{@order_seq}"
        write("order", id, { "sku" => sku, "qty" => qty, "status" => "placed" })
        id
      end
    end

    def ship_order(id)
      synchronized do
        cur = @state["order"].fetch(id)["data"]
        write("order", id, cur.merge("status" => "shipped"))
      end
    end

    # A change that never reaches the log or the outbox: the drift a reconciliation exists to catch.
    def silent_stock_change(sku, on_hand)
      synchronized do
        entry = @state["stock"].fetch(sku)
        entry["data"] = { "on_hand" => on_hand }
        entry["version"] += 1
      end
    end

    def take_outbox(drop: false)
      synchronized do
        taken = @outbox.dup
        @outbox.clear
        drop ? [] : taken
      end
    end

    private

    def write(type, key, data, push: true)
      prev = @state[type][key]
      version = prev ? prev["version"] + 1 : 1
      @state[type][key] = { "data" => data, "version" => version }
      seq = @log.size + 1
      event = Event.new(seq: seq, id: "evt-#{seq}", type: type, key: key, version: version, data: data)
      @log << event
      @outbox << event if push
      event
    end
  end
end
