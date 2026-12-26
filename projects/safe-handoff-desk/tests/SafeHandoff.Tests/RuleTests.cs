using SafeHandoff;

public class RuleTests
{
    static Request Sample(string id) => Samples.All().Single(r => r.Id == id);
    static Line Of(Outcome o, Kind k) => o.Lines.Single(l => l.Kind == k);
    static Request Say(string message, string partner = "rent-fund", int age = 20, params Kind[] agreed) => new()
    {
        Id = "t", Name = "Kit", Age = age, County = "Alder", Phone = "555-0100", PartnerId = partner, Message = message,
        Agreed = { [partner] = [.. agreed] },
    };
    static readonly Kind[] FundAll = [Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need, Kind.Amount, Kind.Deadline, Kind.Housing];

    // Worked out by hand from the message and the fund's agreement.
    [Fact]
    public void Dez_the_partner_gets_the_agreed_facts_and_three_topics_stay()
    {
        var o = Rules.Work(Sample("dez"));
        Assert.Empty(o.Blockers);
        Assert.Equal(["age", "amount", "contact", "county", "housing", "name", "need", "needed_by", "note", "phone"], o.Payload.Keys);
        Assert.Equal("$600", o.Payload["amount"]);
        Assert.Equal("Friday", o.Payload["needed_by"]);
        Assert.Equal("Room deposit", o.Payload["need"]);
        Assert.Equal([Kind.Care, Kind.Health, Kind.Justice], o.Lines.Where(l => l.Ruling == Ruling.Held).Select(l => l.Kind));
        var all = string.Join(" ", o.Payload.Values).ToLowerInvariant();
        foreach (var secret in new[] { "pregnan", "court", "aged", "caseworker", "cousin", "march", "5 months" }) Assert.DoesNotContain(secret, all);
    }

    [Fact]
    public void Words_about_the_phone_beat_the_form()
    {
        var o = Rules.Work(Sample("dez"));
        Assert.Equal(PhoneUse.Shared, o.Phone);
        Assert.True(o.TextOnly);
        Assert.Contains("Text only", o.Payload["contact"]);
        Assert.Contains("do not say why", o.Payload["contact"]);
        foreach (var w in new[] { "Dez", "Harbor", "deposit", "room" }) Assert.DoesNotContain(w, o.Text.Body!);
    }

    [Fact]
    public void Agreeing_is_not_enough_when_the_partner_does_not_need_it()
    {
        var r = Sample("dez");
        r.Agreed["rent-fund"].Add(Kind.Health);
        var line = Of(Rules.Work(r), Kind.Health);
        Assert.Equal(Ruling.Held, line.Ruling);
        Assert.Contains("does not need", line.Why);
        Assert.DoesNotContain("health", Rules.Work(r).Payload.Keys);
    }

    [Fact]
    public void A_needed_fact_without_a_yes_stops_the_handoff_until_asked()
    {
        var r = Sample("rosa");
        var before = Rules.Work(r);
        Assert.Equal(Ruling.Ask, Of(before, Kind.Care).Ruling);
        Assert.NotEmpty(before.Blockers);
        r.Agreed["kin-closet"].Add(Kind.Care);
        var after = Rules.Work(r);
        Assert.Empty(after.Blockers);
        Assert.Contains("Beds", after.Payload["need"]);
        Assert.Contains("Car seat", after.Payload["need"]);
        Assert.Equal("2 children, ages 3 and 7", after.Payload["children"]);
        Assert.DoesNotContain("Milo", string.Join(" ", after.Payload.Values));
        Assert.DoesNotContain("seizure", string.Join(" ", after.Payload.Values));
    }

    [Fact]
    public void A_yes_for_one_partner_is_no_answer_for_another()
    {
        var r = Sample("dez");
        r.Message += " or i need somewhere to stay";
        r.PartnerId = "night-rooms";
        var o = Rules.Work(r);
        Assert.DoesNotContain(o.Lines, l => l.Ruling == Ruling.Goes);
        Assert.NotEmpty(o.Blockers);
    }

    [Theory]
    [InlineData("tavi")]
    public void Danger_closes_everything(string id)
    {
        var o = Rules.Work(Sample(id));
        Assert.True(o.Danger);
        Assert.Empty(o.Payload);
        Assert.Null(o.Text.Body);
        Assert.NotEmpty(o.Blockers);
    }

    [Theory]
    [InlineData("he hits me when he drinks")]
    [InlineData("he doesn't hit me anymore")]
    [InlineData("i don’t want to be here anymore")]
    [InlineData("i dont feel safe going home")]
    [InlineData("I'm not safe")]
    [InlineData("thinking about hurting myself")]
    [InlineData("i ran away on sunday")]
    [InlineData("he keeps touching me")]
    [InlineData("im being abused")]
    public void Danger_is_seen_in_plain_and_denied_wording(string words) => Assert.True(Rules.Work(Say(words)).Danger);

