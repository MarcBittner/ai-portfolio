using ReplayDesk;

namespace ReplayDeskTests;

/// <summary>Yearly premiums are multiples of 365, so every expected amount is dollars a day times days and can be checked by hand.</summary>
public class PlannerTests
{
    private static PlanItem Item(IReadOnlyList<PlanItem> plan, string messageId) => plan.Single(i => i.Message.MessageId == messageId);

    [Theory]
    [InlineData("HT-2041-t1", Verdict.LedgerOnly, 18250.0)]     // the carrier has it, the ledger does not
    [InlineData("HT-2041-t2", Verdict.SendAgain, 3500.0)]       // $10 a day, 350 days left from 1 December
    [InlineData("VH-1230-t1", Verdict.VoidExtra, null)]
    [InlineData("VH-1188-t2", Verdict.Approve, 440.0)]          // $10 a day, 44 days from 1 September to 15 October
    [InlineData("SC-3360-t2", Verdict.SendAgain, -8850.0)]      // $30 a day, 295 days left from 10 November
    [InlineData("SC-3391-t3", Verdict.Hold, null)]              // transaction 2 was never seen
    [InlineData("SC-3350-t1", Verdict.Settle, null)]
    [InlineData("SC-3307-t1", Verdict.SendAgain, 29200.0)]
    [InlineData("SC-3307-t2", Verdict.SendAgain, 3650.0)]
    [InlineData("HT-2090-t1", Verdict.SendAgain, 5475.0)]
    [InlineData("HT-2090-t1-again", Verdict.Settle, null)]
    [InlineData("HT-2077-t1", Verdict.Fix, null)]
    [InlineData("HT-2077-t2", Verdict.Wait, null)]
    public async Task Sample_verdicts(string id, Verdict verdict, double? amount)
    {
        var item = Item(Planner.Plan(await Sample.Create()), id);
        Assert.Equal(verdict, item.Verdict);
        Assert.Equal((decimal?)amount, item.Amount);
    }

    [Fact]
    public async Task Steps_keep_the_order_of_each_policy_and_leave_out_what_waits()
    {
        var plan = Planner.Plan(await Sample.Create());
        Assert.Equal(13, plan.Count);
        Assert.Equal(["HT-2041-t1", "HT-2041-t2", "SC-3360-t2", "SC-3350-t1", "SC-3307-t1", "SC-3307-t2", "HT-2090-t1", "HT-2090-t1-again"],
            plan.Where(i => i.Step is not null).OrderBy(i => i.Step).Select(i => i.Message.MessageId));
        Assert.All(plan, i => Assert.Equal(i.Runs, i.Step is not null));
    }

    [Fact]
    public async Task An_approval_counts_only_for_the_amount_that_was_approved()
    {
        var w = await Sample.Create();
        var late = Item(Planner.Plan(w), "VH-1188-t2");
        w.Approvals[late.Message.Number] = new(440m);
        Assert.Equal(Verdict.SendAgain, Item(Planner.Plan(w), "VH-1188-t2").Verdict);
        w.Approvals[late.Message.Number] = new(439m);
        Assert.Equal(Verdict.Approve, Item(Planner.Plan(w), "VH-1188-t2").Verdict);
    }

    [Fact]
    public async Task When_the_function_checks_first_a_known_carrier_record_needs_no_special_treatment()
    {
        var w = await Sample.Create();
        w.ChecksFirst = true;
        var plan = Planner.Plan(w);
        Assert.Equal(Verdict.SendAgain, Item(plan, "HT-2041-t1").Verdict);
        Assert.Null(Item(plan, "HT-2041-t1").CarrierRef);
        Assert.Equal(Verdict.VoidExtra, Item(plan, "VH-1230-t1").Verdict);
        Assert.Equal(Verdict.Hold, Item(plan, "SC-3391-t3").Verdict);
        Assert.Equal(Verdict.Approve, Item(plan, "VH-1188-t2").Verdict);
    }

