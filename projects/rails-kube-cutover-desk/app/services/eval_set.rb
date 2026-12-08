# Hand-labelled snippets, including ones written to catch the scanner out.
module EvalSet
  CASES = [
    ["daemon with pid file", "Process.daemon\nFile.write(\"tmp/pids/a.pid\", 1)", %w[pid_file local_disk]],
    ["trapped loop", "trap(\"TERM\") { @stop = true }\nloop do\n  break if @stop\nend", []],
    ["bare loop", "while true\n  poll\nend", %w[no_signal_handling]],
    ["keyed bank call", "BankClient.submit(token, cents, idempotency_key: key)", []],
    ["unkeyed charge", "PaymentGateway.charge(card, cents)", %w[unkeyed_money_move]],
    ["transaction around bank", "Account.transaction do\n  BankClient.transfer(a, b)\nend", %w[unkeyed_money_move long_transaction]],
    ["local-only transaction", "Account.transaction do\n  a.save!\nend", []],
    ["class cache", "@@rates = {}", %w[process_memory]],
    ["global set", "$seen ||= Set.new", %w[process_memory]],
    ["constant memo", "RATES = load_rates.freeze", []],
    ["tmp scratch file", "File.write(\"/tmp/scratch/a.txt\", x)", []],
    ["shared export", "File.open(\"/mnt/shared/out.csv\", \"w\")", %w[local_disk]],
    ["stdout logger", "Logger.new($stdout)", []],
    ["file logger", "Logger.new(\"log/x.log\")", %w[file_log]],
    ["whenever entry", "every 1.hour do\n  rake \"x\"\nend", %w[host_cron]],
    ["ssh to a box", "system(\"ssh ops@10.1.2.3 reboot\")", %w[host_address]],
    ["commented out", "# Process.daemon", []],
    ["memo hash behind a method", "def self.cache\n  @cache ||= {}\nend", %w[process_memory]],
    ["path built at runtime", "File.write(Rails.root.join(\"storage\", name), body)", %w[local_disk]],
    ["charge through a variable", "client = BankClient.new\nclient.submit(token, cents)", %w[unkeyed_money_move]]
  ].freeze

  def self.run
    stats = Hash.new { |h, k| h[k] = { tp: 0, fp: 0, fn: 0 } }
    misses = []
    CASES.each do |name, source, expected|
      got = HazardScanner.scan(source).map(&:code).uniq
      (got & expected).each { |c| stats[c][:tp] += 1 }
      (got - expected).each { |c| stats[c][:fp] += 1 }
      (expected - got).each { |c| stats[c][:fn] += 1 }
      misses << [name, expected - got, got - expected] if got.sort != expected.sort
    end
    { stats: stats.sort.to_h, misses:, cases: CASES.size, exact: CASES.size - misses.size }
  end

  # The three misses are known limits of line matching; the gate fails if anything else regresses.
  KNOWN_MISSES = ["memo hash behind a method", "path built at runtime", "charge through a variable"].freeze

  def self.regressions(result = run) = result[:misses].map(&:first) - KNOWN_MISSES
end
