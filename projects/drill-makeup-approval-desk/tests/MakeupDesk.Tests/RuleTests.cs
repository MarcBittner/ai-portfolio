namespace MakeupDesk.Tests;

public class RuleTests
{
    static readonly State S = Sample.State();
    static Request R(int id) => S.Requests.First(r => r.Id == id);
    static DateOnly D(int m, int d) => new(2027, m, d);
    static string[] Failed(State s, Request r) => RuleBook.Checks(s, r).Where(c => !c.Passed).Select(c => c.Rule).ToArray();
    static State Only(MakeupDay[] days, params Request[] requests) => S with { Days = days, Requests = requests, Duties = [] };

    [Theory]
    [InlineData(1, "")]
    [InlineData(2, "orders")]        // on orders 23 to 29 August
    [InlineData(4, "year")]          // 2 October is the next fiscal year; 11 July + 90 days is 9 October
    [InlineData(5, "daily,seat")]    // 14 August already holds two periods of regular drill
    [InlineData(6, "hours")]         // two periods need 8 hours, 08:00 to 14:00 is 6
    [InlineData(8, "excused")]
    public void Each_sample_request_fails_only_the_rule_it_was_written_for(int id, string expected) =>
        Assert.Equal(expected, string.Join(",", Failed(S, R(id))));

    [Fact]
    public void Limits_are_inclusive_on_the_last_day_and_exact_on_hours()
    {
        var days = new[] { new MakeupDay(D(9, 3), "X", 1), new MakeupDay(D(9, 4), "X", 1), new MakeupDay(D(9, 30), "X", 1) };
        var june5 = R(2) with { Day = D(9, 3) };                       // 5 June + 90 days = 3 September
        Assert.Empty(Failed(Only(days, june5), june5));
        Assert.Equal(["window"], Failed(Only(days, june5), june5 with { Day = D(9, 4) }));
        Assert.Empty(Failed(Only(days, R(1)), R(1) with { Day = D(9, 30) }));
        Assert.Equal(["hours"], Failed(Only(days, june5), june5 with { Ends = new(14, 59) }));
        Assert.Equal(["ahead", "seat"], Failed(Only(days, june5), june5 with { Day = S.Today }));
        Assert.Contains("hours", Failed(S, R(1) with { Starts = new(15, 0), Ends = new(7, 0) }));
    }

    [Fact]
    public void Fiscal_year_turns_on_the_first_of_october()
    {
        Assert.Equal(D(9, 30), Calendar.YearEnd(D(9, 30)));
        Assert.Equal(new DateOnly(2028, 9, 30), Calendar.YearEnd(D(10, 1)));
    }

    [Fact]
    public void Approving_the_popular_day_takes_the_only_day_another_member_has()
    {
        var a = Planner.Advise(S, R(1));
        Assert.Equal(Verdict.Costs, a.Verdict);
        Assert.Equal([2], a.Losers);                                    // Whitlock can only work 21 August
        Assert.Equal(D(8, 27), a.Suggested);
        Assert.Equal(Verdict.Ready, Planner.Advise(S, R(1) with { Day = D(8, 27) }).Verdict);
    }

    [Fact]
    public void A_seat_more_on_that_day_makes_the_same_request_safe()
    {
        var wider = S with { Days = S.Days.Select(d => d.Day == D(8, 21) ? d with { Seats = 3 } : d).ToList() };
        Assert.Equal(Verdict.Ready, Planner.Advise(wider, R(1)).Verdict);
    }

    [Fact]
    public void The_sample_gives_the_advice_worked_out_by_hand()
    {
        Assert.Equal(D(8, 21), Planner.Advise(S, R(2)).Suggested);
        Assert.Equal(D(9, 25), Planner.Advise(S, R(4)).Suggested);
        var hours = Planner.Advise(S, R(6));
        Assert.Equal((D(9, 18), new TimeOnly(16, 0)), (hours.Suggested!.Value, hours.SuggestedEnd!.Value));
        var none = Planner.Advise(S, R(7));                             // orders to 30 August, last day 4 September
        Assert.Equal((Verdict.NoDay, D(9, 4)), (none.Verdict, none.AddDay!.Value));
        Assert.Equal(Verdict.Never, Planner.Advise(S, R(8)).Verdict);
        Assert.Equal([1, 2, 3, 4, 5, 6, 9], Planner.Place(S).Keys.Order());
    }

    [Fact]
    public void A_day_that_only_works_at_another_members_cost_is_not_called_no_day()
    {
        var quill = R(1) with { Day = D(9, 1) };                       // no supervisor on 1 September
        var board = Only([new(D(8, 28), "X", 1)], quill, R(2));        // Whitlock's deadline is earlier, so the seat is his
        var a = Planner.Advise(board, quill);
        Assert.Equal(("short", D(8, 28)), (a.Verdict, a.Suggested!.Value));
        Assert.Equal([2], a.Losers);
    }

    [Fact]
    public void One_member_cannot_sit_two_makeups_on_one_day()
    {
        var a = R(1); var b = R(1) with { Id = 50, Missed = D(7, 11), Periods = 1 };
        var oneDay = Only([new(D(8, 28), "X", 5)], a, b);
        Assert.Single(Planner.Place(oneDay));
        var approved = oneDay.With(a with { Status = Status.Approved, Day = D(8, 28) });
        Assert.Contains("daily", Failed(approved, b with { Day = D(8, 28) }));
    }

    [Fact]
    public void Placement_matches_an_exhaustive_search_on_random_boards()
    {
        var random = new Random(7);
        for (var board = 0; board < 400; board++)
        {
            var days = Enumerable.Range(0, 4).Select(i => new MakeupDay(D(8, 21).AddDays(i * 7), "X", random.Next(0, 3))).ToArray();
            var requests = Enumerable.Range(1, 6).Select(i => R(1) with { Id = i, MemberId = random.Next(1, 5), Periods = random.Next(1, 3), Missed = D(5, 25).AddDays(random.Next(0, 40)) }).ToArray();
            var duties = Enumerable.Range(0, 7).Select(_ => new Duty(random.Next(1, 5), days[random.Next(4)].Day, Duty.Orders, 0)).ToArray();
            var s = Only(days, requests) with { Duties = duties };
            var placed = Planner.Place(s);
            Assert.All(placed.GroupBy(p => p.Value), g => Assert.True(g.Count() <= days.First(d => d.Day == g.Key).Seats));
            Assert.All(placed.GroupBy(p => (p.Value, requests.First(r => r.Id == p.Key).MemberId)), g => Assert.Single(g));
            Assert.Equal(Best(s, requests, 0, []), placed.Count);
        }
    }

    static int Best(State s, Request[] rs, int i, List<(int Member, DateOnly Day)> used)
    {
        if (i == rs.Length) return used.Count;
        var best = Best(s, rs, i + 1, used);
        foreach (var d in s.Days)
        {
            if (!RuleBook.DayWorks(s, rs[i], d.Day) || used.Contains((rs[i].MemberId, d.Day)) || used.Count(u => u.Day == d.Day) >= d.Seats) continue;
            used.Add((rs[i].MemberId, d.Day));
            best = Math.Max(best, Best(s, rs, i + 1, used));
            used.RemoveAt(used.Count - 1);
        }
        return best;
    }
}
