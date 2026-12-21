require "json"
require "rack"
require "parity/partner"
require "parity/store"
require "parity/sync"

module Parity
  class App
    ACTIONS = {
      "partner_activity" => ->(a) { a.partner_activity },
      "pull" => ->(a) { a.sync.pull },
      "push" => ->(a) { a.sync.deliver(:normal) },
      "push_reversed" => ->(a) { a.sync.deliver(:reversed) },
      "push_duplicated" => ->(a) { a.sync.deliver(:duplicated) },
      "push_drop" => ->(a) { a.sync.deliver(:drop) },
      "silent" => ->(a) { a.partner.silent_stock_change("SKU-300", 7) },
      "reconcile" => ->(a) { a.sync.reconcile },
      "reset" => ->(a) { a.reset }
    }.freeze

    attr_reader :partner, :store, :sync

    def initialize
      @partner = Partner.new
      @store = Store.new
      @sync = Sync.new(@store, @partner)
      @tick = 0
    end

    def reset
      @partner.reset
      @store.reset
      @sync.journal.clear
      @tick = 0
    end

    def partner_activity
      @tick += 1
      sku = %w[SKU-100 SKU-200 SKU-300][@tick % 3]
      @partner.set_price(sku, @partner.snapshot["product"][sku]["data"]["price_cents"] + 500) if @tick.even?
      id = @partner.place_order(sku, 2)
      @partner.ship_order(id) if @tick % 3 == 0
      @sync.journal.unshift({ kind: "partner", text: "partner sold 2 x #{sku} (#{id})#{@tick.even? ? ', raised its price' : ''}" })
    end

    def call(env)
      req = Rack::Request.new(env)
      case [req.request_method, req.path_info]
      in ["GET", "/health"] then json(status: "ok")
      in ["GET", "/"] then html(page)
      in ["POST", %r{\A/ui/\w+\z}] then ui_action(req.path_info.split("/").last)
      in ["GET", "/api/v1/products"] then json(products: products)
      in ["GET", "/api/v1/orders"] then json(orders: orders)
      in ["GET", "/api/v1/parity"] then json(@sync.parity)
      in ["POST", "/api/v1/webhooks/partner"]
        result = @sync.receive_webhook(req.body.read, env["HTTP_X_PARTNER_SIGNATURE"])
        json({ result: result }, result == :rejected ? 401 : 200)
      in ["GET", "/partner/changes"] then json(@partner.changes_since(req.params["since"].to_i, limit: 50))
      in ["GET", "/partner/snapshot"] then json(@partner.snapshot)
      else json({ error: "not found" }, 404)
      end
    end

    private

    def ui_action(name)
      action = ACTIONS[name]
      return json({ error: "unknown action" }, 404) unless action

      action.call(self)
      [303, { "location" => "/" }, []]
    end

    def products
      snap = @store.snapshot
      snap["product"].map do |sku, p|
        { sku: sku, title: p["data"]["title"], price_cents: p["data"]["price_cents"],
          on_hand: snap["stock"].dig(sku, "data", "on_hand"), available: @store.available(sku), version: p["version"] }
      end
    end

    def orders
      @store.snapshot["order"].map { |id, o| { id: id, version: o["version"] }.merge(o["data"].transform_keys(&:to_sym)) }
    end

    def json(body, status = 200)
      [status, { "content-type" => "application/json" }, [JSON.generate(body)]]
    end

    def html(body)
      [200, { "content-type" => "text/html; charset=utf-8" }, [body]]
    end

    def h(v) = Rack::Utils.escape_html(v.to_s)

    def money(cents) = format("$%.2f", cents / 100.0)

    def button(action, label, hint = nil)
      %(<form method="post" action="/ui/#{action}"><button>#{h label}</button>#{hint ? %(<span class="hint">#{h hint}</span>) : ''}</form>)
    end

    def page
      parity = @sync.parity
      theirs = @partner.snapshot
      ours = @store.snapshot
      <<~HTML
        <!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Storefront sync parity desk</title><style>#{CSS}</style></head><body><main>
        <h1>Keep a storefront and its partners in agreement</h1>
        <p class="lead">A partner marketplace sells our stock. This desk keeps our product, stock and order records in line with theirs using both ways partners talk to us: we <b>pull</b> their change feed with a cursor, and they <b>push</b> signed webhooks. Duplicates, late arrivals, lost webhooks and silent changes are all handled. Go through the steps in order; each takes one click.</p>
        <section class="steps"><h2>Try this (about 2 minutes)</h2>
        <ol>
        <li>#{button 'partner_activity', 'Partner sells stock', 'creates orders, stock and price changes on their side'}</li>
        <li>#{button 'pull', 'Pull their change feed', 'pages from our cursor; only new events apply'}</li>
        <li>#{button 'partner_activity', 'Sell again'}#{button 'push_duplicated', 'Push webhooks, each sent twice', 'the second copy is ignored'}#{button 'partner_activity', 'Sell again'}#{button 'push_reversed', 'Push webhooks in reverse order', 'older versions never overwrite newer ones'}</li>
        <li>#{button 'partner_activity', 'Sell again'}#{button 'push_drop', 'Lose the webhooks', 'the partner sent them, we never got them'}#{button 'pull', 'Pull again', 'the feed heals what push lost'}</li>
        <li>#{button 'silent', 'Partner edits stock with no event', 'neither feed nor webhook shows it'}#{button 'reconcile', 'Reconcile from snapshot', 'drift below is found and repaired'}</li>
        </ol>#{button 'reset', 'Start over'}</section>
        <section><h2>Parity: #{parity[:drift].empty? ? '<span class="ok">in agreement</span>' : %(<span class="bad">#{parity[:drift].size} drifting</span>)} <small>#{parity[:checked]} records checked</small></h2>
        #{drift_table(parity[:drift])}</section>
        <section class="cols"><div><h2>Partner (their truth)</h2>#{state_table(theirs)}</div><div><h2>Us (our records)</h2>#{state_table(ours, true)}<p class="meta">pull cursor #{@store.cursor} of #{@partner.log.size} events · #{@store.counters.map { |k, v| "#{v} #{k}" }.join(' · ')}</p></div></section>
        <section><h2>What just happened</h2><ul class="journal">#{@sync.journal.map { |j| %(<li><b>#{h j[:kind]}</b> #{h j[:text]}</li>) }.join}</ul></section>
        <footer><p>Everything here is in memory and resets on restart; the partner is simulated. Interfaces for other systems: <code>GET /api/v1/products</code>, <code>/api/v1/orders</code>, <code>/api/v1/parity</code>, <code>POST /api/v1/webhooks/partner</code> (HMAC-SHA256 in <code>X-Partner-Signature</code>), <code>GET /partner/changes?since=N</code>, <code>/partner/snapshot</code>.</p></footer>
        </main></body></html>
      HTML
    end

    def state_table(snap, with_available = false)
      rows = snap["product"].keys.sort.map do |sku|
        p = snap["product"][sku]["data"]
        s = snap["stock"][sku]
        "<tr><td>#{h sku}</td><td>#{h p['title']}</td><td>#{money(p['price_cents'])}</td><td>#{s ? s['data']['on_hand'] : '-'}</td>#{with_available ? "<td>#{h @store.available(sku)}</td>" : ''}</tr>"
      end
      head = "<tr><th>SKU</th><th>Item</th><th>Price</th><th>On hand</th>#{with_available ? '<th>Available</th>' : ''}</tr>"
      placed = snap["order"].count { |_, o| o["data"]["status"] == "placed" }
      shipped = snap["order"].count { |_, o| o["data"]["status"] == "shipped" }
      "<table>#{head}#{rows.join}</table><p class=\"meta\">#{snap['order'].size} orders · #{placed} awaiting fulfilment · #{shipped} shipped</p>"
    end

    def drift_table(drift)
      return "<p>Every product, stock level and order matches the partner.</p>" if drift.empty?

      rows = drift.map { |d| "<tr><td>#{h d[:type]} #{h d[:key]}</td><td>#{h d[:kind]}</td><td>#{h(d[:ours] ? d[:ours].to_json : 'absent')}</td><td>#{h d[:theirs].to_json}</td></tr>" }
      "<table><tr><th>Record</th><th>Kind</th><th>Ours</th><th>Theirs</th></tr>#{rows.join}</table>"
    end

    CSS = <<~CSS.freeze
      body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f6f5f2;color:#1d1d1b}main{max-width:980px;margin:0 auto;padding:24px}
      h1{font-size:1.7rem;margin:.2em 0}h2{font-size:1.1rem;margin:.2em 0 .6em}.lead{max-width:760px}section{background:#fff;border:1px solid #e0ddd5;border-radius:8px;padding:14px 18px;margin:16px 0}
      .steps li{margin:10px 0}form{display:inline-block;margin:2px 10px 2px 0}button{font:inherit;padding:6px 12px;border:1px solid #1d1d1b;background:#1d1d1b;color:#fff;border-radius:6px;cursor:pointer}
      .hint{margin-left:8px;color:#666;font-size:.85rem}table{border-collapse:collapse;width:100%;font-size:.9rem}td,th{border-bottom:1px solid #eee;padding:4px 8px;text-align:left;word-break:break-word}
      .cols{display:grid;grid-template-columns:1fr 1fr;gap:20px}.ok{color:#1a7f37}.bad{color:#b42318}.meta{color:#666;font-size:.85rem}small{font-weight:400;color:#666}
      .journal{padding-left:18px;margin:0;font-size:.9rem}footer{font-size:.85rem;color:#555}code{background:#eee;padding:1px 4px;border-radius:3px}@media(max-width:700px){.cols{grid-template-columns:1fr}}
    CSS
  end
end
