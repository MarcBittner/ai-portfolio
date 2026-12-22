require "test_helper"

class ProposalVerifierTest < ActiveSupport::TestCase
  DESCRIPTION = SubmissionsController::SAMPLES["bakery"][:description]

  def check(**overrides)
    proposal = { class_code: "bakery", evidence: %w[bakery ovens], guidance_id: "HM-4.1",
                 guidance_quote: Catalog.passage("HM-4.1")["text"] }.merge(overrides)
    ProposalVerifier.new.call(proposal, description: DESCRIPTION, passages: [ Catalog.passage("HM-4.1") ], source: "test")
  end

  test "a grounded answer passes" do
    assert check.verified?
  end

  test "an unknown class is rejected" do
    assert check(class_code: "fireworks").rejected?
  end

  test "invented words, guidelines and quotes are not trusted" do
    [ { evidence: %w[bakery warehouse] }, { evidence: [] }, { guidance_id: "HM-9.9" },
      { guidance_quote: "All bakeries are pre-approved without inspection." }, { class_code: "roofing" } ].each do |bad|
      insight = check(**bad)
      assert_equal "needs_review", insight.status, bad.inspect
      assert insight.problems.any?
    end
  end
end
