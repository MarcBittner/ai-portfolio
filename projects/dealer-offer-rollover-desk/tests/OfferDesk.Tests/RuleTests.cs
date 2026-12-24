using OfferDesk.Domain;
using Xunit;

/// <summary>The dollar amounts here were worked out outside the app, from the payment formulas.</summary>
public class RuleTests
{
    const string Head = """
        floor,92
        standard apr,7.49
        finance term,60
        lease term,36
        program,kind,value,term,residual,models,years,trims,regions,starts,ends,condition,not with

        """;
    static readonly DateOnly Day = new(2026, 12, 28);
    static readonly Dealer West = new("D1", "One", "A", "West");
    static readonly Dealer Second = new("D2", "Two", "B", "West");
    static readonly Vehicle Car = new("D1", "S1", "1M8GDM9AXKP042788", 2026, "Tarn", "Trail", 40000, 38500);

    const string Cash = "A,customer cash,2000,,,Tarn,2026,all,West,2026-12-01,2027-01-04,,\n";
    const string Stackable = "C,customer cash,500,,,Tarn,2026,all,West,2026-12-01,2027-01-10,,\n";
    const string Apr = "B,special apr,1.9,60,,Tarn,2026,all,all,2026-12-01,2027-01-04,,A\n";
    const string LeaseRate = "D,lease rate,0.0015,36,60,Tarn,2026,all,all,2026-12-01,2027-01-04,,\n";

    static Bulletin Parse(string programs)
    {
        var (b, errors) = BulletinFile.Parse(Head + programs);
        Assert.Empty(errors);
        return b!;
    }
    static Evaluation Price(string programs, Vehicle? v = null, DateOnly? day = null) =>
        Pricing.Evaluate(v ?? Car, "West", Parse(programs), day ?? Day);
    static ProgramNote Note(Evaluation e, DealType deal, string id) =>
        e.Deals.Single(d => d.Deal == deal).Programs.Single(p => p.Id == id);

    [Fact]
    public void Each_deal_type_gets_its_own_best_legal_combination()
    {
        var e = Price(Cash + Stackable + Apr + LeaseRate);
        Assert.Equal(36000, e.Sheet.Price);   // 38,500 - 2,000 - 500
        Assert.Equal(598, e.Sheet.Finance);   // 1.9% with C beats 7.49% with A and C (650)
        Assert.Equal(356, e.Sheet.Lease);     // A and C both allowed with D
        Assert.Equal(ProgramUse.Used, Note(e, DealType.Finance, "B").Use);
        var beaten = Note(e, DealType.Finance, "A");
        Assert.Equal(ProgramUse.Beaten, beaten.Use);
        Assert.Contains("$650", beaten.Why);
        Assert.Contains("$52", beaten.Why);
    }

    [Fact]
    public void Cash_wins_over_a_weak_special_rate()
    {
        var e = Price(Cash + Stackable + Apr.Replace("1.9", "6.9"));
        Assert.Equal(650, e.Sheet.Finance);
        Assert.Contains("$676", Note(e, DealType.Finance, "B").Why);
    }

    [Fact]
    public void Exclusions_work_both_ways_and_two_small_programs_can_beat_a_big_one()
    {
        var e = Price("""
            A,customer cash,2000,,,Tarn,2026,all,all,2026-12-01,2027-01-04,,
            X,customer cash,1200,,,Tarn,2026,all,all,2026-12-01,2027-01-04,,A
            Y,customer cash,900,,,Tarn,2026,all,all,2026-12-01,2027-01-04,,A
            """);
        Assert.Equal(36400, e.Sheet.Price);
        Assert.Equal(ProgramUse.Beaten, Note(e, DealType.Price, "A").Use);
    }

    [Fact]
    public void Zero_percent_is_a_plain_division()
    {
        Assert.Equal(570, Price(Cash + Stackable + Apr.Replace("1.9", "0")).Sheet.Finance);
    }

