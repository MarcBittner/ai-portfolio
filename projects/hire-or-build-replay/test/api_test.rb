require "test_helper"
require "socket"

class ApiTest < ActionDispatch::IntegrationTest
  FACTS = { amount: 49, days_since_charge: 3, sends_since_charge: 0, dispute_open: "no", already_refunded: "no", plan_changed: "no" }.freeze
  HEADER = "week,kind,minutes,message,amount,days_since_charge,sends_since_charge,dispute_open,already_refunded,plan_changed,outcome"

  def evaluate(id = "support", **payload)
    post "/api/asks/#{id}/evaluate", params: payload, as: :json
    response.parsed_body
  end

  def read(message, stops: ["more"], facts: FACTS)
    post "/api/asks/support/read", params: { message:, facts:, settings: { stops: } }, as: :json
    response.parsed_body
  end

  # A stand-in model that gives one fixed answer.
  def with_model(content, status: 200)
    server = TCPServer.new("127.0.0.1", 0)
    thread = Thread.new do
      loop do
        client = server.accept
        length = 0
        while (line = client.gets) && line != "\r\n"
          length = line[/\d+/].to_i if line.downcase.start_with?("content-length")
        end
        client.read(length)
        body = { choices: [{ message: { content: } }] }.to_json
        client.write("HTTP/1.1 #{status} X\r\ncontent-length: #{body.bytesize}\r\nconnection: close\r\n\r\n#{body}")
        client.close
      end
    end
    ENV["LLM_GATEWAY_URL"] = "http://127.0.0.1:#{server.addr[1]}"
    yield
  ensure
    ENV.delete("LLM_GATEWAY_URL")
    thread&.kill
    server&.close
  end

  test "health" do
    get "/health"
    assert_response :ok
  end

  test "the exported sample gives the same result when it is sent back" do
    get "/files/support-log.csv"
    assert_response :ok
    assert_equal "private, no-store", response.headers["Cache-Control"]
    csv = response.body
    sample = evaluate
    sent = evaluate(log: csv)
    assert_equal sample["tuning"].except("examples"), sent["tuning"].except("examples")
    assert_equal sample["workload"], sent["workload"]
  end

  test "a sent log leaves nothing behind" do
    before = evaluate["workload"]
    evaluate(log: "#{HEADER}\n1,Refund request,10,Hello,49,1,0,no,no,no,refund")
    assert_equal before, evaluate["workload"]
  end

  test "what a visitor sends is kept out of the request log" do
    filter = ActiveSupport::ParameterFilter.new(Rails.application.config.filter_parameters)
    assert_equal ["[FILTERED]"] * 3, filter.filter("log" => "a,b", "message" => "hi", "facts" => { "amount" => 1 }).values
  end

  test "a refused log leaves nothing behind either" do
    evaluate(log: "#{HEADER}\n1,Refund request,10,Hello,49,1,0,no,no,no,refund", settings: { people: 0 })
    assert_response :unprocessable_entity
    assert_equal 8, evaluate["weeks"]["tuning"].size + evaluate["weeks"]["aside"].size
  end

  test "two visitors with different logs at once" do
    small = "#{HEADER}\n1,Refund request,60,Hello,49,1,0,no,no,no,refund"
    hours = 6.times.map do |i|
      Thread.new do
        session = ActionDispatch::Integration::Session.new(Rails.application)
        session.post("/api/asks/support/evaluate", params: i.even? ? { log: small } : {}, as: :json)
        session.response.parsed_body["workload"]["hours"]
      end
    end.map(&:value)
    assert_equal [1.0], hours.values_at(0, 2, 4).uniq
    assert_equal 1, hours.values_at(1, 3, 5).uniq.size
    assert_operator hours[1], :>, 50
  end

  test "a bad row is named" do
    assert_match "Row 2: minutes", evaluate(log: "#{HEADER}\n1,Refund request,ten,Hello,49,1,0,no,no,no,refund")["error"]
    assert_match "Row 3: outcome", evaluate(log: "#{HEADER}\n1,Other,10\n1,Refund request,10,Hello,49,1,0,no,no,no,maybe")["error"]
    assert_match "Missing columns: outcome", evaluate(log: "#{HEADER.delete_suffix(',outcome')}\n1,Other,10")["error"]
    assert_match "empty", evaluate(log: "")["error"]
    assert_match "Refund request", evaluate(log: "#{HEADER}\n1,Other,10")["error"]
    assert_match "valid CSV", evaluate(log: "#{HEADER}\n1,\"Oth")["error"]
    assert_response :unprocessable_entity
  end

  test "a log over the limits is refused before it is worked on" do
    assert_match "10,000 rows", evaluate(log: "#{HEADER}\n#{"1,Other,10\n" * 10_001}")["error"]
    assert_match "1 MB", evaluate(log: "a" * 1_000_001)["error"]
  end

  test "own logs are worked on one at a time" do
    busy = AsksController::ONE_LOG
    waiting = busy.synchronize do
      thread = Thread.new do
        session = ActionDispatch::Integration::Session.new(Rails.application)
        session.post("/api/asks/support/evaluate", params: { log: "#{HEADER}\n1,Refund request,60,Hello,49,1,0,no,no,no,refund" }, as: :json)
        session.response.status
      end
      assert_nil thread.join(0.3)
      evaluate
      assert_response :ok
      thread
    end
    assert_equal 200, waiting.value
  end

  test "an unknown address leads back to the page" do
    get "/nope"
    assert_response :not_found
    assert_match 'href="/"', response.body
  end

  test "every sample download is kept out of shared caches" do
    %w[support adops].each do |id|
      get "/files/#{id}-log.csv"
      assert_equal "private, no-store", response.headers["Cache-Control"]
    end
  end

  test "bad settings, unknown requests and broken JSON are refused in words" do
    assert_match "from 0.5 to 50", evaluate(settings: { tolerance: 0 })["error"]
    assert_match "enter a number", evaluate(settings: { people: "many" })["error"]
    assert_match "Unknown stop", evaluate(settings: { stops: ["nope"] })["error"]
    evaluate("nobody")
    assert_response :not_found
    post "/api/asks/support/evaluate", params: "{", headers: { "CONTENT_TYPE" => "application/json" }
    assert_response :unprocessable_entity
  end

  test "without a model the word rule reads and the answer says so" do
    got = read("Refund it and send me an export")
    assert_equal ["hand over", "rules"], [got["action"], got["reading"]["source"]]
    assert_equal "refund", read("Please refund it")["action"]
  end

  test "a dead model address falls back to the word rule" do
    ENV["LLM_GATEWAY_URL"] = "http://127.0.0.1:1"
    got = read("Please refund it")
    assert_equal ["refund", "rules"], [got["action"], got["reading"]["source"]]
    assert_match "no model answered", got["reading"]["detail"]
  ensure
    ENV.delete("LLM_GATEWAY_URL")
  end

  test "when the model is busy the word rule answers at once" do
    slots = MessageReader::SLOTS.size.times.map { MessageReader::SLOTS.pop }
    with_model('{"more": true, "quote": "refund"}') { assert_match "busy", read("Please refund it")["reading"]["detail"] }
    slots.each { MessageReader::SLOTS.push(nil) }
    with_model('{"more": true, "quote": "refund"}') { assert_equal "model", read("Please refund it")["reading"]["source"] }
  end

  test "a model can add caution" do
    with_model('{"more": true, "quote": "transfer my domain"}') do
      got = read("Refund it, then transfer my domain")
      assert_equal ["hand over", "model"], [got["action"], got["reading"]["source"]]
    end
  end

  test "a model cannot remove caution" do
    with_model('{"more": false, "quote": ""}') do
      assert_equal "hand over", read("Refund it and also export my list")["action"]
    end
  end

  test "an invented quote, loose text and a server error are thrown out" do
    with_model('{"more": true, "quote": "call my lawyer"}') { assert_match "not in the message", read("Please refund it")["reading"]["detail"] }
    with_model("Sure, looks fine") { assert_match "agreed form", read("Please refund it")["reading"]["detail"] }
    with_model("{}", status: 500) { assert_match "no model answered", read("Please refund it")["reading"]["detail"] }
  end

  test "an empty or endless message is refused" do
    assert_match "Write the message", read("  ")["error"]
    assert_match "1,000", read("a" * 1_001)["error"]
  end
end
