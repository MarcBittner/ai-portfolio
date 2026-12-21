module Parity
  # Our system of record for the channel. Applying an event is idempotent and order-insensitive:
  # every event carries the full entity state and a version, so duplicates and late arrivals cannot regress it.
  class Store
    attr_reader :entities, :cursor, :processed, :counters

    def initialize
      reset
    end

    def reset
      @mutex = Mutex.new
      @entities = { "product" => {}, "stock" => {}, "order" => {} }
      @processed = {}
      @cursor = 0
      @counters = Hash.new(0)
      self
    end

    def apply(event)
      @mutex.synchronize do
        id = event[:id] || event["id"]
        type = event[:type] || event["type"]
        key = event[:key] || event["key"]
        version = event[:version] || event["version"]
        data = event[:data] || event["data"]
        return count(:duplicate) if @processed.key?(id)

        @processed[id] = true
        current = @entities.fetch(type)[key]
        return count(:stale) if current && current["version"] >= version

        @entities[type][key] = { "data" => data, "version" => version }
        count(:applied)
      end
    end

    def advance_cursor(seq)
      @mutex.synchronize { @cursor = [@cursor, seq].max }
    end

    def snapshot
      @mutex.synchronize { @entities.transform_values { |h| h.transform_values(&:dup) } }
    end

    def available(sku)
      on_hand = @entities["stock"].dig(sku, "data", "on_hand")
      return nil unless on_hand

      reserved = @entities["order"].values.sum do |o|
        d = o["data"]
        d["sku"] == sku && d["status"] == "placed" ? d["qty"] : 0
      end
      on_hand - reserved
    end

    private

    def count(kind)
      @counters[kind] += 1
      kind
    end
  end
end
