require "test_helper"

class WorkflowTest < ActiveSupport::TestCase
  test "a checked class is priced by every carrier" do
    submission = submit
    assert_equal "quoted", submission.status
    assert_equal Catalog.carriers.size, submission.quotes.size
    assert_equal %w[Retrieve Propose Check Price], submission.trace.map { |s| s["name"] }
  end

  test "a vague description is not priced until a person confirms" do
    submission = submit(**SubmissionsController::SAMPLES["vague"])
    assert_equal "needs_review", submission.status
    assert_empty submission.quotes

    QuoteWorkflow.new.confirm_class(submission, "it_consulting")
    assert_equal "quoted", submission.status
  end

  test "a model that invents a guideline prices nothing" do
    submission = QuoteWorkflow.new.submit(Submission.new(bakery), simulate_bad_answer: true)
    assert_equal "needs_review", submission.status
    assert_empty submission.quotes
  end

  test "a model that is down falls back to the built-in reader" do
    down = ModelClassifier.new(url: "http://model.test", http: ->(_) { raise Errno::ECONNREFUSED })
    submission = QuoteWorkflow.new(classifier: down).submit(Submission.new(bakery))
    assert_equal "built-in reader", submission.insight["source"]
    assert_includes submission.trace.map { |s| s["name"] }, "Fallback"
  end

  test "a model answer is read and checked like any other" do
    answer = { class_code: "bakery", evidence: %w[bakery bread], guidance_id: "HM-4.1", guidance_quote: Catalog.passage("HM-4.1")["text"] }
    body = { choices: [ { message: { content: "```json\n#{answer.to_json}\n```" } } ] }.to_json
    model = ModelClassifier.new(url: "http://model.test", http: ->(_) { body })
    assert QuoteWorkflow.new(classifier: model).submit(Submission.new(bakery)).insight_record.verified?
  end

  test "an expired quote cannot be bound" do
    quote = submit.offered.first
    quote.update!(expires_on: Date.yesterday)
    assert_raises(Binder::Refused) { Binder.new.call(quote, idempotency_key: "k") }
  end
end
