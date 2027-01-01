# live_check.rb ADDRESS: the steps of the README's "Try it", against a running container.
require "json"
require "net/http"

BASE = ARGV.fetch(0)

def ask(path, body = nil)
  uri = URI(BASE + path)
  answer = body ? Net::HTTP.post(uri, JSON.generate(body), "Content-Type" => "application/json") : Net::HTTP.get_response(uri)
  [answer.code.to_i, JSON.parse(answer.body)]
end

def wait(id)
  600.times do
    _, run = ask("/api/runs/#{id}")
    return run["result"]["measured"] if run["status"] == "done"
    abort "FAILED: #{run}" if run["status"] == "failed"

    sleep 0.2
  end
  abort "FAILED: no result in two minutes"
end

def check(what, ok)
  puts "#{ok ? 'ok' : 'FAILED'}: #{what}"
  exit 1 unless ok
end

def trial(kill, move) = wait(ask("/api/runs", { kill: kill, move: move })[1]["id"])

check "health", ask("/health") == [200, { "ok" => true }]
back = trial("after:switch_endpoint", "rollback")
check "rollback loses #{back['missing']} confirmed writes", back["verdict"] == "lost" && back["missing"].positive? && back["db"] == "down"
ahead = trial("after:switch_endpoint", "advised")
check "advised way loses none of #{ahead['confirmed']}", ahead.values_at("verdict", "missing", "ended") == ["clean", 0, "finished"]
check "after step 4 the advice turns round", ask("/api/plan", { kill: "after:stop_old", answer_minutes: 12, promise: 99.95 })[1]["advice"]["move"] == "back"
stuck = trial("after:stop_old", "retry")
check "retry stops with the database down", stuck["verdict"] == "down"
needed = ask("/api/start")[1]["needed"]
check "six checks are needed", needed.size == 6
ends = ask("/api/sweeps", { looks: needed })[1]["ids"].map { |id| wait(id) }
check "14 kills, all clean", ends.size == 14 && ends.all? { |m| m["verdict"] == "clean" && m["missing"].zero? }