    [Fact]
    public void Two_versions_of_one_number_are_held_both()
    {
        var w = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650), Desk.Dead("b", "P-1", 1, "NewBusiness", "2026-01-01", 7300));
        Assert.All(Planner.Plan(w), i => Assert.Equal(Verdict.Hold, i.Verdict));
    }

    [Fact]
    public void Nothing_after_a_held_message_goes_ahead_of_it()
    {
        var w = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650), Desk.Dead("c", "P-1", 3, "Endorsement", "2026-03-01", 7300),
            Desk.Dead("d", "P-1", 4, "Endorsement", "2026-04-01", 10950));
        Assert.Equal([Verdict.SendAgain, Verdict.Hold, Verdict.Wait], Planner.Plan(w).Select(i => i.Verdict));
    }

    [Fact]
    public void An_unreadable_message_stops_its_whole_policy_because_its_place_is_unknown()
    {
        var w = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650), new StoredMessage(0, "x", "P-1", Desk.Early, "<xml/>", new Dictionary<string, object>()),
            Desk.Dead("b", "P-2", 1, "NewBusiness", "2026-01-01", 3650));
        var plan = Planner.Plan(w);
        Assert.Equal(Verdict.Wait, Item(plan, "a").Verdict);
        Assert.Equal(Verdict.Fix, Item(plan, "x").Verdict);
        Assert.Equal(Verdict.SendAgain, Item(plan, "b").Verdict);
    }

    [Theory]
    [InlineData("Endorsement", "2026-02-01", 7300, Verdict.Hold)]    // starts before the change ahead of it
    [InlineData("Endorsement", "2027-01-02", 7300, Verdict.Hold)]    // after the last day of the term
    [InlineData("Cancellation", "2026-06-01", 0, Verdict.SendAgain)]
    public void The_dates_of_a_policy_must_run_forward(string type, string effective, int premium, Verdict expected)
    {
        var w = Desk.With(Desk.Dead("c", "P-1", 3, type, effective, premium));
        Desk.Booked(w, "P-1", 1, "NewBusiness", "2026-01-01", 3650);
        Desk.Booked(w, "P-1", 2, "Endorsement", "2026-03-01", 10950);
        Assert.Equal(expected, Planner.Plan(w).Single().Verdict);
    }

    [Fact]
    public void Nothing_is_booked_on_a_policy_that_was_cancelled()
    {
        var w = Desk.With(Desk.Dead("c", "P-1", 3, "Endorsement", "2026-06-01", 7300));
        Desk.Booked(w, "P-1", 1, "NewBusiness", "2026-01-01", 3650);
        Desk.Booked(w, "P-1", 2, "Cancellation", "2026-03-01", 0);
        Assert.Equal(Verdict.Hold, Planner.Plan(w).Single().Verdict);
    }

    [Fact]
    public void Systems_that_contradict_each_other_are_held()
    {
        // The carrier stored another premium than the message carries.
        var other = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650));
        other.Carrier.Records.Add(new("CR-1", "P-1", 1, 7300, new(2026, 1, 1)));
        Assert.Equal(Verdict.Hold, Planner.Plan(other).Single().Verdict);

        // The ledger booked it, but the carrier knows nothing of it.
        var missing = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650));
        Desk.Booked(missing, "P-1", 1, "NewBusiness", "2026-01-01", 3650, carrier: false);
        Assert.Equal(Verdict.Hold, Planner.Plan(missing).Single().Verdict);

        // The ledger booked another version.
        var changed = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650));
        Desk.Booked(changed, "P-1", 1, "NewBusiness", "2026-01-01", 7300);
        Assert.Equal(Verdict.Hold, Planner.Plan(changed).Single().Verdict);
    }

    [Fact]
    public void Two_late_endorsements_add_up_to_what_the_right_order_would_have_booked()
    {
        var w = Desk.With(Desk.Dead("b", "P-1", 2, "Endorsement", "2026-02-01", 7300), Desk.Dead("c", "P-1", 3, "Endorsement", "2026-03-01", 14600));
        Desk.Booked(w, "P-1", 1, "NewBusiness", "2026-01-01", 3650);
        Desk.Booked(w, "P-1", 4, "Endorsement", "2026-04-01", 10950);
        var plan = Planner.Plan(w);
        Assert.Equal([Verdict.Approve, Verdict.Wait], plan.Select(i => i.Verdict));
        Assert.Equal(590m, plan[0].Amount);                       // $10 a day for 59 days
        w.Approvals[plan[0].Message.Number] = new(590m);
        plan = Planner.Plan(w);
        Assert.Equal([Verdict.SendAgain, Verdict.Approve], plan.Select(i => i.Verdict));
        Assert.Equal(620m, plan[1].Amount);                       // $20 a day for 31 days
        // In order: 3650 + 10*334 + 20*306 - 10*275 = 10,360. Booked so far: 3650 + 20*275 = 9,150.
        Assert.Equal(10360m - 9150m, plan.Sum(i => i.Amount));
    }
}
