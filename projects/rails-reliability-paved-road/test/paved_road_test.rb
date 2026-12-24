require_relative "../config/environment"
require "rails/test_help"
require "sidekiq/middleware/chain"

class PavedRoadTest < ActiveSupport::TestCase
  R = PavedRoad

  test "a burn rate of one spends exactly the budget" do
    series = R::Telemetry::Series.new([1000] * 10, [1] * 10, [])
    status = R::Slo.status(series, 99.9)
    assert_in_delta 1.0, status.burn, 1e-9
    assert_in_delta 0.0, status.budget_left, 1e-6
  end

  test "burn rate paging ignores a one bucket spike and catches a sustained outage" do
    errors = [0] * 600
    errors[100] = 30
    (400...408).each { |i| errors[i] = 80 }
    series = R::Telemetry::Series.new([1000] * 600, errors, [400...408])
    page = R::Alerts.burn_rate(series, 99.9, R::Alerts::PAGE)
    static = R::Alerts.static_threshold(series, 1.0)
    assert_equal [1, 0], [page.caught, page.false_alarms]
    assert_equal [1, 1], [static.caught, static.false_alarms]
  end

  test "queue growth is reported before the queue saturates" do
    f = R::Opportunities.queue(R::Catalog.find("e-invoice-dispatch"))
    assert_equal "Queue saturation", f.kind
    assert f.days.positive?
  end

  test "findings are ordered by how soon they bite, cost last" do
    days = R::Opportunities.all.map { |f| f.days || Float::INFINITY }
    assert_equal days.sort, days
    assert_equal ["Latency creep", "Queue saturation", "Slow budget leak", "Unused capacity"],
                 R::Opportunities.all.map(&:kind).uniq.sort
  end

  test "generated rules are valid YAML with windows from the standard" do
    rules = YAML.safe_load(R::Rules.for(R::Catalog.find("bank-sync")))["groups"][0]["rules"]
    assert_equal 3, rules.size
    assert_includes rules[0]["expr"], "[1h]"
    assert_includes rules[0]["expr"], "0.0144"
    assert_includes rules[1]["expr"], "[3d]"
  end

  test "sidekiq middleware records queue latency and failures" do
    registry = R::Registry.new
    chain = Sidekiq::Middleware::Chain.new
    chain.add R::SidekiqMiddleware, registry
    job = { "enqueued_at" => ((Time.now.to_f - 5) * 1000).to_i }
    chain.invoke(nil, job, "ocr") { :done }
    assert_raises(RuntimeError) { chain.invoke(nil, job, "ocr") { raise "boom" } }
    text = registry.render
    assert_match(/sidekiq_queue_latency_seconds\{queue="ocr"\} [45]\./, text)
    assert_includes text, 'sidekiq_jobs_total{queue="ocr",outcome="error"} 1'
  end
end

class PagesTest < ActionDispatch::IntegrationTest
  test "every page answers" do
    ["/", "/?team=Banking", "/standard", "/health", "/metrics"].each do |path|
      get path
      assert_response :success, path
    end
    PavedRoad::Catalog::SERVICES.each do |s|
      get "/services/#{s.id}?objective=99.95&threshold=2.0"
      assert_response :success, s.id
    end
  end

  test "rules download is an attachment that is never cached" do
    get "/export/rules/bank-sync"
    assert_match "attachment", response.headers["Content-Disposition"]
    assert_equal "private, no-store", response.headers["Cache-Control"]
    get "/services/nope"
    assert_response :not_found
  end
end

class StandardAlertsTest < ActiveSupport::TestCase
  test "fast burn paging catches every planted outage at the service target, with no false alarm" do
    PavedRoad::Catalog::SERVICES.each do |s|
      page = PavedRoad::Alerts.burn_rate(PavedRoad::Telemetry.for(s), s.target, PavedRoad::Alerts::PAGE)
      assert_equal [page.incidents, 0], [page.caught, page.false_alarms], s.id
    end
  end
end
