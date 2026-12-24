using SliceCutover.Domain;

namespace SliceCutover.Tests;

public sealed class SliceTests : IDisposable
{
    readonly string _dir = Path.Combine(Path.GetTempPath(), "slice-" + Guid.NewGuid().ToString("N"));
    Slice _slice;

    public SliceTests() => _slice = new Slice(_dir);

    public void Dispose()
    {
        _slice.Dispose();
        Directory.Delete(_dir, true);
    }

    RowView Row(string id) => _slice.State().Rows.Single(r => r.StudentId == id);
    string First => _slice.State().Rows.First(r => r.New.Credits == 12 && r.New.Status == "C").StudentId;

    void Certify(string id, decimal credits, string status = "C", string failAt = "none", string note = "")
        => _slice.Certify(id, credits, status, note, _slice.State().Owner == "new" ? Row(id).New.Version : Row(id).Old.Version, failAt);

    void SwitchToNew()
    {
        _slice.MatchOldArithmetic();
        _slice.Switch("new", _slice.State().Epoch);
    }

    void NewProcess()
    {
        _slice.Dispose();
        _slice = new Slice(_dir);
    }

    [Fact]
    public void Starts_on_hold_because_of_the_part_time_arithmetic_alone()
    {
        var s = _slice.State();
        Assert.Equal("old", s.Owner);
        Assert.False(s.Gate.Open);
        Assert.Equal("answers", s.Gate.Checks.Single(c => !c.Pass).Id);
        var difference = Assert.Single(s.Evidence.Differences);
        Assert.Equal("arithmetic", difference.Cause);
        Assert.True(difference.PaidMore > 0);
        var refused = Assert.Throws<Conflict>(() => _slice.Switch("new", s.Epoch));
        Assert.Equal("gate-closed", refused.Code);
        Assert.Equal("old", _slice.State().Owner);
    }

    [Fact]
    public void Matching_the_old_arithmetic_replays_and_opens_the_gate()
    {
        _slice.MatchOldArithmetic();
        var s = _slice.State();
        Assert.Equal(s.Evidence.Compared, s.Evidence.Matched);
        Assert.True(s.Gate.Open);
    }

    [Fact]
    public void Accepting_the_difference_also_opens_the_gate_and_the_new_amount_is_paid()
    {
        Assert.Throws<InputError>(() => _slice.AcceptDifference("  "));
        _slice.AcceptDifference("Memo 26-14");
        Assert.True(_slice.State().Gate.Open);
        _slice.Switch("new", 1);
        var id = First;
        Certify(id, 7);
        Assert.Equal(Award.TermAmount(Row(id).New.Annual, 7, "C", Arithmetic.Exact), Row(id).Old.Amount);
    }

    [Fact]
    public void An_ordinary_week_is_enough_traffic_but_not_the_right_traffic()
    {
        _slice.MatchOldArithmetic();
        _slice.Replay("ordinary-week");
        var failed = _slice.State().Gate.Checks.Single(c => !c.Pass);
        Assert.Equal("kinds", failed.Id);
        Assert.Contains("Withdrawal", failed.Detail);
    }

    [Fact]
    public void A_stale_copy_is_not_blamed_on_the_arithmetic()
    {
        _slice.MatchOldArithmetic();
        var id = _slice.State().Rows.Last().StudentId;
        Certify(id, 12, failAt: "before-send");
        _slice.RunOldJob();
        _slice.Replay("full-term");
        var s = _slice.State();
        Assert.Equal("copy-behind", Assert.Single(s.Evidence.Differences).Cause);
        Assert.Contains(s.Gate.Checks, c => c.Id == "copy" && !c.Pass);
        _slice.RestartRelay();
        _slice.Replay("full-term");
        Assert.True(_slice.State().Gate.Open);
    }

    [Fact]
    public void Writes_reach_the_other_database_in_both_directions()
    {
        var id = First;
        Certify(id, 6);
        Assert.Equal(6, Row(id).New.Credits);
        SwitchToNew();
        Certify(id, 9, note: "Late add");
        var row = Row(id);
        Assert.Equal((9m, "Late add", RowState.InStep), (row.Old.Credits, row.Old.Note, row.State));
        Assert.Equal(row.New.Amount, row.Old.Amount);
        Assert.Equal(3, row.Old.Version);
        Assert.Equal(0, _slice.State().Payment.WrongBy);
    }

    [Fact]
    public void A_crash_before_sending_blocks_the_way_back_until_the_relay_catches_up()
    {
        SwitchToNew();
        var id = First;
        var before = Row(id).Old.Amount;
        Certify(id, 12, "W", "before-send");

        var s = _slice.State();
        Assert.False(s.Relay.Up);
        Assert.Equal(1, s.Relay.Waiting);
        Assert.Equal(before, s.Payment.WrongBy);
        Assert.Equal(before, s.Payment.WouldPay - s.Payment.ShouldPay);
        var refused = Assert.Throws<Conflict>(() => _slice.Switch("old", s.Epoch));
        Assert.Contains(id, refused.Message);
        Assert.Equal("new", _slice.State().Owner);

        _slice.RestartRelay();
        s = _slice.State();
        Assert.Equal(0, s.Payment.WrongBy);
        Assert.True(s.Gate.Open);
        _slice.Switch("old", s.Epoch);
        Assert.Equal("old", _slice.State().Owner);
        Assert.Equal("W", Row(id).Old.Status);
    }

