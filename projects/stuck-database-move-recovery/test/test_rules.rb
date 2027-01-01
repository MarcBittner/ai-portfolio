require "helper"

class TestAdvice < Minitest::Test
  include MoveRecovery

  def move(ev) = Advice.for(ev)["move"]

  def test_a_running_worker_is_left_alone
    ev = evidence(worker: "running", old: { server: "stopped" }, new: copied)
    assert_equal "wait", move(ev)
  end

  def test_customer_up_on_the_old_server_means_back
    assert_equal "back", move(evidence)
    assert_equal "back", move(evidence(new: copied))
  end

  def test_old_stopped_goes_back_because_one_action_beats_two
    a = Advice.for(evidence(old: { server: "stopped" }, new: copied))
    assert_equal "back", a["move"]
    assert_equal ["Start the old server"], a["until_up"]
  end

  def test_promoted_but_not_switched_is_a_tie_and_goes_forward
    a = Advice.for(evidence(old: { server: "stopped" }, new: copied(server: "primary")))
    assert_equal "forward", a["move"]
    assert_equal ["Point the address at the new server"], a["until_up"]
  end

  def test_a_copy_that_is_behind_forbids_forward
    a = Advice.for(evidence(old: { server: "stopped", log_end: "0/30000D8" },
                            new: copied(server: "primary", log_received: "0/3000060")))
    assert_equal "back", a["move"]
    assert_match(/behind/, a["headline"])
  end

  def test_log_positions_compare_as_numbers_not_text
    assert_operator Lsn.to_i("A/0"), :>, Lsn.to_i("9/FFFFFFFF")
    assert_operator Lsn.to_i("10/0"), :>, Lsn.to_i("9/0")
    assert_equal 0x3_0300_0060, Lsn.to_i("3/3000060")
  end

  def test_writes_on_the_new_server_close_the_way_back
    a = Advice.for(evidence(endpoint: "new", old: { server: "stopped" },
                            new: copied(server: "primary", customer_rows: 9)))
    assert_equal "forward", a["move"]
    assert_match(/roll back/i, a["because"].join(" "))
  end

  def test_the_address_on_a_new_primary_counts_as_writes_even_when_none_are_counted_yet
    a = Advice.for(evidence(endpoint: "new", old: { server: "stopped" }, new: copied(server: "primary")))
    assert_equal "forward", a["move"]
    assert_match(/no way back/i, a["headline"])
  end

  def test_rows_on_the_new_server_close_the_way_back_even_after_the_address_moved_back
    a = Advice.for(evidence(old: { server: "stopped" }, new: copied(server: "primary", customer_rows: 4)))
    assert_equal "forward", a["move"]
  end

  def test_two_servers_with_writes_stop_for_a_person
    half_rolled_back = evidence(new: copied(server: "primary", customer_rows: 4))
    both_open = evidence(endpoint: "new", new: copied(server: "primary"))
    assert_equal %w[stop stop], [half_rolled_back, both_open].map { |e| move(e) }
  end

  def test_old_running_and_rows_on_a_stopped_new_server_stop_for_a_person
    assert_equal "stop", move(evidence(new: copied(server: "none", customer_rows: 4)))
  end

  def test_unknown_rows_on_the_new_server_count_as_writes
    assert_equal "stop", move(evidence(new: copied(server: "none", customer_rows: nil)))
    assert_equal "forward", move(evidence(old: { server: "stopped" }, new: copied(server: "none", customer_rows: nil)))
  end

  def test_a_copy_that_was_behind_and_then_took_writes_stops_for_a_person
    ev = evidence(endpoint: "new", old: { server: "stopped", log_end: "0/30000D8" },
                  new: copied(server: "primary", log_received: "0/3000060", customer_rows: 4))
    assert_equal "stop", move(ev)
    assert_equal ["held", false], Predict.from(ev, move: "advised").values_at("verdict", "lost")
  end

  def test_address_on_a_deleted_server_stops_for_a_person
    assert_equal "stop", move(evidence(endpoint: "new", old: { server: "stopped" }))
  end

  def test_old_volume_gone_goes_forward_or_to_the_backup
    gone = { volume: "deleted", server: "stopped", log_end: nil }
    assert_equal "forward", move(evidence(endpoint: "new", old: gone, new: copied(server: "primary")))
    assert_equal "stop", move(evidence(old: gone, new: copied(data: "partial", server: "none")))
  end

  def test_address_on_an_unpromoted_copy_finishes_if_caught_up_else_goes_back
    assert_equal "forward", move(evidence(endpoint: "new", old: { server: "stopped" }, new: copied))
    assert_equal "back", move(evidence(endpoint: "new", old: { server: "stopped", log_end: "0/30000D8" },
                                       new: copied(log_received: "0/3000060")))
  end
