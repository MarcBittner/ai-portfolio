require "helper"
require "move_recovery/bench"
require "move_recovery/follow_up"

# Real PostgreSQL servers and real SIGKILLs. Four processes share the work.
module Trials
  LOOKS = (MoveRecovery::STEP_IDS - ["switch_endpoint"]).freeze

  def self.all
    @all ||= begin
      plan = MoveRecovery::MOVES.product([[]]) + [["retry", LOOKS]]
      recipes = MoveRecovery::KILLS.product(plan).map { |kill, (move, looks)| [kill, move, looks] }
      recipes.each_slice((recipes.size / 4.0).ceil).map { |part| start(part) }.flat_map do |pid, pipe|
        text = pipe.read
        Process.wait(pid)
        raise "a group of trials broke off" unless $?.success?

        JSON.parse(text)
      end
    end
  end

  def self.start(part)
    pipe, out = IO.pipe
    pid = fork do
      pipe.close
      out.write(JSON.generate(part.map { |k, m, l| MoveRecovery::Bench.run(kill: k, move: m, looks: l) }))
      out.close
      exit!(0)
    end
    out.close
    [pid, pipe]
  end

  def self.pick(move, looks = []) = all.select { |r| r["move"] == move && r["looks"] == looks }
end

class TestRealServers < Minitest::Test
  include MoveRecovery

  def test_every_forecast_matches_what_was_measured
    assert_equal 56, Trials.all.size
    Trials.all.each do |r|
      facts = %w[verdict ended db lost leftovers]
      assert_equal r["predicted"].slice(*facts), r["measured"].slice(*facts), "#{r['move']} #{r['looks']} after #{r['kill']}"
    end
  end

  def test_measured_ends_match_the_table_made_by_hand
    BY_HAND.each do |move, table|
      assert_equal table, Trials.pick(move).to_h { |r| [r["kill"], r["measured"]["verdict"]] }
    end
  end

  def test_the_advised_way_and_the_checked_retry_lose_nothing_anywhere
    (Trials.pick("advised") + Trials.pick("retry", Trials::LOOKS)).each do |r|
      assert_equal ["clean", 0], r["measured"].values_at("verdict", "missing"), r["kill"]
      assert_operator r["measured"]["confirmed"], :>, 20
    end
  end

  def test_rollback_after_the_switch_really_loses_confirmed_writes
    r = Trials.pick("rollback").find { |t| t["kill"] == "after:switch_endpoint" }["measured"]
    assert_operator r["missing"], :>, 0
    assert_equal r["confirmed"], r["kept"] + r["missing"]
  end

  def test_evidence_read_from_real_servers_matches_paper_and_record
    recorded = JSON.parse(File.read(File.expand_path("../data/recorded.json", __dir__)))["evidence"]
    Trials.all.each do |r|
      assert_equal shape(Predict.evidence(r["kill"])), shape(r["evidence"]), r["kill"]
      assert_equal shape(recorded[r["kill"]]), shape(r["evidence"]), r["kill"]
      assert_equal r["evidence"], Evidence.check(r["evidence"])
    end
  end

  # Log positions and row counts differ from run to run; what the rules read from them must not.
  def shape(ev)
    JSON.parse(JSON.generate(ev)).tap do |e|
      e["old"].delete("log_end")
      e["new"].delete("log_received")
      e["new"]["customer_rows"] = e["new"]["customer_rows"].positive?
      e["caught_up"] = Evidence.caught_up?(ev) if ev["old"]["server"] == "stopped"
    end
  end
end

class TestRealDamage < Minitest::Test
  include MoveRecovery

  def setup
    @folder = File.join(Bench::ROOT, "t#{Process.pid}-#{rand(1 << 32)}")
    @machine = RealMachine.build(@folder, Bench::TEMPLATE)
    @journal = Journal.new(File.join(@folder, "journal.sqlite3"))
    @new = @machine.create_volume
  end

  def teardown
    @journal.disconnect
    @machine.destroy
  end

  def write(count)
    @machine.connect(@machine.socket("vol-old")) do |c|
      c.exec("INSERT INTO claim_events SELECT coalesce(max(id), 0) + g FROM claim_events, generate_series(1, #{count}) g GROUP BY g")
    end
  end

  def test_a_copy_without_its_manifest_is_partial_and_is_taken_again
    @machine.copy(@new)
    File.delete(File.join(@folder, "vol", @new, "backup_manifest"))
    assert_equal "partial", @machine.data(@new)
    assert_equal "finished", Operation.new(@machine, @journal, looks: STEP_IDS).retry
    assert @machine.up?
  end

  def test_a_standby_that_missed_the_last_writes_is_not_promoted
    @machine.copy(@new)
    write(50)
    @machine.stop("vol-old")
    @machine.start(@new)
    assert_raises(StepFailed) { Operation.new(@machine, @journal, looks: STEP_IDS).retry }
    assert_equal "standby", @machine.server(@new)
    assert_equal "back", Advice.for(Evidence.collect(@machine, @journal))["move"]
  end

  def test_a_volume_in_use_is_not_deleted
    assert_raises(StepFailed) { @machine.delete("vol-old") }
    assert @machine.up?
  end

  def test_leftovers_of_a_cut_off_run_are_cleared
    cut_off = File.join(Bench::ROOT, "wcutoff-#{Process.pid}")
    pid = RealMachine.build(cut_off, Bench::TEMPLATE).postmaster("vol-old")
    Bench.sweep_up
    refute Dir.exist?(cut_off)
    refute File.exist?("/proc/#{pid}/exe") && File.read("/proc/#{pid}/stat") !~ /\) Z/
  end
end

class TestFollowUp < Minitest::Test
  include MoveRecovery

  def test_the_test_it_hands_out_runs_and_tells_fixed_from_broken
    verdicts = [[], Trials::LOOKS].map do |looks|
      file = File.join(Bench::ROOT, "handed_out_#{looks.size}.rb")
      FileUtils.mkdir_p(Bench::ROOT)
      File.write(file, FollowUp.test("after:stop_old", looks))
      system(RbConfig.ruby, file, out: File::NULL, err: File::NULL)
    end
    assert_equal [false, true], verdicts
  end
end
