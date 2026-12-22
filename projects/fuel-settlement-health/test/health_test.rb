require "test_helper"

class SettlementTest < ActiveSupport::TestCase
  def run_twice_on_timeout(kind)
    run, ids = SettlementRun.create_for!(kind)
    before = Carrier.sum(:balance_cents)
    ids.each do |id|
      job = SettlementRun::JOBS.fetch(kind).new
      begin
        job.perform(id, run.id)
      rescue CardNetworkTimeout
        job.perform(id, run.id)
      end
    end
    [run.reload, before - Carrier.sum(:balance_cents), FuelPurchase.where(id: ids).sum(:total_cents)]
  end

  test "old job charges retried purchases twice" do
    run, taken, owed = run_twice_on_timeout("old")
    assert_equal 5, run.summary[:double_charged]
    assert_equal run.summary[:overcharged_cents], taken - owed
  end

  test "idempotent job charges each purchase once" do
    run, taken, owed = run_twice_on_timeout("fixed")
    assert run.summary[:finished]
    assert_equal 0, run.summary[:double_charged]
    assert_equal owed, taken
  end
end

class QueryPlanTest < ActiveSupport::TestCase
  test "index replaces the sequential scan and returns the same rows" do
    rows = FuelPurchase.statement(QueryPlan::CARRIER_ID).pluck(:id)
    before = QueryPlan.measure
    QueryPlan.add_index!
    after = QueryPlan.measure
    assert before[:seq_scan]
    refute after[:seq_scan]
    assert_operator after[:pages], :<, before[:pages]
    assert_equal rows, FuelPurchase.statement(QueryPlan::CARRIER_ID).pluck(:id)
  end
end

class PageTest < ActionDispatch::IntegrationTest
  test "page and state load" do
    get "/"
    assert_response :success
    assert_select "h1", "Rails health for fuel payments"
    get "/state"
    body = response.parsed_body
    assert_equal 3, body["checks"].size
    assert body["failures"].any? { |f| f["error"] == "CardNetworkTimeout" && f["count"] == 5 }
  end

  test "unknown job kind is refused" do
    post "/settlements", params: { kind: "nope" }
    assert_response :unprocessable_entity
  end
end
