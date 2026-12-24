require_relative "test_helper"

class PostingTest < ActiveSupport::TestCase
  setup { @desk = Desk.open! }

  def matched(trace, channel = nil) = Matching.run!(pay(@desk, trace, channel))
  def post_it(p, key: "k#{p.id}", approval: nil) = Poster.post(@desk, p.id, key:, actor: "test", approval:)

  test "exact invoice numbers are ready, post once and balance" do
    p = matched("ACH-77120", "ACH")
    assert_equal "ready", p.status
    assert_equal 201, post_it(p).http_status
    again = post_it(p)
    assert again.replayed
    books = Reconciliation.new(@desk)
    assert_equal 6_752_50, books.cash_posted
    assert books.balanced?
    assert_equal 1, ErpSyncJob.jobs.size
  end

  test "discount is taken only inside the window" do
    assert_equal "ready", matched("LBX-30981").status
    late = matched("ACH-77188")
    assert_equal "review", late.status
    assert_match "window", late.proposal["flags"].join
    assert_equal 409, post_it(late).http_status
    assert_equal 201, post_it(late, approval: "customer agreed").http_status
    assert_equal 160_00, @desk.invoices.find_by!(number: "10431").open_cents
  end

  test "a second copy of the same bank trace is held" do
    assert_equal "duplicate", matched("ACH-77120", "Lockbox advice").status
  end

  test "an instruction in the note is flagged and never auto posted" do
    p = matched("ACH-77230")
    assert_equal "review", p.status
    assert_match "instruction", p.proposal["flags"].join
    assert_equal "10442", p.proposal["lines"].sole["number"], "a number before a full stop is still read"
    assert_equal 1_180_00, @desk.invoices.find_by!(number: "10442").open_cents
  end

  test "a model answer that does not add up is rejected" do
    Llm.client = ->(*) { Llm::Reply.new("10442", "stub") }
    p = matched("WIRE-5521")
    assert_equal "10440", p.proposal["lines"].sole["number"]
    assert_match "rejected", p.proposal["how"]
  end

  test "a model answer that adds up is used but still needs a person" do
    Llm.client = ->(*) { Llm::Reply.new("10440", "stub") }
    p = matched("WIRE-5521")
    assert_equal "review", p.status
    assert_match "Model", p.proposal["how"]
  end

  test "simultaneous requests with one key post once" do
    p = matched("ACH-77120", "ACH")
    results = Array.new(5) { Thread.new { ActiveRecord::Base.connection_pool.with_connection { post_it(p, key: "same") } } }.map(&:value)
    assert_equal 1, results.count { _1.http_status == 201 }
    assert_equal 4, results.count(&:replayed)
    assert_equal 1, ErpSync.count
  end

  test "different keys racing on one payment post once" do
    p = matched("ACH-77120", "ACH")
    results = Array.new(4) { |i| Thread.new { ActiveRecord::Base.connection_pool.with_connection { post_it(p, key: "k#{i}") } } }.map(&:value)
    assert_equal [201, 409, 409, 409], results.map(&:http_status).sort
  end

  test "the customer note states what stays open after this payment" do
    p = matched("LBX-30984")
    assert_match "$250.00 is still open", CustomerNote.draft(p)
  end

  test "a figure the model made up rejects its draft" do
    p = matched("LBX-30984")
    Llm.client = ->(*) { Llm::Reply.new("You still owe $999.00.", "stub") }
    assert_match "Template used", CustomerNote.draft(p)
  end

  test "a key reused for another request is refused" do
    a = matched("ACH-77120", "ACH")
    b = matched("LBX-30981")
    post_it(a, key: "x")
    assert_equal 422, post_it(b, key: "x").http_status
  end
end
