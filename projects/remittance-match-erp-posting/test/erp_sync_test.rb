require_relative "test_helper"

class ErpSyncTest < ActiveSupport::TestCase
  setup { @desk = Desk.open! }

  def post_one(mode)
    @desk.update!(erp_mode: mode)
    p = Matching.run!(pay(@desk, "ACH-77120", "ACH"))
    Poster.post(@desk, p.id, key: "k", actor: "test")
    drain
    p.reload.erp_sync
  end

  test "a lost reply does not create a second receipt" do
    sync = post_one("lost_reply")
    assert_equal ["synced", 2], [sync.state, sync.attempts]
    assert_equal 1, @desk.erp_receipts.count
  end

  test "an outage is retried until it works" do
    sync = post_one("down")
    assert_equal ["synced", 3], [sync.state, sync.attempts]
  end

  test "a rejection stops, shows in reconciliation and can be replayed" do
    sync = post_one("closed")
    assert_equal "dead", sync.state
    assert_equal 1, Reconciliation.new(@desk).missing.size
    @desk.update!(erp_mode: "ok")
    ErpSyncJob.new.perform(sync.id)
    assert_empty Reconciliation.new(@desk).missing
  end
end
