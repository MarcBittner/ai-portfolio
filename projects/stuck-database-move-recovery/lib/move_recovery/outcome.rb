module MoveRecovery
  # One word for how a way out ended, worst fact first.
  module Outcome
    module_function

    def build(ended:, db:, lost:, leftovers:, error: nil)
      verdict = if ended == "held" then "held"
                elsif lost then "lost"
                elsif db == "down" then "down"
                elsif ended == "stuck" then "stuck"
                elsif leftovers.positive? then "leftover"
                else "clean"
                end
      { "verdict" => verdict, "ended" => ended, "db" => db, "lost" => lost, "leftovers" => leftovers, "error" => error,
        "text" => text(verdict, ended, db) }
    end

    def text(verdict, ended, db)
      case verdict
      when "held" then "Changes nothing and leaves it to a person."
      when "lost"
        db == "down" ? "Confirmed writes are deleted, and the database is down." : "Confirmed writes are deleted."
      when "down"
        ended == "rolled back" ? "Reports success, but the database stays down." : "Stops with an error, and the database stays down."
      when "stuck" then "Stops with an error. The customer can still write, but the move is not closed."
      when "leftover" then "#{ended.capitalize}, but a volume nobody tracks stays behind."
      else ended == "finished" ? "Finishes the move. No write is lost." : "Rolls back. No write is lost."
      end
    end
  end
end
