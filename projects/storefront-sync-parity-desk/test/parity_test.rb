require "minitest/autorun"
require "json"
require "rack/test"
require "parity/app"

class SyncTest < Minitest::Test
  def setup
    @app = Parity::App.new
    @sync = @app.sync
    @partner = @app.partner
    @store = @app.store
  end

  def test_pull_applies_new_events_once_and_advances_cursor
    @sync.pull
    assert_empty @sync.parity[:drift]
    cursor = @store.cursor
    @partner.place_order("SKU-100", 2)
    @sync.pull
    assert_equal cursor + 2, @store.cursor
    assert_equal 12, @store.snapshot["stock"]["SKU-100"]["data"]["on_hand"]
    before = @store.counters.dup
    @sync.pull
    assert_equal before, @store.counters
  end

  def test_pull_pages_through_a_long_backlog
    20.times { @partner.set_stock("SKU-300", rand(100)) }
    @sync.pull(page_size: 3)
    assert_empty @sync.parity[:drift]
    assert_equal @partner.log.size, @store.cursor
  end

  def test_duplicate_webhook_is_ignored
    @sync.pull
    @partner.set_stock("SKU-200", 1)
    results = @sync.deliver(:duplicated)
    assert_equal %i[applied duplicate], results
    assert_equal 1, @store.snapshot["stock"]["SKU-200"]["data"]["on_hand"]
  end

  def test_reversed_webhooks_never_regress_state
    @sync.pull
    @partner.set_stock("SKU-200", 5)
    @partner.set_stock("SKU-200", 4)
    @partner.set_stock("SKU-200", 3)
    results = @sync.deliver(:reversed)
    assert_equal %i[applied stale stale], results
    assert_equal 3, @store.snapshot["stock"]["SKU-200"]["data"]["on_hand"]
  end

  def test_dropped_webhooks_are_healed_by_pull
    @sync.pull
    @partner.set_stock("SKU-200", 9)
    @sync.deliver(:drop)
    refute_empty @sync.parity[:drift]
    @sync.pull
    assert_empty @sync.parity[:drift]
  end

  def test_silent_change_needs_reconcile_and_pull_stays_consistent
    @sync.pull
    @partner.silent_stock_change("SKU-300", 7)
    @sync.pull
    assert_equal 1, @sync.parity[:drift].size
    @sync.reconcile
    assert_empty @sync.parity[:drift]
    @partner.set_stock("SKU-300", 8)
    @sync.pull
    assert_empty @sync.parity[:drift]
  end

  def test_webhook_with_bad_signature_changes_nothing
    body = JSON.generate(id: "evt-x", type: "stock", key: "SKU-100", version: 99, data: { "on_hand" => 0 })
    assert_equal :rejected, @sync.receive_webhook(body, "deadbeef")
    assert_equal :rejected, @sync.receive_webhook(body, nil)
    assert_empty @store.snapshot["stock"]
  end

  def test_available_subtracts_open_orders_only
    @sync.pull
    id = @partner.place_order("SKU-100", 2)
    @sync.pull
    assert_equal 10, @store.available("SKU-100")
    @partner.ship_order(id)
    @sync.pull
    assert_equal 12, @store.available("SKU-100")
  end
end

class HttpTest < Minitest::Test
  include Rack::Test::Methods

  def app
    @app ||= Parity::App.new
  end

  def test_health_and_guided_page
    get "/health"
    assert_equal 200, last_response.status
    get "/"
    assert_includes last_response.body, "Try this"
  end

  def test_ui_flow_reaches_parity
    post "/ui/partner_activity"
    post "/ui/push_drop"
    get "/api/v1/parity"
    refute_empty JSON.parse(last_response.body)["drift"]
    post "/ui/pull"
    get "/api/v1/parity"
    assert_empty JSON.parse(last_response.body)["drift"]
  end

  def test_signed_webhook_over_http
    body = JSON.generate(id: "evt-9001", type: "stock", key: "SKU-100", version: 5, data: { "on_hand" => 3 })
    post "/api/v1/webhooks/partner", body, "HTTP_X_PARTNER_SIGNATURE" => Parity::Partner.sign(body)
    assert_equal 200, last_response.status
    get "/api/v1/products"
    assert_equal [], JSON.parse(last_response.body)["products"]
    post "/api/v1/webhooks/partner", body, "HTTP_X_PARTNER_SIGNATURE" => "nope"
    assert_equal 401, last_response.status
  end

  def test_partner_feed_is_cursor_paged
    get "/partner/changes", since: 0
    first = JSON.parse(last_response.body)
    assert_equal 6, first["events"].size
    get "/partner/changes", since: first["next_cursor"]
    assert_empty JSON.parse(last_response.body)["events"]
  end

  def test_unknown_action_404
    post "/ui/nope"
    assert_equal 404, last_response.status
  end
end