    [Theory]
    [InlineData("after-send", "already applied")]
    [InlineData("after-apply", "already applied")]
    public void A_repeated_delivery_changes_nothing(string failAt, string expected)
    {
        SwitchToNew();
        var id = First;
        Certify(id, 8, failAt: failAt);
        Assert.False(_slice.State().Relay.Up);
        _slice.RestartRelay();
        var s = _slice.State();
        Assert.Equal(RowState.InStep, Row(id).State);
        Assert.Equal(2, Row(id).Old.Version);
        Assert.Contains(s.Journal, j => j.Text.Contains(expected));
        Assert.Equal(0, s.Relay.Waiting);
        Assert.True(s.Gate.Open);
    }

    [Theory]
    [InlineData("before-send")]
    [InlineData("after-send")]
    [InlineData("after-apply")]
    public void A_new_process_over_the_same_files_finishes_the_delivery(string failAt)
    {
        SwitchToNew();
        var id = First;
        Certify(id, 8, failAt: failAt);
        NewProcess();
        var s = _slice.State();
        Assert.Equal("new", s.Owner);
        Assert.True(s.Relay.Up);
        Assert.Equal(8, Row(id).Old.Credits);
        Assert.Equal(RowState.InStep, Row(id).State);
    }

    [Fact]
    public void Two_waiting_changes_for_one_student_arrive_in_order()
    {
        SwitchToNew();
        var id = First;
        Certify(id, 8, failAt: "before-send");
        Certify(id, 5);
        _slice.RestartRelay();
        Assert.Equal((5m, 3L), (Row(id).Old.Credits, Row(id).Old.Version));
    }

    [Fact]
    public void A_value_the_old_table_cannot_hold_is_parked_and_does_not_hold_up_other_students()
    {
        SwitchToNew();
        var id = First;
        var other = _slice.State().Rows.First(r => r.StudentId != id && r.New.Status == "C").StudentId;
        Certify(id, 7.5m);
        Certify(other, 9);
        var s = _slice.State();
        Assert.Equal(RowState.DoesNotFit, Row(id).State);
        Assert.Equal(RowState.InStep, Row(other).State);
        Assert.Contains("held up", s.Gate.Checks.Single(c => c.Id == "arrived").Detail); // a parked write has not reached DB2
        Assert.Contains("whole", s.Gate.Checks.Single(c => c.Id == "fit").Detail);
        Assert.Throws<Conflict>(() => _slice.Switch("old", s.Epoch));

        Certify(id, 7);
        Assert.Equal(0, _slice.State().Relay.Parked);
        Assert.True(_slice.State().Gate.Open);
    }

    [Fact]
    public void The_old_system_refuses_what_its_own_table_cannot_hold()
    {
        Assert.Throws<InputError>(() => Certify(First, 7.5m));
        Assert.Throws<InputError>(() => Certify(First, 7, note: "Łukasik"));
    }

    [Theory]
    [InlineData("new")]
    [InlineData("old")]
    public void An_old_job_run_by_hand_is_caught_and_a_person_decides(string keep)
    {
        SwitchToNew();
        var id = _slice.RunOldJob();
        var row = Row(id);
        Assert.Equal(RowState.ChangedBehind, row.State);
        Assert.Equal(0, _slice.State().Relay.Waiting);
        Assert.Throws<Conflict>(() => _slice.Switch("old", _slice.State().Epoch));

        Certify(id, 9); // must not silently overwrite what the job wrote
        Assert.Equal(row.Old.Amount, Row(id).Old.Amount);
        Assert.Equal(RowState.ChangedBehind, Row(id).State);

        var kept = keep == "new" ? Row(id).New.Amount : Row(id).Old.Amount;
        _slice.Resolve(id, keep);
        Assert.Equal((kept, kept, RowState.InStep), (Row(id).New.Amount, Row(id).Old.Amount, Row(id).State));
        Assert.True(_slice.State().Gate.Open);
    }

    [Fact]
    public void The_same_job_before_the_switch_is_ordinary_work_and_is_copied()
    {
        var id = _slice.RunOldJob();
        Assert.Equal(RowState.InStep, Row(id).State);
        Assert.Equal(2, Row(id).New.Version);
    }

