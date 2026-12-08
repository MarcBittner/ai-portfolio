# Line-based checks for code that assumes one long-lived host.
module HazardScanner
  Hazard = Struct.new(:code, :line, :why, keyword_init: true)

  WHY = {
    "pid_file" => "PID files and self-daemonizing fight the container runtime; the kubelet already supervises the process.",
    "local_disk" => "The pod filesystem is discarded on restart and not shared between replicas.",
    "file_log" => "Logs written to a file never reach the cluster's log collector.",
    "process_memory" => "State held in one process is wrong with several replicas and lost on every rollout.",
    "no_signal_handling" => "An endless loop with no TERM trap is killed mid-item at the end of the grace period.",
    "host_cron" => "Host crontab entries do not exist in a pod; each needs its own CronJob.",
    "host_address" => "A fixed host or SSH target breaks when pods move between nodes.",
    "unkeyed_money_move" => "A restart between the bank call and the local update sends the same payment twice.",
    "long_transaction" => "A transaction held across external calls pins a database connection and rolls back state the bank has already acted on."
  }.freeze

  PATTERNS = {
    "pid_file" => /Process\.daemon|\.pid\b/,
    "local_disk" => %r{File\.(open|write)\(\s*["'](?!/tmp/)[^"']*/[^"']*["']\s*,?\s*["']?[wa]?},
    "file_log" => /Logger\.new\(\s*["']/,
    "process_memory" => /^\s*(@@\w+|\$[a-z_]\w*)\s*(\|\|)?=\s*(\{\}|\[\]|Hash\.new|Set\.new|Concurrent::)/,
    "host_cron" => /^\s*every\s+.+\bdo\b/,
    "host_address" => /\bssh\s+\S+@|\b(?:10|172|192)\.\d+\.\d+\.\d+\b/
  }.freeze

  MONEY = /\b\w*(Bank|Gateway|Processor)\w*\.(submit|charge|capture|transfer|debit|credit|payout)\b/

  def self.scan(source)
    lines = source.lines.map { |l| l.sub(/^\s*#(?!\{).*/, "") }
    code = lines.join
    found = []
    lines.each_with_index do |line, i|
      PATTERNS.each { |name, re| found << hazard(name, i) if line.match?(re) }
      found << hazard("unkeyed_money_move", i) if line.match?(MONEY) && !code.match?(/idempotency_key/)
      if line.match?(/^\s*(loop do|while true\b)/) && !code.match?(/trap\(\s*["':]?(TERM|SIGTERM)/)
        found << hazard("no_signal_handling", i)
      end
      found << hazard("long_transaction", i) if line.match?(/\btransaction do\b/) && code.match?(MONEY)
    end
    found.uniq { |h| [h.code, h.line] }
  end

  def self.hazard(code, index) = Hazard.new(code:, line: index + 1, why: WHY.fetch(code))
end
