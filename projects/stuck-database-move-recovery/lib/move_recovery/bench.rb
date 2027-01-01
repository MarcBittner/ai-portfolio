require "rbconfig"
require "tmpdir"
require "move_recovery"
require "move_recovery/real_machine"
require "move_recovery/journal"
require "move_recovery/customer"

module MoveRecovery
  # One full trial on real servers: start the move, kill its worker, read the evidence, take one way out, count.
  module Bench
    ROOT = ENV.fetch("BENCH_DIR") { File.join(Dir.tmpdir, "move-bench") }
    TEMPLATE = ENV.fetch("PG_TEMPLATE", "/app/template")
    WORKER_SECONDS = 60

    module_function

    def run(kill:, move: nil, looks: [], on_evidence: nil)
      folder = File.join(ROOT, "w#{Process.pid}-#{rand(1 << 32).to_s(36)}")
      machine = RealMachine.build(folder, TEMPLATE)
      customer = Customer.new(machine.address)
      customer.wait_for(20)
      raise "the worker was not killed" unless worker(folder, "retry", [], kill).signaled?

      killed_at = Time.now.to_f
      sleep 0.3
      wait_for_counters(machine)
      journal = Journal.new(File.join(folder, "journal.sqlite3"))
      evidence = Evidence.collect(machine, journal)
      journal.disconnect
      on_evidence&.call(evidence)
      return { "kill" => kill, "evidence" => evidence } unless move

      started = Process.clock_gettime(Process::CLOCK_MONOTONIC)
      worker(folder, move, looks, nil)
      repair = Process.clock_gettime(Process::CLOCK_MONOTONIC) - started
      sleep 0.3
      customer.finish
      measured = measure(machine, customer, JSON.parse(File.read(File.join(folder, "result.json"))))
      { "kill" => kill, "move" => move, "looks" => looks, "evidence" => evidence,
        "predicted" => Predict.kill(kill, move: move, looks: looks),
        "measured" => measured.merge("repair_seconds" => repair.round(2)),
        "log" => read_log(folder, killed_at), "at" => Time.now.utc.strftime("%Y-%m-%d %H:%M:%S UTC") }
    ensure
      customer&.finish
      machine&.destroy
      FileUtils.rm_rf(folder) if folder
      collect_dead
    end

    # PostgreSQL publishes its row counters about once a second.
    def wait_for_counters(machine)
      id = machine.endpoint
      return if id == "vol-old"

      60.times { machine.customer_rows(id).zero? ? sleep(0.025) : break }
    end

    def measure(machine, customer, result)
      db = machine.up? ? "up" : "down"
      spare = result["ended"] == "stuck" ? 0 : (machine.new_volumes - [machine.endpoint]).size
      gap = customer.longest_gap
      kept = kept_ids(machine)
      missing = customer.confirmed - kept
      Outcome.build(ended: result["ended"], db: db, lost: missing.any?, leftovers: spare, error: result["error"])
             .merge("confirmed" => customer.confirmed.size, "kept" => customer.confirmed.size - missing.size,
                    "missing" => missing.size, "gap_seconds" => gap.round(2))
    end

    # Every write that is still on some volume. A stopped server is started once more to be counted.
    def kept_ids(machine)
      machine.volumes.flat_map do |id|
        next [] if machine.data(id) != "complete" || machine.server(id) == "standby"

        machine.start(id) if machine.server(id) == "none"
        machine.connect(machine.socket(id)) { |c| c.exec("SELECT id FROM claim_events").column_values(0).map(&:to_i) }
      end
    end

    def worker(folder, move, looks, kill)
      pid = Process.spawn(RbConfig.ruby, "-I", File.expand_path("..", __dir__), File.join(__dir__, "worker.rb"),
                          folder, move, looks.join(","), kill.to_s, in: File::NULL)
      deadline = Process.clock_gettime(Process::CLOCK_MONOTONIC) + WORKER_SECONDS
      until (status = Process.wait2(pid, Process::WNOHANG)&.last)
        if Process.clock_gettime(Process::CLOCK_MONOTONIC) > deadline
          Process.kill(:KILL, pid)
          Process.wait(pid)
          raise "a worker took longer than #{WORKER_SECONDS} seconds"
        end
        sleep 0.01
      end
      raise "the recovery worker crashed" if kill.nil? && !status.success?

      status
    end

    def read_log(folder, killed_at)
      File.readlines(File.join(folder, "log.jsonl")).map do |line|
        row = JSON.parse(line)
        { "ms" => ((row["at"] - killed_at) * 1000).round, **row.slice("who", "text", "out") }
      end
    end

    # As process 1 in a container this program inherits the servers the workers started.
    def collect_dead
      nil while Process.wait(-1, Process::WNOHANG)
    rescue Errno::ECHILD
      nil
    end

    # Left over from a run that was cut off by a restart.
    def sweep_up
      Dir.glob(File.join(ROOT, "w*")).each { |f| RealMachine.new(f).destroy }
      FileUtils.mkdir_p(ROOT)
    end
  end
end
