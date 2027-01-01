module MoveRecovery
  Step = Struct.new(:id, :title, :look)

  STEPS = [
    Step.new("create_volume", "Create the new volume",
             "Look for a volume that already carries this operation's tag"),
    Step.new("copy_data", "Copy the data to it",
             "Keep a copy that has its backup manifest, wipe one that has not"),
    Step.new("start_new", "Start the new server as a standby",
             "Skip if it is already running"),
    Step.new("stop_old", "Stop the old server",
             "Skip if it is already stopped"),
    Step.new("promote_new", "Promote the new server",
             "Skip if it is already primary, refuse a copy that is behind"),
    Step.new("switch_endpoint", "Point the address at the new server",
             "Skip if it already points there"),
    Step.new("retire_old", "Delete the old volume",
             "Skip if it is already gone")
  ].freeze
  STEP_IDS = STEPS.map(&:id).freeze

  # "before": the journal says started, nothing has happened. "after": it happened, nobody wrote it down.
  KILLS = STEP_IDS.flat_map { |s| ["before:#{s}", "after:#{s}"] }.freeze
  MOVES = %w[retry rollback advised].freeze

  def self.kill_label(kill)
    at, id = kill.split(":")
    n = STEP_IDS.index(id) + 1
    title = STEPS[n - 1].title
    at == "before" ? "Just before step #{n}: #{title}" : "Step #{n} done, not written down: #{title}"
  end

  # A step the machine refused. The job queue gives up and pages.
  class StepFailed < StandardError; end

  # Stands in for SIGKILL on the paper machine.
  class Killed < StandardError; end

  class BadEvidence < StandardError
    attr_reader :problems

    def initialize(problems)
      @problems = problems
      super(problems.join("; "))
    end
  end

  # A position in the PostgreSQL write-ahead log, written as two hex halves.
  module Lsn
    FORMAT = %r{\A\h{1,8}/\h{1,8}\z}

    def self.to_i(text)
      high, low = text.split("/").map { |h| h.to_i(16) }
      (high << 32) + low
    end

    def self.to_s(number) = format("%X/%X", number >> 32, number & 0xFFFFFFFF)
  end
end
