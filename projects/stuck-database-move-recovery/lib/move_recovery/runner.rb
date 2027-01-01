require "securerandom"
require "move_recovery/bench"

module MoveRecovery
  # One trial at a time for all visitors. Single trials go before the trials of a full sweep.
  class Runner
    class Full < StandardError; end

    KEEP = 400
    MOST_SINGLES = 20
    MOST_SWEEP_TRIALS = 56

    def initialize(bench: Bench)
      @bench, @lock, @news = bench, Mutex.new, ConditionVariable.new
      @runs, @singles, @sweeps = {}, [], []
    end

    def add(kill, move, looks) = @lock.synchronize { enqueue(@singles, MOST_SINGLES, [[kill, move, looks]]).first }

    def add_sweep(looks)
      @lock.synchronize { enqueue(@sweeps, MOST_SWEEP_TRIALS, KILLS.map { |k| [k, "retry", looks] }) }
    end

    def find(id)
      @lock.synchronize do
        run = @runs[id]
        run && run.slice(:id, :status, :evidence, :result, :error).merge(ahead: ahead(id))
      end
    end

    private

    def enqueue(queue, most, recipes)
      waiting = @runs.values.reject { |r| %w[done failed].include?(r[:status]) }
      shared = recipes.map { |recipe| waiting.find { |r| r[:recipe] == recipe && r[:queue].equal?(queue) } }
      raise Full if queue.size + shared.count(nil) > most

      ids = recipes.zip(shared).map do |recipe, same|
        next same[:id] if same

        id = SecureRandom.hex(8)
        @runs[id] = { id: id, recipe: recipe, status: "waiting", queue: queue }
        queue << id
        id
      end
      forget_old
      @thread = Thread.new { work } unless @thread&.alive?
      @news.signal
      ids
    end

    def ahead(id)
      order = @singles + @sweeps
      (order.index(id) || 0) + (order.include?(id) && @running ? 1 : 0)
    end

    def forget_old
      finished = @runs.select { |_, r| %w[done failed].include?(r[:status]) }.keys
      finished.first([@runs.size - KEEP, 0].max).each { |id| @runs.delete(id) }
    end

    def work
      loop do
        run = @lock.synchronize do
          @running = nil
          @news.wait(@lock) while @singles.empty? && @sweeps.empty?
          @running = @runs[@singles.shift || @sweeps.shift].merge!(status: "running")
        end
        kill, move, looks = run[:recipe]
        change = begin
          result = @bench.run(kill: kill, move: move, looks: looks,
                              on_evidence: ->(ev) { @lock.synchronize { run[:evidence] = ev } })
          { result: result, status: "done" }
        rescue StandardError => e
          warn "trial failed: #{e.class}: #{e.message}"
          { error: "The trial itself broke off, so there is no result. Press the button again.", status: "failed" }
        end
        @lock.synchronize { run.merge!(change) }
      end
    end
  end
end
