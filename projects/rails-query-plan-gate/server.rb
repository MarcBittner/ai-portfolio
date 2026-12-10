require "webrick"
require "json"
require_relative "lib/database"
require_relative "lib/gate"
require_relative "lib/reviewer"

$stdout.sync = true
INDEX = File.read(File.join(__dir__, "public", "index.html"))
ready = false

server = WEBrick::HTTPServer.new(Port: Integer(ENV.fetch("PORT", "8080")), BindAddress: "0.0.0.0")

def send_json(res, body, status = 200)
  res.status = status
  res["content-type"] = "application/json"
  res.body = JSON.generate(body)
end

server.mount_proc "/" do |req, res|
  case [req.request_method, req.path]
  in ["GET" | "HEAD", "/"]
    res["content-type"] = "text/html; charset=utf-8"
    res.body = INDEX
  in ["GET" | "HEAD", "/health"]
    send_json(res, { ok: ready }, ready ? 200 : 503)
  in ["GET", "/api/changes"]
    send_json(res, Changes::ALL.map { |c| c.to_h.except(:expect) })
  in ["GET", "/api/eval"]
    send_json(res, Gate.evaluate)
  in ["POST", "/api/run" | "/api/review" => path]
    input = JSON.parse(req.body.to_s[0, 2_000])
    change = Changes.find(input["id"])
    variant = input["variant"] == "fix" && change&.fix ? :fix : :head
    if change.nil?
      send_json(res, { error: "unknown change" }, 404)
    elsif path == "/api/run"
      out = Gate.run(change, variant)
      same = variant == :fix ? Gate.run(change, :head)[:result] == out[:result] : nil
      send_json(res, out.except(:result).merge(variant: variant, same_answer: same, comment: Gate.comment(change, out)))
    else
      send_json(res, Reviewer.review(change, Gate.run(change, :head), visitor: req["x-forwarded-for"]))
    end
  else
    send_json(res, { error: "not found" }, 404)
  end
rescue JSON::ParserError, TypeError
  send_json(res, { error: "bad request" }, 400)
end

trap("TERM") { server.shutdown }
trap("INT") { server.shutdown }
Thread.new do
  Database.boot!
  ready = true
  puts "database ready"
rescue StandardError => e
  warn "database failed: #{e.message}"
  exit!(1)
end
server.start
