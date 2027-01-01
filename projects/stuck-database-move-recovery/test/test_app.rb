require "helper"
require "rack/test"
require "move_recovery/app"

class TestApp < Minitest::Test
  include Rack::Test::Methods

  # Stands in for the servers, so that the queue can be held still.
  class SlowBench
    def initialize = @gate = Queue.new
    def open(count) = count.times { @gate << true }

    def run(kill:, move:, looks:, on_evidence:)
      on_evidence.call("kill" => kill)
      raise "disk full" if @gate.pop == :break

      { "kill" => kill, "move" => move, "looks" => looks }
    end

    def break = @gate << :break
  end

  def setup
    @bench = SlowBench.new
    app.set :runner, MoveRecovery::Runner.new(bench: @bench)
  end

  def app = MoveRecovery::App

  def send_json(path, value)
    post path, value.is_a?(String) ? value : JSON.generate(value), "CONTENT_TYPE" => "application/json"
    JSON.parse(last_response.body)
  end

  def plan(**over) = send_json("/api/plan", { kill: "after:stop_old", looks: [], answer_minutes: 12, promise: 99.95 }.merge(over))

  def wait_until(id, status)
    200.times do
      get "/api/runs/#{id}"
      run = JSON.parse(last_response.body)
      return run if run["status"] == status

      sleep 0.01
    end
    flunk "run never became #{status}"
  end

  def test_plan_for_a_database_that_is_down
    out = plan
    assert_equal [false, "back", 56], [out["customer_up"], out["advice"]["move"], out["budget"]["percent_of_month"]]
    assert_equal 6, out["sweep"].values.count { |s| s["verdict"] != "clean" }
  end

  def test_the_runbook_follows_the_ticked_checks
    assert_match(/Do not press Retry/, plan["runbook"])
    checked = plan(looks: ["stop_old"])["runbook"]
    refute_match(/Do not press Retry/, checked)
    assert_match(/Do not press Roll back/, checked)
  end

  def test_an_unknown_page_leads_back_and_an_unknown_call_answers_in_json
    get "/nope"
    assert_equal [404, true], [last_response.status, last_response.body.include?('<a href="/">')]
    get "/api/nope"
    assert_equal [404, ["There is nothing at this address."]], [last_response.status, JSON.parse(last_response.body)["errors"]]
  end

  def test_waiting_costs_nothing_while_the_customer_can_write
    assert_equal 0, plan(kill: "after:switch_endpoint")["budget"]["percent_of_month"]
  end

  def test_wrong_input_is_named_not_crashed_on
    [["/api/plan", "{", 400], ["/api/plan", "[]", 422], ["/api/plan", "\xFF", 400], ["/api/plan", "", 400],
     ["/api/plan", "x" * 20_001, 413], ["/api/evidence", {}, 422], ["/api/runs", { move: "rm", kill: "x" }, 422],
     ["/api/runs", { move: "retry", kill: "after:stop_old; ls" }, 422], ["/api/sweeps", { looks: "all" }, 422],
     ["/api/sweeps", { looks: [["stop_old"]] }, 422]].each do |path, value, code|
      errors = send_json(path, value)["errors"]
      assert_equal code, last_response.status, path
      refute_empty errors
    end
    [nil, "12", -1, 9999].each { |m| assert_match(/answer_minutes/, plan(answer_minutes: m)["errors"].first) }
  end

  def test_json_sent_without_its_content_type_is_still_read
    post "/api/evidence", JSON.generate(evidence), "CONTENT_TYPE" => "application/x-www-form-urlencoded"
    assert_equal 200, last_response.status, last_response.body
  end

  def test_own_evidence_changes_the_advice
    get "/api/start"
    moves = JSON.parse(last_response.body)["examples"].map { |e| send_json("/api/evidence", e["evidence"])["advice"]["move"] }
    assert_equal %w[back stop wait stop], moves
  end

  def test_two_presses_of_one_button_share_one_trial
    first = send_json("/api/runs", kill: "after:stop_old", move: "retry")["id"]
    assert_equal first, send_json("/api/runs", kill: "after:stop_old", move: "retry")["id"]
    refute_equal first, send_json("/api/runs", kill: "after:stop_old", move: "rollback")["id"]
    @bench.open(2)
    assert_equal "after:stop_old", wait_until(first, "done")["result"]["kill"]
  end

  def test_a_single_trial_goes_before_a_sweep
    sweep = send_json("/api/sweeps", looks: [])["ids"]
    wait_until(sweep.first, "running")
    single = send_json("/api/runs", kill: "after:stop_old", move: "advised")["id"]
    get "/api/runs/#{single}"
    assert_equal 1, JSON.parse(last_response.body)["ahead"]
    @bench.open(2)
    wait_until(single, "done")
    get "/api/runs/#{sweep.last}"
    assert_equal "waiting", JSON.parse(last_response.body)["status"]
  end

  def test_a_full_queue_says_so
    codes = MoveRecovery::STEP_IDS.first(5).map { |s| send_json("/api/sweeps", looks: [s]) && last_response.status }
    assert_equal 429, codes.last
  end

  def test_a_broken_trial_is_told_and_the_next_one_runs
    first = send_json("/api/runs", kill: "after:stop_old", move: "retry")["id"]
    second = send_json("/api/runs", kill: "after:stop_old", move: "advised")["id"]
    @bench.break
    @bench.open(1)
    assert_match(/broke off/, wait_until(first, "failed")["error"])
    wait_until(second, "done")
  end

  def test_an_unknown_run_says_press_again
    get "/api/runs/nope"
    assert_equal 404, last_response.status
    assert_match(/Press the button again/, last_response.body)
  end
end
