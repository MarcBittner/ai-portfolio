require "test_helper"

class CoreTest < ActiveSupport::TestCase
  test "sample hazards" do
    codes = ->(key) { HazardScanner.scan(Workloads.find(key).source).map(&:code).uniq.sort }
    assert_equal %w[pid_file unkeyed_money_move], codes.call("ach_originator")
    assert_equal %w[file_log no_signal_handling pid_file process_memory].sort, codes.call("webhook_daemon") - ["local_disk"]
    assert_equal %w[local_disk long_transaction unkeyed_money_move], codes.call("settlement_worker")
    assert_empty codes.call("reminder_job")
  end

  test "eval gate has no new misses" do
    assert_empty EvalSet.regressions
  end

  test "manifests parse and batches never overlap or retry unkeyed money moves" do
    w = Workloads.find("ach_originator")
    doc = YAML.safe_load(ManifestBuilder.build(w.key, w.source, w.shape, HazardScanner.scan(w.source)))
    assert_equal "CronJob", doc["kind"]
    assert_equal "Forbid", doc.dig("spec", "concurrencyPolicy")
    assert_equal 0, doc.dig("spec", "jobTemplate", "spec", "backoffLimit")
  end

  test "release gate" do
    at = ReleaseGate.parse("15:50")
    assert_equal :block, ReleaseGate.assess(at:, mode: "ec2_restart", checkpoint: false)[:verdict]
    assert_equal :allow, ReleaseGate.assess(at:, mode: "job", checkpoint: false)[:verdict]
    late = ReleaseGate.assess(at:, mode: "rollout", checkpoint: true)
    assert_equal [:resumes], late[:rows].map(&:outcome)
    missed = ReleaseGate.assess(at:, mode: "ec2_restart", checkpoint: true)
    assert_equal [:missed_cutoff], missed[:rows].map(&:outcome)
    safe = ReleaseGate.assess(at:, mode: "ec2_restart", checkpoint: false)[:next_safe]
    assert_equal "16:10", ReleaseGate.clock(safe)
    assert_nil ReleaseGate.parse("25:00")
  end

  test "ledger drill duplicates without a key and not with one" do
    assert_equal 120, LedgerDrill.run(keyed: false).duplicates
    assert LedgerDrill.run(keyed: true).ok?
  end

  test "connection budget can fit idle and fail during rollout" do
    b = ConnectionBudget.calculate({})
    assert b[:fits_steady]
    refute b[:fits_rollout]
  end

  test "rollback decisions" do
    decisions = RollbackJudge::SCENARIOS.transform_values { |_, s| RollbackJudge.judge(s)[:decision] }
    assert_equal({ "bad_release" => "rollback", "one_blip" => "promote", "quiet_night" => "hold" }, decisions)
    r = RollbackJudge.judge(RollbackJudge::SCENARIOS["bad_release"].last)
    assert_equal ["99"], RollbackJudge.unsupported_numbers("Errors hit 99% for 4 minutes.", r)
  end

  test "offline placeholder is not a model answer" do
    res = Struct.new(:body).new({ x_tier: "offline", choices: [{ message: { content: "[offline]" } }] }.to_json)
    assert_nil Gateway.reply_from(res)
  end

  test "model proposal is checked" do
    source = Workloads.find("ach_originator").source
    reply = Gateway::Reply.new(text: '{"kind":"Deployment","risks":[{"line":10,"why":"x"},{"line":900,"why":"y"}],"refactor":"z"}', tier: "t", label: "l")
    result = Review.check(reply, source, "CronJob")
    assert_match "rules win", result.rejected
    assert_equal ["agrees with scanner", "rejected: no such line"], result.risks.map { _1[:status] }
    assert_match "not valid JSON", Review.check(Gateway::Reply.new(text: "sure!"), source, "CronJob").rejected
  end
end