end

class TestAdviceOverAllFacts < Minitest::Test
  include MoveRecovery

  GONE = { volume: "deleted", server: "stopped", log_end: nil }.freeze

  # Every mix of facts that passes the input check, with the journal stopped at each step.
  def consistent_facts
    journals = STEP_IDS.each_index.map { |n| STEP_IDS.each_with_index.to_h { |s, i| [s, i < n ? "done" : (i == n ? "started" : "not started")] } }
    Evidence::ALLOWED.except("worker").values.reduce([[]]) { |all, words| all.product(words).map(&:flatten) }
      .product([0, 5, nil], [nil, "0/300"], [nil, "0/200", "0/400"], journals)
      .filter_map do |(endpoint, old_volume, old_server, new_volume, data, server), rows, last, received, journal|
        ev = evidence(endpoint: endpoint, journal: journal, old: { volume: old_volume, server: old_server, log_end: last },
                      new: { volume: new_volume, data: data, server: server, customer_rows: rows, log_received: received })
        Evidence.check(ev)
      rescue BadEvidence
        nil
      end
  end

  def test_the_advised_way_ends_clean_or_is_left_to_a_person_for_all_facts
    facts = consistent_facts
    assert_operator facts.size, :>, 2000
    facts.each do |ev|
      assert_includes %w[clean held], Predict.from(ev, move: "advised")["verdict"], "#{Advice.for(ev)['headline']} #{ev}"
      refute_equal "forward", Advice.for(ev)["move"], ev if ev["old"]["server"] == "running"
    end
  end

  def test_unknown_rows_without_a_complete_copy_are_not_taken_as_writes
    [evidence(new: { customer_rows: nil }), evidence(new: { volume: "present", data: "partial", customer_rows: nil })].each do |ev|
      assert_equal "back", Advice.for(ev)["move"]
      assert_equal "clean", Predict.from(ev, move: "advised")["verdict"]
    end
  end

  def test_a_last_copy_that_was_never_promoted_is_left_to_a_person
    assert_equal "stop", Advice.for(evidence(old: GONE, new: copied))["move"]
  end

  def test_a_standby_cannot_have_taken_customer_writes
    found = assert_raises(BadEvidence) { Evidence.check(evidence(new: copied(customer_rows: 5))) }
    assert_match(/new\.customer_rows/, found.problems.join)
  end
end

class TestEveryKillMoment < Minitest::Test
  include MoveRecovery

  def test_fourteen_moments
    assert_equal 14, KILLS.size
  end

  BY_HAND.each do |move, table|
    table.each do |kill, expected|
      define_method("test_#{move}_after_a_kill_#{kill.tr(':', '_')}_ends_#{expected}") do
        assert_equal expected, Predict.kill(kill, move: move).fetch("verdict")
      end
    end
  end

  ADVICE_BY_HAND.each do |kill, direction|
    define_method("test_advice_after_a_kill_#{kill.tr(':', '_')}_goes_#{direction}_and_ends_clean") do
      assert_equal direction, Advice.for(Predict.evidence(kill))["move"]
      assert_equal "clean", Predict.kill(kill, move: "advised").fetch("verdict")
    end
  end

  def test_the_journal_reads_the_same_on_both_sides_of_a_step
    STEP_IDS.each do |s|
      before, after = %w[before after].map { |w| Predict.evidence("#{w}:#{s}") }
      assert_equal before["journal"], after["journal"]
      refute_equal before.except("journal"), after.except("journal")
    end
  end

  def test_rollback_after_the_switch_deletes_the_server_the_customer_is_on
    out = Predict.kill("after:switch_endpoint", move: "rollback")
    assert_equal [true, "down", "rolled back"], out.values_at("lost", "db", "ended")
  end

  def test_rollback_after_the_stop_reports_success_while_the_database_is_down
    out = Predict.kill("after:stop_old", move: "rollback")
    assert_equal ["down", "rolled back"], out.values_at("db", "ended")
  end