    [Fact]
    public void Offers_that_need_proof_never_lower_the_headline_number()
    {
        var e = Price("L,customer cash,1000,,,Tarn,2026,all,all,2026-12-01,2027-01-04,current owners,\n");
        Assert.Equal(38500, e.Sheet.Price);
        Assert.Equal(ProgramUse.NeedsProof, Note(e, DealType.Price, "L").Use);
        Assert.Contains("Current owners may qualify", e.Sheet.PriceTerms);
    }

    [Theory]
    [InlineData("2027-01-04", 36500)]
    [InlineData("2027-01-05", 38500)]
    [InlineData("2026-11-30", 38500)]
    public void A_program_counts_on_its_last_day_and_not_after(string day, int price) =>
        Assert.Equal(price, Price(Cash, day: DateOnly.Parse(day)).Sheet.Price);

    [Theory]
    [InlineData("Tarn,2026,!Trail,West")]
    [InlineData("Tarn,2026,Core/Summit,West")]
    [InlineData("Tarn,2027,all,West")]
    [InlineData("Drover,2026,all,West")]
    [InlineData("Tarn,2026,all,East/Central")]
    public void A_program_outside_its_scope_gives_nothing(string scope) =>
        Assert.Equal(38500, Price($"A,customer cash,2000,,,{scope},2026-12-01,2027-01-04,,\n").Sheet.Price);

    [Fact]
    public void Terms_name_the_first_program_to_end_and_the_due_at_signing()
    {
        var e = Price(Cash + Stackable + LeaseRate);
        Assert.Contains("Ends January 4, 2027", e.Sheet.PriceTerms);
        Assert.Contains("$3,355 due at signing", e.Sheet.LeaseTerms);
        Assert.Contains("60 payments of $650 at 7.49% APR", e.Sheet.FinanceTerms);
    }

    [Fact]
    public void No_lease_program_means_no_lease_payment() => Assert.Null(Price(Cash).Sheet.Lease);

    [Theory]
    [InlineData("1M8GDM9AXKP042788", true)]
    [InlineData("11111111111111111", true)]
    [InlineData("1M8GDM9A1KP042788", false)]
    [InlineData("1M8GDM9AXKP04278", false)]
    [InlineData("1M8GDM9AXKPO42788", false)]
    public void Vin_check_digit(string vin, bool ok) => Assert.Equal(ok, Vin.IsValid(vin));

    // ---- plan ----

    static LiveOffer Live(OfferSheet s) => new(s, s.Price, s.Finance, s.Lease);
    static PlanRow Row(string programs, LiveOffer live, Vehicle? v = null, string? approved = null, params Vehicle[] others) =>
        Planner.Build(Parse(programs), Day, [West, Second], [v ?? Car, .. others], x => x.DealerId == "D1" ? live : LiveOffer.Nothing, _ => approved)
            .First(r => r.Vehicle.DealerId == "D1");

    [Fact]
    public void A_live_price_below_todays_is_too_low_and_one_above_is_too_high()
    {
        var was = Live(Price(Cash).Sheet);
        var cut = Row(Cash.Replace("2000", "1000"), was);
        Assert.Equal((RowState.Ready, LiveError.TooLow), (cut.State, cut.Error));
        var raised = Row(Cash.Replace("2000", "2500"), was);
        Assert.Equal((RowState.Ready, LiveError.TooHigh), (raised.State, raised.Error));
        Assert.Equal(RowState.Right, Row(Cash, was).State);
    }

    [Fact]
    public void The_reason_names_the_program_that_caused_it()
    {
        var was = Live(Price(Cash + Stackable + Apr).Sheet);
        Assert.Equal("Finance is $52 too low. B no longer counts. A now counts.", Row(Cash + Stackable, was).Reason);
        Assert.Contains("Same programs", Row(Cash.Replace("2000", "1500"), Live(Price(Cash).Sheet)).Reason);
    }

