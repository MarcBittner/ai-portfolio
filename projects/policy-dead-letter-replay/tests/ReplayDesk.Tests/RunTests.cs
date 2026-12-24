using ReplayDesk;

namespace ReplayDeskTests;

public class RunTests
{
    [Fact]
    public async Task Sending_everything_back_unchanged_does_the_damage_the_plan_avoids()
    {
        var w = await Sample.Create();
        var report = await BlindTrial.Run(w);
        var results = report.Rows.ToDictionary(r => r.MessageId, r => r.Result);

        // Sent less than 12 hours ago under the same ID: Service Bus swallows them.
        foreach (var id in new[] { "SC-3307-t1", "SC-3307-t2", "HT-2090-t1", "HT-2090-t1-again", "HT-2077-t1", "HT-2077-t2" })
            Assert.Equal(BlindResult.Lost, results[id]);
        Assert.Equal(BlindResult.TwiceAtCarrier, results["HT-2041-t1"]);
        Assert.Equal(BlindResult.TwiceAtCarrier, results["VH-1230-t1"]);
        Assert.Equal(BlindResult.FailedAgain, results["SC-3350-t1"]);
        Assert.Equal(BlindResult.WrongPremium, results["VH-1188-t2"]);
        Assert.Equal(BlindResult.OutOfTurn, results["SC-3391-t3"]);
        Assert.Equal(BlindResult.Fine, results["HT-2041-t2"]);
        Assert.Equal(BlindResult.Fine, results["SC-3360-t2"]);

        Assert.Equal(2, report.ExtraCarrierRecords);
        Assert.Equal(29200m + 3650m + 5475m, report.Unbooked);
        // Booked at -$5 a day for 303 days, owed +$10 a day for 44 days: 1,515 + 440.
        Assert.Equal(1955m, report.Misbooked);
        Assert.Equal(13, w.Broker.DeadLetters.Count);
    }

    [Fact]
    public async Task The_plan_books_what_it_forecast_and_leaves_one_carrier_record_each()
    {
        var w = await Sample.Create();
        var plan = Planner.Plan(w);
        var report = await Runner.Run(w, CarrierToday.Up);

        Assert.True(report.Finished);
        Assert.Equal(8, report.Steps.Count(s => s.Result == StepResult.Done));
        foreach (var i in plan.Where(i => i.Amount is not null && i.Runs))
        {
            Assert.Equal(i.Amount, w.Ledger.Find(i.Read.Txn!.Policy)!.Entries.Single(e => e.Sequence == i.Read.Txn!.Sequence).Amount);
            Assert.Single(w.Carrier.Active(i.Read.Txn!.Policy, i.Read.Txn!.Sequence));
        }
        Assert.Equal(["HT-2077-t1", "HT-2077-t2", "SC-3391-t3", "VH-1188-t2", "VH-1230-t1"], w.Broker.DeadLetters.Select(d => d.MessageId).Order(StringComparer.Ordinal));
        Assert.Empty(w.Broker.Active);
    }

    [Fact]
    public async Task A_timeout_stops_the_run_and_the_next_plan_does_not_send_that_one_to_the_carrier_again()
    {
        var w = await Sample.Create();
        var before = w.Broker.DeadLetters.Count;
        var report = await Runner.Run(w, CarrierToday.TimesOutOnSecondCall);

        // HT-2041-t1 needs no carrier call, HT-2041-t2 is the first call, SC-3360-t2 the second.
        Assert.False(report.Finished);
        Assert.Equal([StepResult.Done, StepResult.Done, StepResult.Failed, StepResult.NotStarted], report.Steps.Take(4).Select(s => s.Result));
        Assert.Equal("SC-3360-t2", report.Steps[2].MessageId);
        Assert.Equal(before - 2, w.Broker.DeadLetters.Count);
        Assert.Contains(w.Broker.DeadLetters, d => d.MessageId == "SC-3360-t2");

        var again = Planner.Plan(w).Single(i => i.Message.MessageId == "SC-3360-t2");
        Assert.Equal(Verdict.LedgerOnly, again.Verdict);
        Assert.True((await Runner.Run(w, CarrierToday.Up)).Finished);
        Assert.Single(w.Carrier.Active("SC-3360", 2));
        Assert.Equal(10950m - 8850m, w.Ledger.Find("SC-3360")!.Total);
    }

    [Fact]
    public async Task With_the_carrier_down_nothing_is_lost()
    {
        var w = await Sample.Create();
        var report = await Runner.Run(w, CarrierToday.Down);
        Assert.False(report.Finished);
        Assert.Equal(StepResult.Failed, report.Steps[1].Result);
        Assert.Equal(12, w.Broker.DeadLetters.Count);
        Assert.Empty(w.Broker.Active);
    }

    [Fact]
    public async Task A_message_can_be_sent_again_after_its_first_resend_failed()
    {
        var w = await Sample.Create();
        await Runner.Run(w, CarrierToday.Down);
        await Runner.Run(w, CarrierToday.Down);
        Assert.True((await Runner.Run(w, CarrierToday.Up)).Finished);
        Assert.Equal(5, w.Broker.DeadLetters.Count);
    }

