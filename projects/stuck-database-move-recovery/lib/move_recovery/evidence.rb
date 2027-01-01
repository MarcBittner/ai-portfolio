module MoveRecovery
  # What is known about a half-finished move: the journal's words and the machine's facts, side by side.
  module Evidence
    ALLOWED = {
      "worker" => %w[gone running], "endpoint" => %w[old new],
      "old.volume" => %w[present deleted], "old.server" => %w[running stopped],
      "new.volume" => %w[present absent], "new.data" => %w[none partial complete],
      "new.server" => %w[none standby primary]
    }.freeze
    JOURNAL_WORDS = ["done", "started", "not started"].freeze

    def self.collect(machine, journal, worker: "gone")
      id = journal.volume || machine.new_volumes.last
      id = nil unless id && machine.volume?(id)
      old_up = machine.volume?("vol-old") && machine.server("vol-old") == "primary"
      {
        "worker" => worker,
        "journal" => STEP_IDS.to_h { |s| [s, journal.state(s)] },
        "endpoint" => machine.endpoint == "vol-old" ? "old" : "new",
        "old" => {
          "volume" => machine.volume?("vol-old") ? "present" : "deleted",
          "server" => old_up ? "running" : "stopped",
          "log_end" => machine.volume?("vol-old") ? machine.log_end : nil
        },
        "new" => {
          "volume" => id ? "present" : "absent",
          "data" => id ? machine.data(id) : "none",
          "server" => id ? machine.server(id) : "none",
          "log_received" => id ? machine.log_received(id) : nil,
          "customer_rows" => id ? machine.customer_rows(id) : 0
        }
      }
    end

    # Returns the snapshot, or raises with one line per field that is wrong.
    def self.check(input)
      raise BadEvidence, ["evidence: must be one JSON object"] unless input.is_a?(Hash)

      wrong = %w[journal old new].reject { |k| input[k].is_a?(Hash) }
      raise BadEvidence, wrong.map { |k| "#{k}: missing, or not an object" } if wrong.any?

      problems = ALLOWED.filter_map do |path, words|
        value = input.dig(*path.split("."))
        "#{path}: must be #{words.join(' or ')}" unless words.include?(value)
      end
      STEP_IDS.each do |s|
        problems << "journal.#{s}: must be #{JOURNAL_WORDS.join(' or ')}" unless JOURNAL_WORDS.include?(input["journal"][s])
      end
      { "old" => "log_end", "new" => "log_received" }.each do |side, key|
        value = input[side][key]
        next if value.nil? || (value.is_a?(String) && value.match?(Lsn::FORMAT))

        problems << "#{side}.#{key}: must be a log position such as 0/3000060, or null"
      end
      rows = input["new"]["customer_rows"]
      problems << "new.customer_rows: must be a whole number from 0 up, or null" unless rows.nil? || (rows.is_a?(Integer) && rows >= 0)
      problems.concat(contradictions(input)) if problems.empty?
      raise BadEvidence, problems if problems.any?

      input
    end

    def self.contradictions(input)
      old, new = input.values_at("old", "new")
      found = []
      found << "old.server: cannot be running when old.volume is deleted" if old["volume"] == "deleted" && old["server"] == "running"
      found << "new.data: cannot hold data when new.volume is absent" if new["volume"] == "absent" && new["data"] != "none"
      found << "new.server: cannot run without a complete copy in new.data" if new["server"] != "none" && new["data"] != "complete"
      found << "new.customer_rows: cannot hold rows without a complete copy in new.data" if new["customer_rows"]&.positive? && new["data"] != "complete"
      found << "new.customer_rows: a standby cannot have taken customer writes" if new["customer_rows"]&.positive? && new["server"] == "standby"
      found
    end

    # True only when the new server is known to hold the last record the stopped old server wrote.
    def self.caught_up?(ev)
      return false if ev["old"]["server"] == "running"

      last, received = ev["old"]["log_end"], ev["new"]["log_received"]
      !last.nil? && !received.nil? && Lsn.to_i(received) > Lsn.to_i(last)
    end

    # Step by step: has it happened on the machine, whatever the journal says?
    def self.happened(ev)
      old, new = ev.values_at("old", "new")
      {
        "create_volume" => new["volume"] == "present", "copy_data" => new["data"] == "complete",
        "start_new" => new["server"] != "none", "stop_old" => old["server"] == "stopped",
        "promote_new" => new["server"] == "primary", "switch_endpoint" => ev["endpoint"] == "new",
        "retire_old" => old["volume"] == "deleted"
      }
    end

    def self.customer_up?(ev)
      ev["endpoint"] == "old" ? ev["old"]["server"] == "running" : ev["new"]["server"] == "primary"
    end
  end
end