    [Fact]
    public void The_second_of_two_visitors_is_told_the_ground_has_moved()
    {
        _slice.MatchOldArithmetic();
        _slice.Switch("new", 1);
        Assert.Equal("epoch-moved", Assert.Throws<Conflict>(() => _slice.Switch("new", 1)).Code);
        Assert.Equal("already-there", Assert.Throws<Conflict>(() => _slice.Switch("new", 2)).Code);

        var id = First;
        _slice.Certify(id, 9, "C", "", 1, "none");
        Assert.Equal("row-moved", Assert.Throws<Conflict>(() => _slice.Certify(id, 6, "C", "", 1, "none")).Code);
        Assert.Equal(9, Row(id).New.Credits);
    }

    [Fact]
    public async Task Many_writers_at_once_leave_both_databases_in_step()
    {
        SwitchToNew();
        var ids = _slice.State().Rows.Select(r => r.StudentId).ToArray();
        var saved = 0;
        await Task.WhenAll(Enumerable.Range(0, 60).Select(i => Task.Run(() =>
        {
            try { Certify(ids[i % 6], 3 + i % 10); Interlocked.Increment(ref saved); }
            catch (Conflict) { }
        })));
        var s = _slice.State();
        Assert.All(s.Rows, r => Assert.Equal(RowState.InStep, r.State));
        Assert.Equal(saved, s.Rows.Sum(r => r.New.Version - 1));
    }

    [Fact]
    public void The_rule_cannot_change_while_the_new_service_is_paying_by_it()
    {
        SwitchToNew();
        Assert.Throws<Conflict>(() => _slice.AcceptDifference("Memo 26-14"));
    }

    [Theory]
    [InlineData(-1, "C", "")]
    [InlineData(25, "C", "")]
    [InlineData(7.25, "C", "")]
    [InlineData(7, "X", "")]
    public void Bad_certifications_are_refused(decimal credits, string status, string note)
    {
        SwitchToNew();
        Assert.Throws<InputError>(() => Certify(First, credits, status, note: note));
        Assert.Throws<InputError>(() => Certify(First, 7, note: new string('x', 121)));
        Assert.Throws<InputError>(() => Certify(First, 7, failAt: "sometimes"));
    }

    [Fact]
    public void Damaged_files_are_replaced_by_the_sample()
    {
        _slice.Dispose();
        File.WriteAllText(Path.Combine(_dir, "new.db"), "this is not a database, it only sits where one should be");
        _slice = new Slice(_dir);
        Assert.Equal(24, _slice.State().Rows.Count);
    }

    [Fact]
    public void Keeping_a_value_DB2_cannot_hold_is_refused_and_not_reported_as_sent()
    {
        SwitchToNew();
        var id = _slice.RunOldJob();
        Certify(id, 7.5m);
        var version = Row(id).New.Version;
        var refused = Assert.Throws<Conflict>(() => _slice.Resolve(id, "new"));
        Assert.Contains("whole number", refused.Message);
        Assert.Equal(version, Row(id).New.Version);
        _slice.Resolve(id, "old");
        Assert.True(_slice.State().Gate.Open);
    }

    [Fact]
    public void The_reader_can_add_up_the_difference_from_the_rows_shown()
    {
        var d = Assert.Single(_slice.State().Evidence.Differences);
        Assert.Equal(d.Count, d.Samples.Count);
        Assert.Equal(4.15m, d.PaidMore); // 0.43 + 1.04 + 0.93 + 0.79 + 0.45 + 0.51
        Assert.Equal(d.PaidMore, d.Samples.Sum(c => c.New - c.Old));
        Assert.All(d.Samples, c => Assert.Equal(c.Old, Award.TermAmount(c.Annual, c.Credits, c.Status, Arithmetic.LikeOldProgram)));
    }

    [Fact]
    public void A_sample_left_half_way_is_put_back_for_the_next_visitor()
    {
        SwitchToNew();
        _slice.ResetIfIdle(DateTime.UtcNow.AddMinutes(29));
        Assert.Equal("new", _slice.State().Owner);
        _slice.ResetIfIdle(DateTime.UtcNow.AddMinutes(31));
        Assert.Equal(("old", 1L), (_slice.State().Owner, _slice.State().Epoch));
        Assert.Single(_slice.State().Journal);
    }

    [Fact]
    public void A_late_change_is_told_in_full_amounts_and_names_the_database()
    {
        SwitchToNew();
        Certify(First, 0, "W", "before-send");
        Assert.Contains("amount 0.00 (DB2: 1600.00)", _slice.State().Gate.Checks.Single(c => c.Id == "arrived").Detail);
    }

    [Fact]
    public void Reset_brings_the_sample_back()
    {
        SwitchToNew();
        Certify(First, 7.5m, failAt: "before-send");
        _slice.Reset();
        var s = _slice.State();
        Assert.Equal(("old", 1L, true, 0, 0), (s.Owner, s.Epoch, s.Relay.Up, s.Relay.Waiting, s.Relay.Parked));
        Assert.All(s.Rows, r => Assert.Equal(RowState.InStep, r.State));
    }
}
