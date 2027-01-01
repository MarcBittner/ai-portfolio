module MoveRecovery
  # Which way out of a half-finished move is safe. Rules run top to bottom and the first match decides.
  module Advice
    START_OLD = "Start the old server".freeze
    POINT_OLD = "Point the address at the old server".freeze
    START_NEW = "Start the new server".freeze
    PROMOTE = "Promote the new server".freeze
    POINT_NEW = "Point the address at the new server".freeze

    module_function

    def for(ev)
      old, new = ev.values_at("old", "new")
      old_up = old["server"] == "running"
      old_there = old["volume"] == "present"
      complete = new["data"] == "complete"
      primary = new["server"] == "primary"
      on_new = ev["endpoint"] == "new"
      rows = new["customer_rows"]
      # Only a promoted server takes writes. One that is stopped may have been promoted before, so unknown rows count.
      new_has_writes = complete && new["server"] != "standby" && (rows.nil? || rows.positive? || (on_new && primary))

      if ev["worker"] == "running"
        return say("wait", "Wait. The worker is still running.",
                   "Two workers on one move can undo each other's steps.",
                   "Stop the worker first, then read the machine again.")
      end
      if new_has_writes && old_there && complete && (old_up || !Evidence.caught_up?(ev))
        return say("stop", "Stop. Both servers may hold writes the other one lacks.",
                   old_up ? "The old server is running and the new one may have taken customer writes." :
                            "The new server took customer writes without having the old server's last record.",
                   "Either way out throws some of them away. Stop both, keep both volumes, and let a person compare them.")
      end
      if on_new && !complete
        return say("stop", "Stop. The address points at a server that has no complete copy.",
                   "Writes may have gone to a server that is no longer there.",
                   "Keep every volume. Find out what was accepted before the old server is started again.")
      end
      if !old_there && !complete
        return say("stop", "Stop. No complete copy of the database is left.",
                   "The old volume is deleted and the new one is not complete.", "Restore from the last backup.")
      end
      if !old_there && !primary && !new_has_writes
        return say("stop", "Stop. The only copy left was never promoted.",
                   "The old volume is deleted, so nobody can check whether this copy has its last writes.",
                   "Keep the copy. Compare it with the last backup before it is promoted.")
      end
      if new_has_writes
        return forward(ev, "Finish the move. There is no way back.",
                       "Customer writes have gone to the new server. To roll back would delete them.")
      end
      return forward(ev, "Finish the move. The old volume is gone.", "The new server holds the one copy that is left.") unless old_there

      if old_up && !on_new
        return back(ev, "Roll back what was made. The customer notices nothing.",
                    "The old server is running and still has the address. No write has gone anywhere else.",
                    "To go on would mean an outage now. Queue the move again for a planned hour.")
      end
      if old_up
        return back(ev, "Roll back. The old server is still running and has every write.",
                    "The address points at a server that takes no writes, so the customer is down.",
                    "No customer write has reached the new server, so nothing is lost by going back.")
      end
      unless complete
        return back(ev, "Roll back. There is no complete new copy.",
                    "The old server is stopped, but its volume holds the data.")
      end
      unless Evidence.caught_up?(ev)
        return back(ev, "Roll back. The new copy is behind or its log position is unknown.",
                    "The last record of the old server was #{old['log_end'] || 'not read'}, the new server received up to " \
                    "#{new['log_received'] || 'an unknown point'}.",
                    "To finish could drop the writes in between.")
      end

      to_back, to_front = until_back(ev), until_front(ev)
      if to_back.size < to_front.size
        back(ev, "Roll back. It is the shortest way to a working database.",
             "The database is down. It takes #{count(to_back).downcase} to bring it back on the old server, #{count(to_front).downcase} on the new one.",
             "No customer write has reached the new server, so nothing is lost by going back.")
      else
        forward(ev, "Finish the move. It is as short as going back, and the work is then done.",
                "The database is down. It takes #{count(to_front).downcase} to bring it back on the new server, #{count(to_back).downcase} on the old one.",
                "The new server received the old server's last record, so it has every write.")
      end
    end

    def until_back(ev)
      [(POINT_OLD if ev["endpoint"] == "new"), (START_OLD if ev["old"]["server"] == "stopped")].compact
    end

    def until_front(ev)
      server = ev["new"]["server"]
      [(START_NEW if server == "none"), (PROMOTE if server != "primary"), (POINT_NEW if ev["endpoint"] == "old")].compact
    end

    def count(actions) = ["No action", "One action", "Two actions", "Three actions"][actions.size]

    def back(ev, headline, *because) = say("back", headline, *because, until_up: until_back(ev))

    def forward(ev, headline, *because) = say("forward", headline, *because, until_up: until_front(ev))

    def say(move, headline, *because, until_up: [])
      { "move" => move, "headline" => headline, "because" => because, "until_up" => until_up }
    end
  end
end