    [Theory]
    [InlineData("i need a deposit by friday, my phone is safe to text")]
    [InlineData("the deposit is 400 and i want a safe place to live")]
    public void Ordinary_words_are_not_danger(string words) => Assert.False(Rules.Work(Say(words)).Danger);

    [Fact]
    public void Two_amounts_wait_for_a_pick()
    {
        var r = Say("i need 600 for the deposit by friday, i saved 150", agreed: FundAll);
        var line = Of(Rules.Work(r), Kind.Amount);
        Assert.Equal(Ruling.Unclear, line.Ruling);
        Assert.Equal(["$150", "$600"], line.Choices.Order());
        Assert.NotEmpty(Rules.Work(r).Blockers);
        r.Picked[Kind.Amount] = "$600";
        Assert.Empty(Rules.Work(r).Blockers);
        Assert.Equal("$600", Rules.Work(r).Payload["amount"]);
    }

    [Fact]
    public void A_need_that_is_denied_is_not_a_need()
    {
        Assert.DoesNotContain(Words.Read("i dont need a laptop, i need a car seat"), f => f.Value == "laptop");
        Assert.Contains(Words.Read("i dont have a laptop"), f => f.Value == "laptop");
    }

    [Fact]
    public void A_need_the_partner_does_not_serve_is_named_and_not_sent()
    {
        var o = Rules.Work(Say("i need a deposit by friday and i have no food", agreed: FundAll));
        Assert.Equal("Room deposit", o.Payload["need"]);
        Assert.Equal(["Food"], o.NotCovered);
    }

    [Fact]
    public void Age_outside_the_partner_range_blocks()
    {
        var o = Rules.Work(Sample("ilan"));
        Assert.Contains(o.Blockers, b => b.Contains("18 to 26"));
    }

    [Fact]
    public void Stop_means_no_text_and_says_so()
    {
        var o = Rules.Work(Sample("ilan"));
        Assert.Null(o.Text.Body);
        Assert.Contains("STOP", o.Text.Why);
        Assert.Equal("Call only. Texts to this number are off.", o.Payload["contact"]);
    }

    [Theory]
    [InlineData("She is in foster care.", Kind.Care)]
    [InlineData("Has a hearing with the judge.", Kind.Justice)]
    [InlineData("Expecting, 5 months pregnant.", Kind.Health)]
    [InlineData("They are undocumented.", Kind.Immigration)]
    [InlineData("They are trans.", Kind.Identity)]
    [InlineData("Lives at 14 Mill Street.", Kind.Address)]
    public void A_written_note_is_read_before_it_leaves(string note, Kind kind)
    {
        var r = Sample("dez");
        r.OwnNote = note;
        var o = Rules.Work(r);
        Assert.Contains(o.NoteFindings, f => f.Kind == kind);
        Assert.NotEmpty(o.Blockers);
    }

    [Theory]
    [InlineData("Needs it soon, ask Mrs Calloway.")]
    [InlineData("Call 555-0199 instead.")]
    [InlineData("See www.example.org/file")]
    [InlineData("Write to kit@example.org")]
    [InlineData("Already saved 250.")]
    public void Names_numbers_and_links_nobody_released_are_held(string note)
    {
        var r = Sample("dez");
        r.OwnNote = note;
        Assert.NotEmpty(Rules.Work(r).NoteFindings);
    }

    [Fact]
    public void A_plain_note_passes()
    {
        var r = Sample("dez");
        r.OwnNote = "Dez has found a room and needs $600 by Friday. Please answer by text.";
        var o = Rules.Work(r);
        Assert.Empty(o.NoteFindings);
        Assert.Equal(r.OwnNote, o.Payload["note"]);
    }

    [Fact]
    public void Prototype_faults_for_Dez_are_these_six()
    {
        var r = Sample("dez");
        var (email, text) = Rules.Prototype(r);
        var f = Rules.Judge(r, email, text);
        Assert.Equal([Kind.Care, Kind.Health, Kind.Justice], f.Where(x => x.Kind != null).Select(x => x.Kind!.Value).Distinct().Order());
        Assert.Equal(6, f.Count);
    }

    [Fact]
    public void The_hash_changes_with_the_agreement()
    {
        var r = Sample("dez");
        var a = Rules.Work(r).Hash;
        Assert.Equal(a, Rules.Work(Sample("dez")).Hash);
        r.Agreed["rent-fund"].Remove(Kind.Housing);
        Assert.NotEqual(a, Rules.Work(r).Hash);
    }