    [Fact]
    public void Loss_is_the_worst_gap_over_the_whole_term()
    {
        var row = Row(Cash + Stackable, Live(Price(Cash + Stackable + Apr).Sheet));
        Assert.Equal(52 * 60, Planner.Loss(row, Parse(Cash)));
        Assert.Equal(0, Planner.Loss(Row(Cash, Live(Price("L" + Cash[1..].Replace("2000", "1000")).Sheet)), Parse(Cash)));
    }

    [Fact]
    public void A_live_lease_whose_program_ended_counts_as_too_low()
    {
        var r = Row(Cash, Live(Price(Cash + LeaseRate).Sheet));
        Assert.Equal((RowState.Ready, LiveError.TooLow), (r.State, r.Error));
        Assert.Contains("lease", r.Reason);
    }

    [Fact]
    public void Same_numbers_with_a_new_end_date_is_a_fine_print_change() =>
        Assert.Equal(LiveError.FinePrint, Row(Cash.Replace("2027-01-04", "2027-01-31"), Live(Price(Cash).Sheet)).Error);

    [Fact]
    public void A_move_over_twenty_percent_is_held_until_a_person_approves_those_exact_numbers()
    {
        var was = Live(Price(Cash + LeaseRate).Sheet);
        var typo = Cash.Replace("2000", "11000") + LeaseRate;
        var held = Row(typo, was);
        Assert.Equal(RowState.Held, held.State);
        Assert.Contains(held.Holds, h => h.Code == HoldCode.BigMove && h.CanApprove);
        Assert.Equal(RowState.Ready, Row(typo, was, approved: held.Fingerprint).State);
        Assert.Equal(RowState.Held, Row(typo.Replace("11000", "10900"), was, approved: held.Fingerprint).State);
    }

    [Fact]
    public void Taking_a_price_down_does_not_let_a_typing_error_through_later()
    {
        var was = Price(Cash).Sheet;
        var down = new LiveOffer(OfferSheet.CallForPrice, was.Price, was.Finance, was.Lease);
        Assert.Equal(RowState.Held, Row(Cash.Replace("2000", "20000"), down).State);
    }

    [Fact]
    public void Unusually_large_cash_is_held_when_there_is_no_old_number_to_compare_with() =>
        Assert.Contains(Row(Cash.Replace("2000", "9000"), LiveOffer.Nothing).Holds, h => h.Code == HoldCode.LargeCash);

    [Fact]
    public void A_dealer_price_under_the_floor_is_held_and_one_on_it_is_not()
    {
        Assert.Equal(RowState.Ready, Row(LeaseRate, LiveOffer.Nothing, Car with { Price = 36800 }).State);
        Assert.Contains(Row(LeaseRate, LiveOffer.Nothing, Car with { Price = 36799 }).Holds, h => h.Code == HoldCode.BelowFloor);
    }

    [Fact]
    public void A_held_offer_that_is_too_low_today_should_come_down()
    {
        var was = Live(Price(Cash).Sheet);
        Assert.True(Row(Cash.Replace("2000", "1000"), was, Car with { Vin = "1M8GDM9A1KP042788" }).TakeDown);
        Assert.False(Row(Cash.Replace("2000", "20000"), was).TakeDown);
        Assert.True(Row(Cash, was, Car with { Msrp = 0 }).TakeDown);
    }

    [Fact]
    public void One_vin_on_two_lots_is_held_and_cannot_be_approved()
    {
        var r = Row(Cash, LiveOffer.Nothing, null, null, Car with { DealerId = "D2", Stock = "Z9" });
        Assert.Contains(r.Holds, h => h.Code == HoldCode.TwoDealers && !h.CanApprove && h.Why.Contains("Two"));
        Assert.Equal(RowState.Ready, Row(Cash, LiveOffer.Nothing, null, null, Car with { DealerId = "D2", Stock = "Z9", Gone = true }).State);
    }

