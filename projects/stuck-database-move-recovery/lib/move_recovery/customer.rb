require "pg"

module MoveRecovery
  # The customer's app: one small write after another through the address, and a list of what was confirmed.
  class Customer
    PAUSE = 0.01

    attr_reader :confirmed

    def initialize(address)
      @address, @confirmed, @times, @next_id, @stop = address, [], [], 0, false
      @thread = Thread.new { run }
      @thread.report_on_exception = false
    end

    def wait_for(count, seconds = 5)
      deadline = now + seconds
      sleep 0.01 until @confirmed.size >= count || now > deadline
      raise "the customer could not write" if @confirmed.size < count
    end

    def finish
      @stopped_at = now
      @stop = true
      @thread.join(5) || @thread.kill
    end

    # Longest time without a confirmed write, from the first write to the end of the run.
    def longest_gap = (@times + [@stopped_at]).each_cons(2).map { |a, b| b - a }.max.to_f

    private

    def now = Process.clock_gettime(Process::CLOCK_MONOTONIC)

    def run
      connection = nil
      until @stop
        begin
          connection ||= PG.connect(host: @address, dbname: RealMachine::DATABASE, connect_timeout: 2).tap { |c| c.set_notice_processor { nil } }
          @next_id += 1
          connection.exec_params("INSERT INTO claim_events (id) VALUES ($1)", [@next_id])
          @confirmed << @next_id
          @times << now
        rescue PG::Error
          connection&.close
          connection = nil
        end
        sleep PAUSE
      end
      connection&.close
    end
  end
end
