require "test_helper"

class ProposalVerifierTest < ActiveSupport::TestCase
  DESCRIPTION = SubmissionsController::SAMPLES["bakery"][:description]

  def check(description: DESCRIPTION, **overrides)
    proposal = { class_code: "bakery", guidance_id: "HM-4.1",
                 guidance_quote: Catalog.passage("HM-4.1")["text"] }.merge(overrides)
    ProposalVerifier.new.call(proposal, description: description, passages: [ Catalog.passage("HM-4.1") ], source: "test")
  end

  test "a grounded answer passes" do
    assert check.verified?
  end

  test "an unknown class is rejected" do
    assert check(class_code: "fireworks").rejected?
  end

  test "thin support, wrong guidelines and invented quotes are not trusted" do
    [ { description: "A bakery." }, { guidance_id: "HM-9.9" },
      { guidance_quote: "All bakeries are pre-approved without inspection." }, { class_code: "roofing" } ].each do |bad|
      insight = check(**bad)
      assert_equal "needs_review", insight.status, bad.inspect
      assert insight.problems.any?
    end
  end
end
