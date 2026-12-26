using EditReview;

public class CorrectionTests
{
    static readonly Reviewer Reviewer = new(new Runner());
    static readonly Corrector Corrector = new(Reviewer, new ModelGateway(null));

    static async Task<Decision[]> Decide(Change c, Func<Behaviour, bool> asked) =>
        (await Reviewer.ReviewAsync(c)).ToDecide.Select(b => new Decision(b.Id, asked(b))).ToArray();

    static bool RefillAsked(Behaviour b) => b.Facts.Where(f => f.Unusual).All(f => f.Name is "Supply" or "LabAgeDays");

    [Fact]
    public async Task Taking_out_the_two_wrong_edits_keeps_the_ninety_day_order()
    {
        var c = ReviewTests.Sample("refill");
        var r = await Corrector.CheckAsync(new CheckRequest(c, await Decide(c, RefillAsked)));

        Assert.Contains("r.Hematocrit == null", r.Code);
        Assert.Contains("r.DaysOnHand > 7", r.Code);
        Assert.Contains("labLimitDays", r.Code);
        Assert.Equal(0, r.Judgement!.StillThere.Count + r.Judgement.Lost.Count + r.Judgement.New.Count + r.Judgement.NotJudged);

        // The agent wrote a test for its own mistake, so the corrected code must fail it.
        Assert.False(r.Ready);
        Assert.Equal(["Seven_days_on_hand_is_too_early"], r.WrongTests);

        var again = await Corrector.CheckAsync(new CheckRequest(c, await Decide(c, RefillAsked), r.Code, r.WrongTests));
        Assert.True(again.Ready, string.Join("; ", again.Blocks));
        Assert.DoesNotContain("Seven_days_on_hand", again.TestFile);
    }

    [Fact]
    public async Task Review_tests_tell_the_old_the_new_and_the_corrected_code_apart()
    {
        var c = ReviewTests.Sample("refill");
        var r = await Corrector.CheckAsync(new CheckRequest(c, await Decide(c, RefillAsked)));
        var mine = r.Tests.Where(t => t.FromReview).ToArray();
        Assert.All(mine, t => Assert.True(t.Corrected));
        Assert.All(mine.Where(t => !t.Asked!.Value), t => Assert.Equal((true, false), (t.Old, t.Agent)));
        Assert.All(mine.Where(t => t.Asked!.Value), t => Assert.Equal((false, true), (t.Old, t.Agent)));
    }

    [Fact]
    public async Task Calling_a_mistake_asked_for_keeps_it_and_says_so()
    {
        var c = ReviewTests.Sample("refill");
        var r = await Corrector.CheckAsync(new CheckRequest(c, await Decide(c, _ => true)));
        Assert.Equal(Hunks.Normal(c.After!), r.Code);
        Assert.True(r.Ready);
    }

    [Fact]
    public async Task An_edit_with_a_wanted_and_an_unwanted_part_is_not_split_by_rule()
    {
        var c = ReviewTests.Sample("pause");
        var decisions = await Decide(c, b => b.To == "a higher amount" && b.From != "0");
        var r = await Corrector.CheckAsync(new CheckRequest(c, decisions));
        Assert.False(r.Ready);
        Assert.Contains("MidpointRounding.AwayFromZero", r.Code);
        Assert.Equal([1], r.MixedEdits);
        Assert.True(r.Judgement!.StillThere.Count > 0);

        const string early = "        if (daysUsed <= 3)\n            return price;\n\n";
        const string paid = "        if (alreadyPaidOut || daysUsed >= 30)\n            return 0m;\n\n";
        Assert.Contains(early + paid, r.Code);
        var byHand = await Corrector.CheckAsync(new CheckRequest(c, decisions, r.Code.Replace(early + paid, paid + early)));
        Assert.True(byHand.Ready, string.Join("; ", byHand.Blocks));
        Assert.Equal(byHand.Judgement!.NotJudged > 0, byHand.Note.Contains("Not judged"));
    }

    [Fact]
    public async Task A_hand_edit_that_loses_or_adds_something_is_caught()
    {
        var c = ReviewTests.Sample("refill");
        var decisions = await Decide(c, RefillAsked);
        var lost = await Corrector.CheckAsync(new CheckRequest(c, decisions, c.Before));
        Assert.True(lost.Judgement!.Lost.Count > 0);
        Assert.False(lost.Ready);

        var good = (await Corrector.CheckAsync(new CheckRequest(c, decisions))).Code;
        var added = await Corrector.CheckAsync(new CheckRequest(c, decisions, good.Replace("> 54m", "> 53m")));
        Assert.True(added.Judgement!.New.Count > 0);
        Assert.False(added.Ready);
    }

    // By hand: a 90-day order with a 120-day-old lab went to a doctor, and now waits for a lab.
    // Turn down only the lab edit and the 90-day order itself stays, so the answer is Ship and not the old DoctorReview.
    [Fact]
    public async Task Turning_down_an_edit_means_as_if_it_was_never_made()
    {
        var c = ReviewTests.Sample("refill");
        var r = await Corrector.CheckAsync(new CheckRequest(c, await Decide(c, b => b.To == "Ship" && b.From == "DoctorReview"), null, ["Ninety_day_order_with_old_lab_waits", "Seven_days_on_hand_is_too_early"]));
        Assert.Contains(r.Tests, t => t is { FromReview: true, Asked: false, Name: "Ship_when_Supply_Days90_and_LabAgeDays_120", Corrected: true });
        Assert.True(r.Ready, string.Join("; ", r.Blocks));
    }

    [Fact]
    public async Task Undecided_differences_stop_the_check()
    {
        var c = ReviewTests.Sample("refill");
        var e = await Assert.ThrowsAsync<InputException>(() => Corrector.CheckAsync(new CheckRequest(c, [])));
        Assert.Contains("5", e.Message);
    }

    [Fact]
    public async Task Clean_rewrite_is_ready_at_once()
    {
        var r = await Corrector.CheckAsync(new CheckRequest(ReviewTests.Sample("panel"), []));
        Assert.True(r.Ready);
        Assert.Contains("no difference found", r.Note);
    }

    [Fact]
    public async Task Rules_suggest_what_the_ticket_mentions()
    {
        var c = ReviewTests.Sample("refill");
        var s = await Corrector.SuggestAsync(c);
        var expected = await Decide(c, RefillAsked);
        Assert.Equal(expected.Select(d => (d.Id, d.Asked)), s.Items.Select(i => (i.Id, i.Asked)));
        Assert.False(s.FromModel);
        Assert.Contains("hematocrit", s.Items.First(i => i.Why.Contains("ematocrit")).Why.ToLower());
    }
}
