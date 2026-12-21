require "json"
require "rack/utils"
require "parity/partner"

module Parity
  class Sync
    attr_reader :store, :partner, :journal

    def initialize(store, partner)
      @store = store
      @partner = partner
      @journal = []
    end

    # Pull: ask the partner for everything after our cursor, in pages, and advance only after applying.
    def pull(page_size: 5)
      applied = Hash.new(0)
      pages = 0
      loop do
        page = @partner.changes_since(@store.cursor, limit: page_size)
        break if page[:events].empty?

        pages += 1
        page[:events].each do |e|
          applied[@store.apply(e)] += 1
          @store.advance_cursor(e[:seq])
        end
        break unless page[:has_more]
      end
      note("pull", "#{pages} page(s), #{summary(applied)}, cursor #{@store.cursor}")
    end

    # Push: the partner posts signed events; reject bad signatures before touching state.
    def receive_webhook(body, signature)
      expected = Partner.sign(body)
      unless signature && Rack::Utils.secure_compare(expected, signature.to_s)
        note("webhook", "rejected: bad signature")
        return :rejected
      end
      event = JSON.parse(body)
      result = @store.apply(event)
      note("webhook", "#{event["id"]} #{event["type"]} #{event["key"]} v#{event["version"]} -> #{result}")
      result
    end

    # Partner side of push: deliver each outbox event as a signed POST body.
    def deliver(mode)
      events = @partner.take_outbox(drop: mode == :drop)
      if mode == :drop
        note("push", "partner webhooks lost in transit")
        return []
      end
      events = events.reverse if mode == :reversed
      events = events.flat_map { |e| [e, e] } if mode == :duplicated
      events.map do |e|
        body = JSON.generate(e.to_h)
        receive_webhook(body, Partner.sign(body))
      end
    end

    # Parity: compare our entities with the partner's authoritative snapshot, field by field.
    def parity
      theirs = @partner.snapshot
      ours = @store.snapshot
      drift = []
      theirs.each do |type, entries|
        entries.each do |key, t|
          o = ours[type][key]
          if o.nil?
            drift << { type: type, key: key, kind: "missing", ours: nil, theirs: t["data"] }
          elsif o["data"] != t["data"]
            drift << { type: type, key: key, kind: "differs", ours: o["data"], theirs: t["data"] }
          end
        end
      end
      { checked: theirs.values.sum(&:size), drift: drift }
    end

    # Reconcile: repair drift from the snapshot, then take the partner's version so the next pull stays consistent.
    def reconcile
      report = parity
      theirs = @partner.snapshot
      report[:drift].each do |d|
        t = theirs[d[:type]][d[:key]]
        @store.entities[d[:type]][d[:key]] = { "data" => t["data"], "version" => t["version"] }
      end
      note("reconcile", "#{report[:checked]} checked, #{report[:drift].size} repaired")
      report
    end

    private

    def summary(applied)
      applied.empty? ? "nothing new" : applied.map { |k, v| "#{v} #{k}" }.join(", ")
    end

    def note(kind, text)
      @journal.unshift({ kind: kind, text: text })
      @journal.pop while @journal.size > 14
      text
    end
  end
end
