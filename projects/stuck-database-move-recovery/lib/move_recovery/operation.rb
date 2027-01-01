module MoveRecovery
  # The move itself and the three ways out of it. The same code runs on the real machine and on the paper one.
  class Operation
    def initialize(machine, journal, looks: [], kill: nil, on_kill: -> { raise Killed }, note: ->(_) {})
      @machine, @journal, @looks, @kill, @on_kill, @note = machine, journal, looks, kill, on_kill, note
    end

    # What the job queue does: go on from the first step the journal does not call done.
    def retry
      run_steps(STEP_IDS.reject { |s| @journal.state(s) == "done" })
    end

    # What the "roll back" button does: undo the steps the journal calls done, last one first.
    def rollback
      STEP_IDS.reverse_each do |step|
        next unless @journal.state(step) == "done"

        @note.call("undo #{step}")
        undo(step)
      end
      finish("rolled back")
    end

    # Ignore the journal's word, read the machine, and let the rules choose the way.
    def advised
      advice = Advice.for(Evidence.collect(@machine, @journal))
      @note.call(advice["headline"])
      case advice["move"]
      when "back" then back_by_looking
      when "forward"
        @looks = STEP_IDS
        run_steps(STEP_IDS)
      else "held"
      end
    end

    private

    def run_steps(steps)
      steps.each do |step|
        @journal.start(step)
        kill_if("before", step)
        if @looks.include?(step) && already?(step)
          @note.call("#{step}: looked first, already done")
        else
          @note.call(step)
          act(step)
        end
        kill_if("after", step)
        @journal.done(step)
      end
      finish("finished")
    end

    def finish(how)
      @journal.close(how)
      how
    end

    def kill_if(moment, step)
      @on_kill.call if @kill == "#{moment}:#{step}"
    end

    def volume = @journal.volume || raise(StepFailed, "the journal names no new volume")

    def act(step)
      case step
      when "create_volume" then @created = @machine.create_volume
      when "copy_data" then @machine.copy(volume)
      when "start_new" then @machine.start(volume)
      when "stop_old" then @machine.stop("vol-old")
      when "promote_new" then @machine.promote(volume)
      when "switch_endpoint" then @machine.point(volume)
      when "retire_old" then @machine.delete("vol-old")
      end
      @journal.pending_volume = @created if step == "create_volume"
    end

    def already?(step)
      case step
      when "create_volume"
        found = @machine.new_volumes.last
        @journal.pending_volume = found if found
        !found.nil?
      when "copy_data"
        @machine.wipe(volume) if @machine.data(volume) == "partial"
        @machine.data(volume) == "complete"
      when "start_new" then @machine.server(volume) != "none"
      when "stop_old" then !@machine.volume?("vol-old") || @machine.server("vol-old") == "none"
      when "promote_new"
        return true if @machine.server(volume) == "primary"

        refuse_if_behind
        false
      when "switch_endpoint" then @machine.endpoint == volume
      when "retire_old" then !@machine.volume?("vol-old")
      end
    end

    def refuse_if_behind
      return if Evidence.caught_up?(Evidence.collect(@machine, @journal))

      raise StepFailed, "promote refused: the new server has not received the old server's last record"
    end

    def undo(step)
      case step
      when "switch_endpoint" then @machine.point("vol-old")
      when "stop_old" then @machine.start("vol-old")
      when "start_new" then @machine.stop(volume)
      when "create_volume" then @machine.delete(volume)
      end
    end

    def back_by_looking
      @machine.point("vol-old") unless @machine.endpoint == "vol-old"
      @machine.start("vol-old") if @machine.server("vol-old") == "none"
      @machine.new_volumes.each do |id|
        @machine.stop(id) unless @machine.server(id) == "none"
        @machine.delete(id)
      end
      finish("rolled back")
    end
  end
end