    [Fact]
    public async Task After_every_decision_the_ledger_equals_the_chain_worked_out_from_scratch()
    {
        var w = await Sample.Create();
        long Number(string id) => w.Broker.DeadLetters.Single(d => d.MessageId == id).Number;
        DeskActions.Approve(w, Number("VH-1188-t2"), 440m);
        DeskActions.Void(w, Number("VH-1230-t1"), w.Carrier.Active("VH-1230", 1)[1].Ref);
        DeskActions.Repair(w, Number("HT-2077-t1"), Desk.Body("HT-2077", 1, "NewBusiness", "2026-11-17", 7300));
        Assert.True((await Runner.Run(w, CarrierToday.Up)).Finished);

        Assert.Equal("SC-3391-t3", Assert.Single(w.Broker.DeadLetters).MessageId);
        // $9,125, then $10 a day for 303 days, then $5 a day for 259 days.
        Assert.Equal(9125m + 3030m + 1295m, w.Ledger.Find("VH-1188")!.Total);
        Assert.Equal(14600m, w.Ledger.Find("VH-1188")!.YearlyNow);
        Assert.Equal(7300m + 3350m, w.Ledger.Find("HT-2077")!.Total);   // $10 a day for 335 days
        foreach (var a in w.Ledger.Accounts.Where(a => a.Policy != "SC-3391"))
            Assert.Equal(Premium.OfChain(a.Entries.Select(e => new PolicyTxn("", a.Policy, e.Sequence, e.Type, e.Effective, e.AnnualPremium, ""))), a.Total);
        Assert.All(w.Carrier.Records.Where(r => !r.Voided).GroupBy(r => (r.Policy, r.Sequence)), g => Assert.Single(g));
    }

    [Fact]
    public async Task Actions_that_do_not_fit_the_message_are_refused()
    {
        var w = await Sample.Create();
        long Number(string id) => w.Broker.DeadLetters.Single(d => d.MessageId == id).Number;
        Assert.Throws<DeskRefused>(() => DeskActions.Approve(w, Number("SC-3307-t1"), 29200m));
        Assert.Throws<DeskRefused>(() => DeskActions.Approve(w, Number("VH-1188-t2"), 1m));
        Assert.Throws<DeskRefused>(() => DeskActions.Void(w, Number("VH-1230-t1"), "CR-9999"));
        Assert.Throws<DeskRefused>(() => DeskActions.Void(w, Number("HT-2041-t1"), w.Carrier.Active("HT-2041", 1)[0].Ref));
        Assert.Throws<DeskRefused>(() => DeskActions.Repair(w, 99999, "{}"));
        // A repair may not turn the message into one for another policy.
        Assert.Throws<DeskRefused>(() => DeskActions.Repair(w, Number("HT-2077-t1"), Desk.Body("HT-2041", 1, "NewBusiness", "2026-11-17", 7300)));
    }

    [Fact]
    public async Task A_new_message_ID_does_not_collide_with_a_dead_letter_that_already_has_it()
    {
        // Somebody replayed "a" before, so r1.a is on the queue too, here with another transaction of another policy.
        var w = Desk.With(Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650, Desk.Now), Desk.Dead("r1.a", "P-2", 2, "Endorsement", "2026-01-01", 3650, Desk.Now));
        var report = await Runner.Run(w, CarrierToday.Up);
        Assert.True(report.Finished, report.Summary);
        Assert.Equal(3650m, w.Ledger.Find("P-1")!.Total);
        Assert.Equal("r1.a", Assert.Single(w.Broker.DeadLetters).MessageId);
    }

    [Fact]
    public async Task Marks_of_an_earlier_replay_are_not_sent_along()
    {
        var old = Desk.Dead("a", "P-1", 1, "NewBusiness", "2026-01-01", 3650) with
        {
            Properties = new Dictionary<string, object> { [ReplayHeaders.CarrierRef] = "CR-1", [ReplayHeaders.OutOfSequence] = true, ["tenant"] = "x" }
        };
        var w = Desk.With(old);
        Assert.Equal(["replay-of", "tenant"], Runner.Resend(Planner.Plan(w).Single(), "n").ApplicationProperties.Keys.Order());
        Assert.True((await Runner.Run(w, CarrierToday.Up)).Finished);
    }

    [Fact]
    public async Task Sending_back_unchanged_is_not_called_right_when_the_plan_would_hold_the_message()
    {
        // It takes effect before the change ahead of it. The function books it all the same.
        var early = Desk.With(Desk.Dead("c", "P-1", 3, "Endorsement", "2026-02-01", 7300));
        Desk.Booked(early, "P-1", 1, "NewBusiness", "2026-01-01", 3650);
        Desk.Booked(early, "P-1", 2, "Endorsement", "2026-03-01", 10950);
        Assert.Equal(BlindResult.OutOfTurn, (await BlindTrial.Run(early)).Rows.Single().Result);

        // On the ledger, unknown to the carrier: the function books it a second time.
        var twice = Desk.With(Desk.Dead("b", "P-1", 2, "Endorsement", "2026-02-01", 7300));
        Desk.Booked(twice, "P-1", 1, "NewBusiness", "2026-01-01", 3650);
        Desk.Booked(twice, "P-1", 2, "Endorsement", "2026-02-01", 7300, carrier: false);
        Assert.Equal(BlindResult.WrongPremium, (await BlindTrial.Run(twice)).Rows.Single().Result);
    }

    [Fact]
    public async Task A_function_that_checks_first_adds_no_carrier_record_but_leaves_the_extra_one()
    {
        var w = await Sample.Create();
        w.ChecksFirst = true;
        var report = await BlindTrial.Run(w);
        var results = report.Rows.ToDictionary(r => r.MessageId, r => r.Result);
        Assert.Equal(0, report.ExtraCarrierRecords);
        Assert.Equal(BlindResult.Fine, results["HT-2041-t1"]);
        Assert.Equal(BlindResult.Fine, results["SC-3350-t1"]);
        Assert.Equal(BlindResult.TwiceAtCarrier, results["VH-1230-t1"]);
        Assert.Equal(BlindResult.WrongPremium, results["VH-1188-t2"]);
        Assert.Equal(BlindResult.OutOfTurn, results["SC-3391-t3"]);
        Assert.Equal(6, results.Values.Count(r => r == BlindResult.Lost));
    }
}