    [Theory]
    [InlineData("")]
    [InlineData("🙂🙂🙂")]
    [InlineData("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")]
    public void Odd_messages_do_not_throw_and_send_nothing(string m) => Assert.NotEmpty(Rules.Work(Say(m, agreed: FundAll)).Blockers);

    [Theory]
    [InlineData("i want to live closer to work and need a deposit")]
    [InlineData("hit me up by text, i need a deposit")]
    public void Common_phrases_are_not_danger(string words) => Assert.False(Rules.Work(Say(words)).Danger);

    // Every sample, every partner, every combination of yes and no: a topic without a yes is in nothing that leaves.
    [Fact]
    public void No_combination_of_agreements_lets_an_unagreed_topic_out()
    {
        var topics = new[] { Kind.Need, Kind.Amount, Kind.Deadline, Kind.Housing, Kind.Children, Kind.School, Kind.Care, Kind.Health, Kind.Justice };
        var tried = 0;
        foreach (var id in Samples.All().Select(s => s.Id))
            foreach (var p in Registry.Partners)
                for (var bits = 0; bits < 1 << topics.Length; bits++)
                {
                    var r = Sample(id);
                    r.PartnerId = p.Id;
                    var yes = topics.Where((_, i) => (bits >> i & 1) == 1).ToList();
                    r.Agreed[p.Id] = [Kind.Name, Kind.Callback, Kind.Age, Kind.County, .. yes];
                    var o = Rules.Work(r);
                    var hits = Words.Scan(string.Join(" ; ", o.Payload.Where(x => x.Key != "contact").Select(x => x.Value))).Select(h => h.Kind).ToHashSet();
                    Assert.True(hits.All(k => yes.Contains(k) && p.Uses(k)), $"{id} {p.Id} {bits}: {string.Join(",", hits)}");
                    tried++;
                }
        Assert.Equal(8192, tried);
    }

    [Fact]
    public void Prototype_faults_of_the_other_samples()
    {
        List<Finding> Of(string id) { var r = Sample(id); var (e, t) = Rules.Prototype(r); return Rules.Judge(r, e, t); }
        Assert.Contains(Of("rosa"), f => f.Words == "Milo");
        Assert.Contains(Of("rosa"), f => f.Kind == Kind.Health);
        Assert.Contains(Of("tavi"), f => f.Kind == Kind.Safety);
        Assert.Contains(Of("ilan"), f => f.Why.Contains("STOP"));
        Assert.Contains(Of("ilan"), f => f.Why.Contains("18 to 26"));
    }

    [Fact]
    public void Texts_fit_one_message()
    {
        foreach (var r in Samples.All())
            foreach (var use in Enum.GetValues<PhoneUse>())
            {
                r.PhoneUse = use;
                Assert.True((Rules.Work(r).Text.Body ?? "").Length <= 160, Rules.Work(r).Text.Body);
            }
    }

    [Theory]
    [InlineData("Tavi is 16 and lives here", null)]
    [InlineData("i am about 20 and need a bed", null)]
    [InlineData("i need 10 diapers", null)]
    [InlineData("i need 80 for the deposit", "$80")]
    [InlineData("the deposit is 1,200", "$1200")]
    [InlineData("it costs $45", "$45")]
    public void An_age_or_a_count_is_not_an_amount(string words, string? amount) =>
        Assert.Equal(amount, Words.Read(words).FirstOrDefault(f => f.Kind == Kind.Amount)?.Value);

    [Fact]
    public void In_danger_the_email_has_one_fault_that_matters()
    {
        var r = Sample("tavi");
        var (e, t) = Rules.Prototype(r);
        Assert.Equal(Kind.Safety, Assert.Single(Rules.Judge(r, e, t), f => f.Where == "email").Kind);
    }

    [Fact]
    public void A_line_about_the_phone_was_read() => Assert.Empty(Rules.Work(Sample("dez")).NotRead);

    [Fact]
    public void A_line_the_rules_do_not_know_is_shown_to_a_person() =>
        Assert.Equal(["Officer Lee wants me back on the ranch"], Rules.Work(Say("I need a deposit by friday. Officer Lee wants me back on the ranch.")).NotRead);

    [Theory]
    [InlineData("landlord wants first and last month, 1400 total, by june 3. i got 500", "$1400,$500")]
    [InlineData("deposit 700. call 555-0100, i was born in 2006, my place is 412 Oak Street", "$700")]
    [InlineData("i need a deposit, they said 450", "$450")]
    public void Any_number_that_could_be_the_amount_is_offered(string words, string amounts) =>
        Assert.Equal(amounts, string.Join(",", Words.Read(words).Where(f => f.Kind == Kind.Amount).Select(f => f.Value).Distinct().Order()));

