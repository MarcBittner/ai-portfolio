module MoveRecovery
  # What is left behind after the incident: a runbook entry and a test, both built from the same rules.
  module FollowUp
    NAMES = { "retry" => "Retry", "rollback" => "Roll back" }.freeze
    LOOK_UP = {
      "create_volume" => "`ls vol/*.tag`: a volume that carries the operation's tag",
      "copy_data" => "`ls <new volume>/backup_manifest`: present only when the copy is complete",
      "start_new" => "`pg_ctl status -D <new volume>`",
      "stop_old" => "`pg_ctl status -D <old volume>`",
      "promote_new" => "`SELECT pg_is_in_recovery()` on the new server: `f` means it is promoted",
      "switch_endpoint" => "`readlink address`",
      "retire_old" => "`ls -d <old volume>`"
    }.freeze

    module_function

    def runbook(kill, evidence, looks)
      step = kill.split(":").last
      advice = Advice.for(evidence)
      unsafe = NAMES.filter_map do |move, name|
        out = Predict.from(evidence, move: move, looks: move == "retry" ? looks : [])
        "- Do not press #{name}. #{out['text']}" unless out["verdict"] == "clean"
      end
      <<~TEXT
        # Database move stopped at `#{step}`

        Signal: the move is open and the journal says `#{step}: started`.
        Customer: #{Evidence.customer_up?(evidence) ? 'can write' : 'cannot write, the database is down'}.

        1. Make sure the worker is gone. If it still runs, stop it first.
        2. "started" does not say whether the step happened. Look:
           #{LOOK_UP.fetch(step)}
        3. If the address is still on the old server, compare the logs before any promotion:
           `pg_controldata -D <old volume>`, line "Latest checkpoint location", against
           `SELECT pg_last_wal_receive_lsn()` on the new server. The new one must be further.
        4. #{advice['headline']} #{advice['because'].join(' ')}
        #{advice['until_up'].map { |a| "   - #{a}" }.join("\n")}
        #{unsafe.any? ? unsafe.join("\n") : '- Retry and Roll back are both safe at this moment.'}

        Lasting fix: #{lasting_fix(looks)}
      TEXT
        .gsub(/\n[ ]*\n[ ]*\n+/, "\n\n").gsub(/(\S)\n\n- /, "\\1\n- ")
    end

    def lasting_fix(looks)
      open = KILLS.reject { |k| Predict.kill(k, move: "retry", looks: looks)["verdict"] == "clean" }
      return "the retry looks before it acts, and all #{KILLS.size} kill moments end clean without a person." if open.empty?

      "not there yet. The retry still needs a person after a kill #{open.map { |k| k.sub(':', ' ') }.join(', ')}."
    end

    def test(kill, looks)
      <<~TEXT
        require "minitest/autorun"
        require "move_recovery/bench"

        class Test#{kill.split(/[:_]/).map(&:capitalize).join} < Minitest::Test
          def test_retry_ends_clean_without_a_person
            run = MoveRecovery::Bench.run(
              kill: "#{kill}", move: "retry",
              looks: %w[#{looks.join(' ')}]
            )
            assert_equal "clean", run["measured"]["verdict"], run["measured"]["text"]
            assert_equal 0, run["measured"]["missing"]
          end
        end
      TEXT
    end
  end
end
