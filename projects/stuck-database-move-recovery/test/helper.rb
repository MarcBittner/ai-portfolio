require "minitest/autorun"
require "json"
require "move_recovery"

# A snapshot of a half-finished move. Each test changes only the facts it is about.
def evidence(old: {}, new: {}, **top)
  {
    "worker" => "gone",
    "journal" => MoveRecovery::STEP_IDS.to_h { |s| [s, "not started"] },
    "endpoint" => "old",
    "old" => { "volume" => "present", "server" => "running", "log_end" => "0/3000060" }.merge(old.transform_keys(&:to_s)),
    "new" => { "volume" => "absent", "data" => "none", "server" => "none", "log_received" => nil,
               "customer_rows" => 0 }.merge(new.transform_keys(&:to_s))
  }.merge(top.transform_keys(&:to_s))
end

# Facts of a new server that holds everything the stopped old server had.
def copied(**over)
  { volume: "present", data: "complete", server: "standby", log_received: "0/30000D8" }.merge(over)
end

# What each way out does after a kill at each moment, worked out by hand from the seven steps.
# Order: the two moments of every step, "before" (nothing done yet) then "after" (done, not written down).
BY_HAND = {
  "retry" => {
    "create_volume" => %w[clean leftover], "copy_data" => %w[clean stuck], "start_new" => %w[clean stuck],
    "stop_old" => %w[clean down], "promote_new" => %w[clean down], "switch_endpoint" => %w[clean clean],
    "retire_old" => %w[clean stuck]
  },
  "rollback" => {
    "create_volume" => %w[clean leftover], "copy_data" => %w[clean clean], "start_new" => %w[clean stuck],
    "stop_old" => %w[clean down], "promote_new" => %w[clean clean], "switch_endpoint" => %w[clean lost],
    "retire_old" => %w[lost down]
  }
}.transform_values do |steps|
  steps.flat_map { |s, (before, after)| [["before:#{s}", before], ["after:#{s}", after]] }.to_h
end

# The way the advice should go at each moment, by hand.
ADVICE_BY_HAND = {
  "create_volume" => %w[back back], "copy_data" => %w[back back], "start_new" => %w[back back],
  "stop_old" => %w[back back], "promote_new" => %w[back forward], "switch_endpoint" => %w[forward forward],
  "retire_old" => %w[forward forward]
}.flat_map { |s, (b, a)| [["before:#{s}", b], ["after:#{s}", a]] }.to_h
