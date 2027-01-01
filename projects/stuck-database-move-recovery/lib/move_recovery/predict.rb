module MoveRecovery
  # Runs the real recovery code on the paper machine.
  module Predict
    module_function

    def after_kill(kill)
      machine, journal = PaperMachine.new, PaperJournal.new
      begin
        Operation.new(machine, journal, kill: kill).retry
      rescue Killed
        nil
      end
      [machine, journal]
    end

    def evidence(kill) = Evidence.collect(*after_kill(kill))

    def kill(kill, move:, looks: []) = finish(*after_kill(kill), move, looks)

    def from(ev, move:, looks: [])
      named = ev["journal"]["create_volume"] == "done" && ev["new"]["volume"] == "present"
      finish(PaperMachine.from(ev), PaperJournal.new(ev["journal"], volume: named ? "vol-new-1" : nil), move, looks)
    end

    def finish(machine, journal, move, looks)
      ended, error = begin
        [Operation.new(machine, journal, looks: looks).public_send(move), nil]
      rescue StepFailed => e
        ["stuck", e.message]
      end
      # While a move is still open its volumes are known; only a closed one can leave a volume nobody tracks.
      spare = ended == "stuck" ? 0 : (machine.new_volumes - [machine.endpoint]).size
      Outcome.build(ended: ended, db: machine.up? ? "up" : "down", lost: machine.lost, leftovers: spare, error: error)
    end
  end
end