end

class TestFix < Minitest::Test
  include MoveRecovery

  def bad(looks) = KILLS.reject { |k| Predict.kill(k, move: "retry", looks: looks)["verdict"] == "clean" }

  def test_each_check_removes_exactly_its_own_kill_moment
    needed = STEP_IDS - ["switch_endpoint"]
    assert_equal needed.map { |s| "after:#{s}" }, bad([])
    needed.each { |s| assert_equal bad([]) - ["after:#{s}"], bad([s]) }
  end

  def test_six_checks_make_the_retry_safe_everywhere_and_the_seventh_adds_nothing
    assert_empty bad(STEP_IDS - ["switch_endpoint"])
    assert_empty bad(STEP_IDS)
  end

  def test_a_promote_that_looks_first_refuses_a_copy_that_is_behind
    ev = evidence(old: { server: "stopped", log_end: "0/30000D8" }, new: copied(log_received: "0/3000060"))
    ev["journal"] = ev["journal"].merge(STEP_IDS.first(4).to_h { |s| [s, "done"] }, "promote_new" => "started")
    blind = Predict.from(ev, move: "retry", looks: [])
    looking = Predict.from(ev, move: "retry", looks: ["promote_new"])
    assert_equal ["lost", false], [blind["verdict"], looking["lost"]]
    assert_equal "stuck", looking["ended"]
  end

  def test_a_half_written_copy_is_thrown_away_and_taken_again
    ev = evidence(new: { volume: "present", data: "partial" })
    ev["journal"] = ev["journal"].merge("create_volume" => "done", "copy_data" => "started")
    assert_equal "stuck", Predict.from(ev, move: "retry", looks: [])["verdict"]
    assert_equal "clean", Predict.from(ev, move: "retry", looks: ["copy_data"])["verdict"]
  end
end

class TestOwnEvidence < Minitest::Test
  include MoveRecovery

  def errors(ev) = assert_raises(BadEvidence) { Evidence.check(ev) }.problems

  def test_a_good_snapshot_passes
    assert_equal evidence, Evidence.check(evidence)
  end

  def test_what_is_wrong_is_named_field_by_field
    found = errors(evidence(endpoint: "both", old: { server: "on" }, new: { customer_rows: -1, log_received: "zz" }))
    %w[endpoint old.server new.customer_rows new.log_received].each do |field|
      assert found.any? { |p| p.start_with?(field) }, "#{field} missing in #{found}"
    end
  end

  def test_facts_that_cannot_both_be_true_are_refused
    assert_match(/old\.server/, errors(evidence(old: { volume: "deleted", server: "running" })).join)
    assert_match(/new\.server/, errors(evidence(new: { server: "standby" })).join)
    assert_match(/new\.data/, errors(evidence(new: { data: "complete" })).join)
  end

  def test_other_shapes_are_refused_not_crashed_on
    [nil, [], 3, "x", {}, { "journal" => [] }, { "old" => "x", "new" => 1 }].each { |v| refute_empty errors(v) }
  end

  def test_missing_log_positions_are_not_taken_as_caught_up
    ev = evidence(old: { server: "stopped", log_end: nil }, new: copied(server: "primary"))
    assert_equal "back", Advice.for(ev)["move"]
  end
end

class TestBudget < Minitest::Test
  def test_month_of_99_95_allows_21_6_minutes
    # 30 days x 24 x 60 = 43,200 minutes; 0.05 % of it is 21.6.
    assert_in_delta 21.6, MoveRecovery::Budget.allowed_minutes(99.95), 1e-9
  end

  def test_outage_is_waiting_plus_repair
    b = MoveRecovery::Budget.spend(answer_minutes: 12, repair_seconds: 30, promise: 99.95)
    assert_in_delta 12.5, b["outage_minutes"], 1e-9
    assert_equal 58, b["percent_of_month"] # 12.5 / 21.6 = 57.87 %
  end
end