    [Fact]
    public void A_sold_vehicle_that_is_still_shown_must_be_removed()
    {
        Assert.Equal(RowState.Gone, Row(Cash, Live(Price(Cash).Sheet), Car with { Gone = true }).State);
        Assert.Empty(Planner.Build(Parse(Cash), Day, [West], [Car with { Gone = true }], _ => LiveOffer.Nothing, _ => null));
    }

    // ---- files a reader pastes ----

    [Fact]
    public void Bulletin_errors_name_the_line_and_the_problem()
    {
        var (b, errors) = BulletinFile.Parse(Head +
            "A,customer cash,lots,,,Tarn,2026,all,West,2026-12-01,2027-01-04,,\n" +
            "B,special apr,1.9,,,Tarn,2026,all,West,2026-12-01,2027-01-04,,\n" +
            "C,free lunch,1,,,Tarn,2026,all,West,2026-12-01,2027-01-04,,\n" +
            "D,customer cash,1,,,Tarn,2026,all,West,2027-01-04,2026-12-01,,\n" +
            "E,customer cash,1,,,Tarn,2026,all,West,2026-12-01,2027-01-04,,Q\n");
        Assert.Null(b);
        Assert.Equal([6, 7, 8, 9, 10], errors.Select(e => e.Line));
        Assert.Contains("lots", errors[0].Message);
        Assert.Contains("Q", errors[4].Message);
    }

    [Theory]
    [InlineData("")]
    [InlineData("hello")]
    [InlineData("floor,92\nstandard apr,7.49\nfinance term,60\nlease term,36\n")]
    public void Text_that_is_no_bulletin_is_refused(string text) => Assert.NotEmpty(BulletinFile.Parse(text).Errors);

    [Fact]
    public void A_setting_that_is_listed_twice_is_refused() =>
        Assert.Contains(BulletinFile.Parse("floor,92\n" + Head + Cash).Errors, e => e.Line == 2 && e.Message.Contains("twice"));

    [Fact]
    public void Too_many_programs_that_exclude_each_other_are_refused()
    {
        var many = string.Concat(Enumerable.Range(1, 20).Select(i =>
            $"P{i},customer cash,{i},,,Tarn,2026,all,all,2026-12-01,2027-01-04,,{(i > 1 ? "P1" : "")}\n"));
        Assert.NotEmpty(BulletinFile.Parse(Head + many).Errors);
    }

    [Fact]
    public void Inventory_reads_quoted_money_and_refuses_a_repeated_stock_number()
    {
        const string head = "stock,vin,year,model,trim,msrp,price\n";
        var (ok, none) = InventoryFile.Parse("D1", head + "S1,1m8gdm9axkp042788,2026,Tarn,Trail,\"$40,000\",38500\n");
        Assert.Empty(none);
        Assert.Equal(Car, ok.Single());
        var twice = InventoryFile.Parse("D1", head + "S1,1M8GDM9AXKP042788,2026,Tarn,Trail,40000,38500\nS1,1M8GDM9AXKP042788,2026,Tarn,Trail,40000,38500\n");
        Assert.Equal(3, twice.Errors.Single().Line);
    }

    [Fact]
    public void Three_hundred_dealers_reprice_in_seconds()
    {
        var b = Parse(Cash + Stackable + Apr + LeaseRate);
        var dealers = Enumerable.Range(0, 300).Select(i => new Dealer($"D{i}", $"Dealer {i}", "X", "West")).ToList();
        var cars = dealers.SelectMany(d => Enumerable.Range(0, 200).Select(n => Car with { DealerId = d.Id, Stock = $"{n}", Vin = $"{d.Id}-{n}" })).ToList();
        var clock = System.Diagnostics.Stopwatch.StartNew();
        Assert.Equal(60_000, Planner.Build(b, Day, dealers, cars, _ => LiveOffer.Nothing, _ => null).Count);
        Assert.InRange(clock.Elapsed.TotalSeconds, 0, 15);
    }
}
