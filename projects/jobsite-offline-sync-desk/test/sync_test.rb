require "test_helper"

class SyncTest < ActiveSupport::TestCase
  test "walkthrough merges, holds one conflict and never applies an edit twice" do
    Jobsite.go_offline!
    Jobsite.reconnect!("foreman")
    Jobsite.reconnect!("electrician")

    task = Task.find_by!(uid: "T-102")
    assert_equal "blocked", task.status
    assert_equal "Priya (electrical)", task.assignee
    assert_equal ["status"], Conflict.unresolved.map(&:field)
    assert_equal 5, Change.count
    assert_equal "done", Task.find_by!(uid: "T-101").status
  end

  test "a resent op is a duplicate" do
    op = { "op_id" => "x-1", "task_id" => "T-101", "base_seq" => 5, "fields" => { "status" => "done" } }
    assert_equal "applied", Sync.push(op, device: "t", version: "v2")["outcome"]
    assert_equal "duplicate", Sync.push(op, device: "t", version: "v2")["outcome"]
  end

  test "an old app cannot overwrite fields it never sees" do
    Sync.push({ "op_id" => "old-1", "task_id" => "T-102", "base_seq" => 5,
                "fields" => { "title" => "New title", "note" => "", "priority" => "" } }, device: "phone", version: "v1")
    task = Task.find_by!(uid: "T-102")
    assert_equal "New title", task.title
    assert_equal "Inspector booked Friday", task.note
    assert_equal "high", task.priority
  end

  test "v1 responses satisfy the v1 contract even for a blocked task" do
    task = Task.find_by!(uid: "T-102")
    task.update!(status: "blocked")
    assert Contract.check(Wire.task(task, "v1"))["compatible"]
  end

  test "pull pages by cursor without gaps" do
    first = Sync.pull(0, version: "v2", limit: 2)
    assert first["has_more"]
    rest = Sync.pull(first["cursor"], version: "v2")
    assert_equal 5, first["tasks"].size + rest["tasks"].size
    refute rest["has_more"]
  end

  test "load run syncs every change" do
    result = LoadRun.call
    assert_equal result["changes"], result["synced"]
    assert_equal 20, result["pages"]
  end

  test "model replies that invent or omit citations are rejected" do
    assert_equal "cites no change", Explain.verify("It is fine.", [1, 2], 2)
    assert_equal "cites a change that does not exist", Explain.verify("See [#9].", [1, 2], 2)
    assert_equal "does not cite the held edit", Explain.verify("See [#1].", [1, 2], 2)
    assert_nil Explain.verify("Held in [#2] after [#1].", [1, 2], 2)
  end

  test "rules answer names the held edit and its cause" do
    Jobsite.go_offline!
    Jobsite.reconnect!("electrician")
    answer = Explain.rules_answer
    held = Change.find_by!(outcome: "conflict")
    assert_includes answer, "[##{held.id}]"
    assert_includes answer, "office set status to blocked"
  end

  test "labelled cases all pass" do
    EvalSet.run.each { |r| assert_equal r[:total], r[:passed], r[:kind] }
  end
end
