require "test_helper"

class ServingTest < ActiveSupport::TestCase
  def campaign(name) = Campaign.find_by!(name:)

  test "serves the highest priced campaign that is on pace" do
    d = AdServer.decide(viewer: "new-viewer", hour: 14)
    assert_equal "Winter boots video", d.campaign.name
  end

  test "stops at the frequency cap" do
    boots = campaign("Winter boots video")
    results = Array.new(4) { Counters.reserve(boots, "same", 14) }
    assert_equal %w[ok ok ok frequency_cap], results
  end

  test "holds a campaign that is ahead of pace and releases it later in the day" do
    boots = campaign("Winter boots video")
    assert_equal "pacing", Counters.reserve(boots, "a", 1)
    assert_equal "ok", Counters.reserve(boots, "a", 23)
  end

  test "never passes the daily budget" do
    boots = campaign("Winter boots video")
    boots.update!(daily_budget_micros: 0)
    assert_equal "daily_budget", Counters.reserve(boots, "a", 23)
  end

  test "a repeated view event is billed once" do
    boots = campaign("Winter boots video")
    first = AdServer.record_impression(campaign: boots, viewer: "a", event_id: "e1")
    second = AdServer.record_impression(campaign: boots, viewer: "a", event_id: "e1")
    assert_equal [true, false], [first, second]
  end

  test "rollup adds each impression once" do
    boots = campaign("Winter boots video")
    before = boots.spend_total.spend_micros
    AdServer.record_impression(campaign: boots, viewer: "a", event_id: "e2")
    2.times { RollupJob.new.perform }
    assert_equal before + boots.price_micros, boots.spend_total.reload.spend_micros
  end

  test "counters rebuild from Postgres after the cache is lost" do
    ids = Campaign.order(:id).ids
    before = Counters.spend(ids)
    Counters.clear
    assert_equal [0], Counters.spend(ids).values.uniq
    Counters.rebuild
    assert_equal before, Counters.spend(ids)
  end

  test "atomic reserve serves exactly the room under a burst" do
    assert_equal 50, Burst.run(mode: "atomic").served
  end

  test "read then write overspends under a burst" do
    assert_operator Burst.run(mode: "naive").served, :>, 50
  end
end
