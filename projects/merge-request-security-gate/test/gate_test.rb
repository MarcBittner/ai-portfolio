require "test_helper"

class GateTest < ActiveSupport::TestCase
  setup { Sample.load! }

  def mr(iid) = MergeRequest.find_by!(iid: iid)
  def unmet(iid) = Gate.rules(mr(iid)).reject(&:passed).map(&:name)

  def refused(pattern, &block)
    assert_match pattern, assert_raises(Gate::Refused, &block).message
  end

  test "a finding already on main does not block" do
    assert_equal ["Maintainer approval"], unmet(43)
    Gate.approve(43, "c05e8a91", "maintainer")
    assert_equal "merged", Gate.merge(43, "c05e8a91", "maintainer").state
  end

  test "a new critical finding blocks and asks for security approval" do
    assert_equal ["No new critical or high findings", "Maintainer approval", "Security engineer approval"], unmet(41)
    Gate.approve(41, "a1f09c2e", "maintainer")
    refused(/Blocked/) { Gate.merge(41, "a1f09c2e", "maintainer") }
  end

  test "a new commit resets approvals and refuses the old commit" do
    Gate.approve(41, "a1f09c2e", "maintainer")
    sha = Gate.push_fix(41, "a1f09c2e", "developer").head_sha
    assert_equal ["Maintainer approval"], unmet(41)
    refused(/branch moved/) { Gate.approve(41, "a1f09c2e", "maintainer") }
    Gate.approve(41, sha, "maintainer")
    assert Gate.mergeable?(mr(41))
  end

  test "a failed job blocks until a fix is pushed" do
    assert_includes unmet(42), "Pipeline passed"
    Gate.push_fix(42, "7be4d310", "developer")
    assert_not_includes unmet(42), "Pipeline passed"
  end

  test "only security dismisses, with a real reason" do
    id = mr(44).findings.find_by!(severity: "high").id
    refused(/Only a security/) { Gate.dismiss(44, "3d92fb67", "maintainer", id, "x" * 30) }
    refused(/at least 20/) { Gate.dismiss(44, "3d92fb67", "security", id, "test key") }
    Gate.dismiss(44, "3d92fb67", "security", id, "Placeholder string, never a live key.")
    assert_not_includes unmet(44), "No new critical or high findings"
    assert_includes unmet(44), "Security engineer approval"
  end

  test "roles are enforced" do
    refused(/cannot approve/) { Gate.approve(43, "c05e8a91", "developer") }
    refused(/Only a maintainer/) { Gate.merge(43, "c05e8a91", "security") }
    refused(/nothing to fix/) { Gate.push_fix(43, "c05e8a91", "developer") }
  end

  test "model text is checked and falls back to the scanner advice" do
    f = mr(41).findings.first
    assert_equal "did not name the file", Explainer.check(f, "Bad SQL.")
    assert_equal "played the finding down", Explainer.check(f, "invoices_finder.rb is safe.")
    assert_equal "proposed its own fix", Explainer.check(f, "To fix invoices_finder.rb, quote the value.")
    assert_nil Explainer.check(f, "invoices_finder.rb lets a caller rewrite the ORDER BY clause.")
    assert_match(/No model is configured/, Explainer.explain(f)[:source])
  end
end
