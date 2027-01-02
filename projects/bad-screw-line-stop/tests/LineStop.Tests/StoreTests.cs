using LineStop;
using Microsoft.Data.Sqlite;

public class StoreTests : IDisposable
{
    readonly SqliteConnection _connection = new("Data Source=:memory:");
    readonly Store _store;
    static readonly Reading Bad = new(6.1m, 22), Second = new(10.1m, 25), Repair = new(10.0m, 58);

    public StoreTests()
    {
        _connection.Open();
        _store = new(_connection);
        _store.Create();
        _store.StepDone("s1", "0412", 1, Store.Helper(1));
        _store.StepDone("s2", "0412", 2, Store.Helper(2));
    }

    public void Dispose() => _connection.Dispose();

    IReadOnlyList<Line> Lines => _store.Lines("0412");
    Result Stop(string key = "k1") => _store.RecordReadings(key, "0412", 3, Store.Worker, "A", Bad);
    Result Release() => _store.Release("r1", "0412", 3, Store.Supervisor, Repair);

    [Fact]
    public void A_bad_reading_under_A_writes_the_reading_and_the_hold()
    {
        var result = Stop();
        Assert.Equal(Verdict.Stop, result.Verdict);
        Assert.Equal(["reading", "hold"], Lines.Where(l => l.Station == 3).Select(l => l.Kind));
        Assert.True(_store.Held("0412", 3));
    }

    [Fact]
    public void The_hold_and_the_reading_are_both_written_or_neither()
    {
        using var command = _connection.CreateCommand();
        command.CommandText = "CREATE TRIGGER break BEFORE INSERT ON record WHEN new.kind='hold' BEGIN SELECT RAISE(ABORT,'disk full'); END";
        command.ExecuteNonQuery();
        Assert.Throws<SqliteException>(() => Stop());
        Assert.DoesNotContain(Lines, l => l.Kind == "reading");
    }

    [Fact]
    public void A_late_press_from_an_old_screen_is_refused()
    {
        Stop();
        var late = _store.StepDone("old-screen", "0412", 3, Store.Worker);
        Assert.False(late.Written);
        Assert.Contains("held", late.Message);
    }

    [Fact]
    public void The_next_station_is_refused_when_a_hold_opens_after_the_unit_left()
    {
        _store.RecordReadings("good", "0412", 3, Store.Worker, "A", Repair);
        Stop("late-finding");
        var next = _store.StepDone("station-4", "0412", 4, Store.Worker);
        Assert.False(next.Written);
        Assert.Contains("held", next.Message);
    }

    [Fact]
    public void A_unit_cannot_take_a_step_it_has_not_reached() =>
        Assert.False(_store.StepDone("jump", "0412", 4, Store.Worker).Written);

    [Fact]
    public void Station_3_is_not_done_without_a_good_reading() =>
        Assert.False(_store.StepDone("no-reading", "0412", 3, Store.Worker).Written);

    [Fact]
    public void The_same_press_twice_is_one_line()
    {
        Stop();
        var before = Lines.Count;
        var again = Stop();
        Assert.True(again.Duplicate);
        Assert.Equal(before, Lines.Count);
    }

    [Fact]
    public void Under_B_the_unit_goes_on_and_under_C_the_new_screw_has_its_own_part_lot()
    {
        var b = _store.RecordReadings("b", "0412", 3, Store.Worker, "B", Bad, Second);
        Assert.Equal(Verdict.Go, b.Verdict);
        Assert.Equal(47m, Lines.Last(l => l.Kind == "reading").TurnTotal);
        Assert.Contains(Lines, l => l is { Kind: "step_done", Station: 3 });
    }

    [Fact]
    public void Under_C_the_second_line_names_the_new_screw()
    {
        _store.RecordReadings("c", "0412", 3, Store.Worker, "C", Bad, new Reading(10.2m, 61));
        var readings = Lines.Where(l => l.Kind == "reading").ToList();
        Assert.NotEqual(readings[0].PartLot, readings[1].PartLot);
        Assert.Equal(61m, readings[1].TurnTotal);
    }

    [Fact]
    public void The_worker_cannot_release_the_own_stop_and_a_supervisor_can()
    {
        Stop();
        var own = _store.Release("w", "0412", 3, Store.Worker, Repair);
        Assert.False(own.Written);
        Assert.True(_store.Held("0412", 3));
        Assert.True(Release().Written);
        Assert.False(_store.Held("0412", 3));
        Assert.Contains(Lines, l => l is { Kind: "step_done", Station: 3 });
    }

    [Fact]
    public void A_supervisor_who_recorded_the_reading_cannot_release_it()
    {
        _store.RecordReadings("s", "0412", 3, Store.Supervisor, "A", Bad);
        Assert.False(Release().Written);
    }

    [Fact]
    public void A_repair_out_of_limits_releases_nothing()
    {
        Stop();
        var before = Lines.Count;
        Assert.False(_store.Release("bad-repair", "0412", 3, Store.Supervisor, new(10.0m, 20)).Written);
        Assert.Equal(before, Lines.Count);
        Assert.True(_store.Held("0412", 3));
    }

    [Theory]
    [InlineData("UPDATE record SET who='x'")]
    [InlineData("DELETE FROM record")]
    [InlineData("UPDATE rule SET tight_min=1")]
    [InlineData("DELETE FROM rule")]
    [InlineData("DELETE FROM press")]
    public void The_record_refuses_change_and_deletion(string sql)
    {
        Stop();
        using var command = _connection.CreateCommand();
        command.CommandText = sql;
        Assert.Throws<SqliteException>(() => command.ExecuteNonQuery());
    }

    [Fact]
    public void A_new_rule_version_leaves_old_lines_as_they_were()
    {
        Stop();
        _store.AddRuleVersion(_store.CurrentRule("A") with { Version = 2, TurnMin = 20 });
        Assert.All(Lines.Where(l => l.Station == 3), l => Assert.Equal("A v1", l.Rule));
        Assert.Equal(2, _store.CurrentRule("A").Version);
    }

    [Fact]
    public void A_senseless_reading_writes_nothing()
    {
        var result = _store.RecordReadings("n", "0412", 3, Store.Worker, "A", new Reading(null, 22));
        Assert.False(result.Written);
        Assert.DoesNotContain(Lines, l => l.Station == 3);
    }
}

public class OrdersTests
{
    static string Temp() => Path.Combine(Path.GetTempPath(), $"orders-{Guid.NewGuid():N}.db");

    [Fact]
    public void In_300_orders_nothing_passes_a_hold_is_written_twice_or_stays_stuck()
    {
        var count = Orders.Run(Temp());
        Assert.Equal(new OrdersCount(300, 0, 0, 0), count);
    }

    [Fact]
    public void Without_its_condition_the_statement_lets_units_pass()
    {
        var weak = Sql.Read("step-done");
        var start = weak.IndexOf("/* hold */", StringComparison.Ordinal);
        var end = weak.IndexOf("/* end hold */", StringComparison.Ordinal);
        Assert.True(start > 0 && end > start);
        Assert.True(Orders.Run(Temp(), stepDoneSql: weak.Remove(start, end - start)).PassedAHold > 0);
    }
}
