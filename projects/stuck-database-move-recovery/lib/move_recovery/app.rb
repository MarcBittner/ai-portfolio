require "sinatra/base"
require "move_recovery"
require "move_recovery/follow_up"
require "move_recovery/runner"

module MoveRecovery
  class App < Sinatra::Base
    BODY_LIMIT = 20_000
    RECORDED = JSON.parse(File.read(File.expand_path("../../data/recorded.json", __dir__))).freeze
    POLICY = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'".freeze

    NO_PAGE = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">' \
              '<title>No page here</title><link rel="stylesheet" href="/style.css">' \
              '<main><h1>There is no page at this address.</h1><p><a href="/">Open the stopped database move</a></p></main></html>'.freeze

    set :public_folder, File.expand_path("../../public", __dir__)
    set :show_exceptions, false
    set :raise_errors, false
    set :host_authorization, permitted_hosts: []
    # No sign-in, no cookies and nothing stored per visitor: there is no session to protect.
    disable :protection, :sessions, :logging
    set :runner, Runner.new

    before do
      headers "Content-Security-Policy" => POLICY, "X-Content-Type-Options" => "nosniff", "Referrer-Policy" => "no-referrer"
      cache_control :no_store if request.path_info.start_with?("/api")
    end

    get("/") { send_file File.join(settings.public_folder, "index.html") }
    get("/health") { reply("ok" => true) }

    get "/api/start" do
      reply("kills" => KILLS.map { |k| { "id" => k, "label" => MoveRecovery.kill_label(k) } },
            "steps" => STEPS.map(&:to_h), "needed" => needed_checks, "recorded_at" => RECORDED["at"],
            "examples" => EXAMPLES.map { |name, ev| { "name" => name, "evidence" => ev } })
    end

    # Everything the page says about one kill moment and one set of checks.
    post "/api/plan" do
      input = body_json
      kill, looks = kill_of(input), looks_of(input)
      minutes = number(input, "answer_minutes", 0, 1440)
      promise = number(input, "promise", 90, 99.999)
      ev = RECORDED["evidence"].fetch(kill)
      up = Evidence.customer_up?(ev)
      reply(reading(ev).merge(
              "forecast" => MOVES.to_h { |m| [m, Predict.kill(kill, move: m, looks: m == "retry" ? looks : [])] },
              "budget" => Budget.spend(answer_minutes: up ? 0 : minutes, repair_seconds: 0, promise: promise),
              "sweep" => KILLS.to_h { |k| [k, Predict.kill(k, move: "retry", looks: looks)] },
              "runbook" => FollowUp.runbook(kill, ev, looks), "test" => FollowUp.test(kill, looks)
            ))
    end

    post "/api/evidence" do
      ev = Evidence.check(body_json)
      reply(reading(ev).merge("forecast" => MOVES.to_h { |m| [m, Predict.from(ev, move: m)] }))
    end

    post "/api/runs" do
      input = body_json
      move = input["move"]
      refuse(422, "move: must be #{MOVES.join(', ')}") unless MOVES.include?(move)
      status 202
      reply("id" => settings.runner.add(kill_of(input), move, looks_of(input)))
    end

    post "/api/sweeps" do
      status 202
      reply("ids" => settings.runner.add_sweep(looks_of(body_json)))
    end

    get "/api/runs/:id" do
      run = settings.runner.find(params["id"])
      refuse(404, "This run is not known any more. The server was restarted or the run is old. Press the button again.") unless run
      reply(run)
    end

    error(Runner::Full) { refuse(429, "Too many trials are waiting for the two database servers. Try again in a minute.") }
    error(BadEvidence) { refuse(422, *env["sinatra.error"].problems) }
    error { refuse(500, "The server hit an error of its own. Nothing was changed.") }
    not_found do
      next response.body unless response.body.empty?
      refuse(404, "There is nothing at this address.") if request.path_info.start_with?("/api")

      content_type :html
      NO_PAGE
    end

    helpers do
      def reply(value)
        content_type :json
        JSON.generate(value)
      end

      def refuse(code, *problems) = halt(code, { "Content-Type" => "application/json" }, JSON.generate("errors" => problems))

      def body_json
        request.body.rewind if request.body.respond_to?(:rewind)
        text = String.new(request.body.read(BODY_LIMIT + 1) || "")
        refuse(413, "That is more than #{BODY_LIMIT} characters.") if text.bytesize > BODY_LIMIT
        value = JSON.parse(text.force_encoding("UTF-8"))
        refuse(422, "The input must be one JSON object.") unless value.is_a?(Hash)
        value
      rescue JSON::ParserError, EncodingError
        refuse(400, "This is not valid JSON. Check for a missing quote, comma or bracket.")
      end

      def kill_of(input) = KILLS.include?(input["kill"]) ? input["kill"] : refuse(422, "kill: is not one of the #{KILLS.size} moments")

      def looks_of(input)
        looks = input.fetch("looks", [])
        refuse(422, "looks: must be a list of step names") unless looks.is_a?(Array) && (looks - STEP_IDS).empty?
        STEP_IDS & looks
      end

      def number(input, name, low, high)
        value = input[name]
        return value if value.is_a?(Numeric) && value.between?(low, high)

        refuse(422, "#{name}: must be a number from #{low} to #{high}")
      end

      def reading(evidence)
        { "evidence" => evidence, "advice" => Advice.for(evidence), "happened" => Evidence.happened(evidence),
          "customer_up" => Evidence.customer_up?(evidence) }
      end

      def needed_checks
        STEP_IDS.reject { |s| Predict.kill("after:#{s}", move: "retry")["verdict"] == "clean" }
      end
    end

    base = RECORDED["evidence"]
    change = lambda do |kill, **parts|
      ev = JSON.parse(JSON.generate(base.fetch(kill)))
      parts.each { |k, v| v.is_a?(Hash) ? ev[k.to_s].merge!(v.transform_keys(&:to_s)) : ev[k.to_s] = v }
      ev
    end
    behind = lambda do |kill|
      last = base.fetch(kill)["old"]["log_end"]
      Lsn.to_s(Lsn.to_i(last) - 0x2000)
    end
    EXAMPLES = {
      "The new copy is behind" => change.call("after:promote_new", new: { log_received: behind.call("after:promote_new") }),
      "Someone started the old server again" => change.call("after:switch_endpoint", old: { server: "running" }),
      "The worker is still running" => change.call("after:stop_old", worker: "running"),
      "The old volume is deleted and the copy is cut short" =>
        change.call("before:start_new", old: { volume: "deleted", server: "stopped", log_end: nil }, new: { data: "partial" })
    }.freeze
  end
end
