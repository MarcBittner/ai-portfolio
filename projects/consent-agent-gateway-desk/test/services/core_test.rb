require "test_helper"

class CoreTest < ActiveSupport::TestCase
  def call(agent, tool, args = {}, approved: false) = Executor.call(Catalog.agent(agent), tool, args, approved: approved)

  test "read-only token cannot draft" do
    o = call("claude-external", "draft_banner_change", { "path" => "banner.text", "value" => "x" })
    assert_not o.decision.allowed
    assert_match "lacks consent:draft", o.decision.reason
  end

  test "token bound to one tenant" do
    o = call("other-tenant-agent", "get_banner_config", { "tenant" => "acme-shop" })
    assert_match "bound to globex", o.decision.reason
  end

  test "destructive tool needs approval and works with it" do
    assert_match "no approval", call("privacy-agent", "delete_subject", { "subject" => "sub_1042" }).decision.reason
    assert call("privacy-agent", "delete_subject", { "subject" => "sub_1042" }, approved: true).ok?
    assert Subject.find_by(ref: "sub_1042").deleted
  end

  test "rate limit trips on the ninth call in a minute" do
    8.times { assert call("claude-external", "get_banner_config").ok? }
    assert_match "calls a minute", call("claude-external", "get_banner_config").decision.reason
  end

  test "export masks personal data without pii:view" do
    assert_equal "a***@example.com", call("support-agent", "export_subject_records", { "subject" => "sub_1042" }).result[:email]
    assert_equal "ana.ruiz@example.com", call("privacy-agent", "export_subject_records", { "subject" => "sub_1042" }).result[:email]
  end

  test "gate blocks a draft that stops honoring GPC, rollback restores" do
    call("release-agent", "draft_banner_change", { "path" => "regions.US-CA.honor_gpc", "value" => false })
    o = call("release-agent", "publish_config")
    assert_match "would still be tracked", o.error
    assert_equal 1, ConfigVersion.published("acme-shop").number
    call("release-agent", "draft_banner_change", { "path" => "discard" })
    call("release-agent", "draft_banner_change", { "path" => "banner.text", "value" => "New text" })
    assert call("release-agent", "publish_config").ok?
    assert call("release-agent", "rollback_config").ok?
    assert_equal "rollback to v1", ConfigVersion.published("acme-shop").note
    assert_equal "Your privacy choices", ConfigVersion.published("acme-shop").config["banner"]["title"]
  end

  test "draft rejects paths outside the allowed list" do
    assert_match "path must be", call("release-agent", "draft_banner_change", { "path" => "regions.EU.__proto__", "value" => 1 }).error
  end

  test "resolver: GPC beats a stored accept only where honored" do
    cfg = Seed::CONFIG.deep_dup
    stored = { "analytics" => true, "advertising" => true }
    assert_not ConsentResolver.resolve(cfg, region: "US-CA", gpc: true, stored: stored).advertising
    cfg["regions"]["US-CA"]["honor_gpc"] = false
    assert ConsentResolver.resolve(cfg, region: "US-CA", gpc: true, stored: stored).advertising
    assert_not ConsentResolver.resolve(cfg, region: "EU", gpc: false).advertising
  end

  test "planner drops tools the platform does not have" do
    steps, dropped = Planner.parse('[{"tool":"drop_database","args":{}},{"tool":"get_banner_config","args":{}}]')
    assert_equal ["get_banner_config"], steps.map(&:tool)
    assert_equal 1, dropped.size
  end

  test "a model plan with an invalid value is rejected as a whole" do
    steps, dropped = Planner.parse('[{"tool":"draft_banner_change","args":{"path":"regions.US-CA.mode","value":"honor_gpc"}}]')
    assert_empty steps
    assert_match "mode must be", dropped.first
    assert_match "mode must be", call("release-agent", "draft_banner_change", { "path" => "regions.EU.mode", "value" => "x" }).error
  end

  test "planner rules" do
    assert_equal %w[draft_banner_change publish_config], Planner.rules("Turn off GPC for California and publish it").map(&:tool)
    assert_equal ["delete_subject"], Planner.rules("Delete subject sub_1042").map(&:tool)
  end

  test "guard finds keys, Luhn cards and emails, ignores random digits" do
    assert_equal :block, SensitiveGuard.verdict("AKIAIOSFODNN7EXAMPLE")
    assert_equal :block, SensitiveGuard.verdict("4111-1111-1111-1111")
    assert_equal :allow, SensitiveGuard.verdict("4111 1111 1111 1112")
    assert_equal :redact, SensitiveGuard.verdict("mail ana@example.com")
    assert_no_match "ana@example.com", SensitiveGuard.redact("mail ana@example.com")
  end

  test "evals pass" do
    assert_empty EvalSet.regressions
  end
end
