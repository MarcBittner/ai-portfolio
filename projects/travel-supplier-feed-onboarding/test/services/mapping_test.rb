require "test_helper"

class MappingTest < ActiveSupport::TestCase
  COLUMNS = ["Conf No", "Guest", "Check-in", "Room Rev", "Comm", "Cur"].freeze

  test "rules map the sample feeds exactly" do
    FeedSample::ALL.each do |s|
      assert_equal s.expected, MappingRules.map(FeedSample.columns(s)), s.key
    end
  end

  test "validator keeps real columns and drops invented or reused ones" do
    proposal = { "ref" => "Conf No", "traveler" => "Passenger", "gross" => "Comm", "commission" => "Comm", "currency" => nil }
    r = MappingValidator.call(proposal, COLUMNS, MappingRules.map(COLUMNS))
    assert_equal "model", r.sources["ref"]
    assert_equal "Comm", r.mapping["gross"]
    assert_equal "model", r.sources["gross"]
    assert_equal "rules", r.sources["currency"]
    assert_equal "Guest", r.mapping["traveler"]
    assert(r.rejected.any? { |m| m.include?("Passenger") })
    assert(r.rejected.any? { |m| m.include?("reused") })
    assert_equal r.mapping.values.uniq.size, r.mapping.size
  end

  test "validator survives a non-object answer" do
    r = MappingValidator.call("nonsense", COLUMNS, MappingRules.map(COLUMNS))
    assert r.sources.values.all? { |s| s == "rules" }
  end

  test "proposer without a model uses rules and says so" do
    out = MappingProposer.call(FeedSample.find("hotel"))
    assert_equal "rules", out.tier
    assert_match(/No model/, out.note)
    assert_equal "Conf No", out.mapping["ref"]
  end

  test "proposer parses JSON out of chatty model text and validates it" do
    text = "Sure! ```json\n{\"ref\":\"Conf No\",\"traveler\":\"Guest\",\"start_on\":\"Departure\",\"gross\":\"Room Rev\",\"commission\":\"Comm\",\"currency\":\"Cur\"}\n```"
    reply = Gateway::Reply.new(text: text, tier: "fallback", label: "small model")
    Gateway.stub :chat, reply do
      out = MappingProposer.call(FeedSample.find("hotel"))
      assert_equal "fallback", out.tier
      assert_equal "model", out.sources["ref"]
      assert_equal "rules", out.sources["start_on"]
      assert_equal "Check-in", out.mapping["start_on"]
      assert_match(/Departure/, out.note)
    end
  end

  test "proposer tolerates unparseable model output" do
    Gateway.stub :chat, Gateway::Reply.new(text: "I cannot help", tier: "offline", label: "x") do
      out = MappingProposer.call(FeedSample.find("tour"))
      assert_match(/no JSON/, out.note)
      assert_equal FeedSample.find("tour").expected, out.mapping
    end
  end

  test "eval gate holds" do
    assert MappingEval.passes?, "score #{MappingEval.score}/#{MappingEval.total}"
    hard = MappingEval.run.find { |r| r.name.include?("hard") }
    assert_equal %w[ref start_on], hard.misses
  end
end
