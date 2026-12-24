require "test_helper"

class PaymentsTest < ActionDispatch::IntegrationTest
  setup do
    SampleData.load!
    post "/api/intake"
    @claim = Claim.find_by!(number: "CLM-00001")
    @adjuster = @claim.adjuster
    @supervisor = Adjuster.find_by!(supervisor: true)
  end

  def pay(amount, key: SecureRandom.uuid, actor: @adjuster)
    post "/api/claims/#{@claim.id}/payments", params: { actor_id: actor.id, amount:, payee: "Acme Restoration", request_key: key }, as: :json
  end

  test "within authority is issued at once and a repeated key pays once" do
    2.times { pay("2500", key: "k1") }
    assert_response :created
    assert_equal 1, @claim.payments.count
    assert_equal 250_000, @claim.reload.paid_cents
  end

  test "above authority waits for a different person with enough authority" do
    pay("12000")
    payment = @claim.payments.sole
    assert_equal "pending_approval", payment.status
    post "/api/payments/#{payment.id}/approve", params: { actor_id: @adjuster.id }, as: :json
    assert_response :unprocessable_content
    post "/api/payments/#{payment.id}/approve", params: { actor_id: @supervisor.id }, as: :json
    assert_response :success
    assert_equal 1_200_000, @claim.reload.paid_cents
    post "/api/payments/#{payment.id}/approve", params: { actor_id: @supervisor.id }, as: :json
    assert_response :unprocessable_content
  end

  test "pending money counts against the reserve" do
    pay("12000")
    pay("9000")
    assert_response :unprocessable_content
    assert_match "left in reserve", response.parsed_body["error"]
  end

  test "another adjuster cannot pay and bad amounts are refused" do
    pay("100", actor: Adjuster.where(supervisor: false).where.not(id: @adjuster.id).first)
    assert_response :unprocessable_content
    pay("-5")
    assert_response :unprocessable_content
    assert_equal 0, @claim.payments.count
  end

  test "a corrected held report opens its claim" do
    held = LossReport.find_by!(status: "held")
    patch "/api/reports/#{held.id}", params: { body: held.body.sub("HO-10321", "HO-10488") }, as: :json
    assert_equal "opened", held.reload.status
  end

  test "a supervisor cannot alone issue above the limit of the claim's adjuster" do
    @claim.update!(reserve_cents: 3_000_000)
    pay("20000", actor: @supervisor)
    payment = @claim.payments.sole
    assert_equal "pending_approval", payment.status
    assert_equal 0, @claim.reload.paid_cents
    post "/api/payments/#{payment.id}/approve", params: { actor_id: @supervisor.id }, as: :json
    assert_response :unprocessable_content
    second = Adjuster.where(supervisor: true).where.not(id: @supervisor.id).first
    post "/api/payments/#{payment.id}/approve", params: { actor_id: second.id }, as: :json
    assert_response :success
    assert_equal 2_000_000, @claim.reload.paid_cents
  end

  test "refused payments and refused approvals are in the file history" do
    pay("abc")
    pay("999999")
    pay("12000")
    post "/api/payments/#{@claim.payments.sole.id}/approve", params: { actor_id: @adjuster.id }, as: :json
    assert_response :unprocessable_content
    refused = @claim.events.pluck(:message).grep(/\ARefused/)
    assert_equal 3, refused.size
    assert_match "cannot approve your own request", refused.last
  end

  test "reset starts the claim numbers again" do
    SampleData.load!
    post "/api/intake"
    assert Claim.exists?(number: "CLM-00001")
  end
end
