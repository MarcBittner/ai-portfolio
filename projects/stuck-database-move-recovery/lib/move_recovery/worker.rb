# One worker process: worker.rb FOLDER MOVE LOOKS KILL. It is a process of its own so that a kill is a kill.
require "json"
require "move_recovery"
require "move_recovery/real_machine"
require "move_recovery/journal"

folder, move, looks, kill = ARGV
log = File.open(File.join(folder, "log.jsonl"), "a")
who = kill.to_s.empty? ? "recovery" : "worker"
write = lambda do |text, out|
  log.write("#{JSON.generate('at' => Time.now.to_f, 'who' => who, 'text' => text, 'out' => out)}\n")
  log.flush
end

machine = MoveRecovery::RealMachine.new(folder, note: write)
journal = MoveRecovery::Journal.new(File.join(folder, "journal.sqlite3"))
operation = MoveRecovery::Operation.new(
  machine, journal,
  looks: looks.to_s.split(","), kill: kill.to_s.empty? ? nil : kill,
  on_kill: -> { Process.kill(:KILL, Process.pid); sleep }, note: ->(text) { write.call("# #{text}", nil) }
)

result = begin
  { "ended" => operation.public_send(move) }
rescue MoveRecovery::StepFailed => e
  { "ended" => "stuck", "error" => e.message }
end
File.write(File.join(folder, "result.json"), JSON.generate(result))