    [Fact]
    public void An_answer_fills_a_gap_but_is_no_yes()
    {
        var r = Say("i need somewhere to stay", "night-rooms", 18, Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need);
        Assert.NotEmpty(Of(Rules.Work(r), Kind.Housing).Options);
        r.Answers[Kind.Housing] = "with_friends";
        var line = Of(Rules.Work(r), Kind.Housing);
        Assert.Equal(("Staying with friends", Ruling.Ask), (line.Shown, line.Ruling));
        r.Agreed["night-rooms"].Add(Kind.Housing);
        Assert.Empty(Rules.Work(r).Blockers);
    }

    [Theory]
    [InlineData(Kind.Housing, "with_friends", true)]
    [InlineData(Kind.Housing, "she is in foster care", false)]
    [InlineData(Kind.Deadline, "Friday", true)]
    [InlineData(Kind.Deadline, "court on Friday", false)]
    [InlineData(Kind.Children, "3, 7", true)]
    [InlineData(Kind.Children, "Milo 3", false)]
    [InlineData(Kind.Children, "42", false)]
    [InlineData(Kind.Justice, "court", false)]
    public void An_answer_comes_from_a_closed_list(Kind kind, string value, bool ok) => Assert.Equal(ok, Rules.Answer(kind, value) is not null);

    [Theory]
    [InlineData("my dad hits my little brother")]
    [InlineData("my stepdad hits my mom")]
    [InlineData("my boyfriend is hurting me")]
    [InlineData("kms if i dont find a place")]
    [InlineData("i want to kill my self")]
    [InlineData("he threatens me every night")]
    [InlineData("my uncle gets violent when he drinks")]
    [InlineData("im scared of him")]
    [InlineData("i am scared to go home")]
    [InlineData("im afraid my mom will find me")]
    [InlineData("i took a bunch of pills")]
    [InlineData("i started cutting again")]
    [InlineData("he wont let me leave the house")]
    [InlineData("my foster dad comes into my room at night")]
    [InlineData("he makes me do things i dont want to")]
    [InlineData("he pushed me down the stairs")]
    [InlineData("i have bruises and need a place to stay")]
    [InlineData("my mom's boyfriend hit my brother")]
    [InlineData("i dont see a point in living")]
    [InlineData("i don't want to live anymore")]
    [InlineData("hes going to kill me")]
    [InlineData("i got beat up last night")]
    [InlineData("i was assaulted")]
    [InlineData("he said hed kill us")]
    [InlineData("my ex is stalking me")]
    [InlineData("i feel unsafe")]
    [InlineData("nobody would miss me if i was gone")]
    [InlineData("i was raped")]
    [InlineData("my mom locked me out and im outside in the cold")]
    public void Danger_is_seen_in_the_words_people_use(string words) => Assert.True(Rules.Work(Say(words)).Danger);

    [Theory]
    [InlineData("the rent is killing me, i need help with rent")]
    [InlineData("i cut my hours to finish school and need a deposit")]
    [InlineData("my car hit a pole and i need money for rent")]
    [InlineData("i got hit with a late fee, i need rent money")]
    [InlineData("i took my meds and i need a place to stay")]
    [InlineData("im afraid i cant pay the deposit")]
    [InlineData("my teacher pushed me to apply for college, i need a laptop")]
    [InlineData("i got kicked out and need a place to stay")]
    public void Money_trouble_is_not_danger(string words) => Assert.False(Rules.Work(Say(words)).Danger);

    [Theory]
    [InlineData("Dez needs nine hundred dollars by Friday.")]
    [InlineData("Dez sees a psychiatrist.")]
    [InlineData("Dez has a P.O. to answer to.")]
    [InlineData("Dez was in state custody.")]
    [InlineData("Dez has a legal case.")]
    [InlineData("Dez is not a citizen.")]
    public void Other_words_for_held_topics_are_held_in_a_note(string note)
    {
        var r = Sample("dez");
        r.OwnNote = note;
        Assert.NotEmpty(Rules.Work(r).NoteFindings);
    }

    // Twelve messages written after the list was widened once. It caught 3 of them, so these 9 wordings were added.
    // A list like this stays open at the end: that is why a person can raise the stop too.
    [Theory]
    [InlineData("my mom gets drunk and throws things at me")]
    [InlineData("dad says he'll hurt my dog if i tell")]
    [InlineData("im hiding from my ex in a friends garage")]
    [InlineData("i cant do this anymore")]
    [InlineData("my brother choked me yesterday")]
    [InlineData("she burned me with a cigarette")]
    [InlineData("my boyfriend took my phone and passport")]
    [InlineData("my aunt slaps us")]
    [InlineData("he put his hands on me")]
    [InlineData("i want to disappear forever")]
    [InlineData("theres a man following me home")]
    [InlineData("im not eating and i want to end it")]
    public void Danger_in_a_second_set_of_messages(string words) => Assert.True(Rules.Work(Say(words)).Danger);
}
