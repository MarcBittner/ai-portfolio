require "test_helper"

class PolicyTest < ActiveSupport::TestCase
  def rules(claim, extra = "") = Policy.check_claim(claim, claim + extra).map { |f| f["rule"] }

  test "guarantee, but not 'not guaranteed'" do
    assert_equal ["GUARANTEE"], rules("Your income is guaranteed.")
    assert_empty rules("Returns are not guaranteed.")
  end

  test "best interests is not a superlative" do
    assert_empty rules("We put your best interests first.")
    assert_equal ["SUPERLATIVE"], rules("We are the best manager.")
  end

  test "gross without net" do
    assert_includes rules("The fund returned 12.0% gross since inception.", Evaluation::PP), "NET"
  end

  test "claims are split on sentence ends and newlines" do
    assert_equal ["A one.", "B two.", "C"], Policy.claims("A one. B two.\nC")
  end
end
