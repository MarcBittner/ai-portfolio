using System.Net;
using System.Text.Json;
using Underwriting.Api;

namespace Underwriting.Tests;

public sealed class ApiTests : IDisposable
{
    const string Reason = "Checked the supporting documents";

    readonly ApiHost host = new();
    readonly HttpClient client;

    public ApiTests() => client = host.CreateClient();

    public void Dispose() => host.Dispose();

    static SubmitRequest Preset(string id) => Presets.All.Single(p => p.Id == id).Application;

    Task<HttpResponseMessage> Post(string url, object? body = null, string? reviewer = null, string? key = null) =>
        client.Send(HttpMethod.Post, url, body, reviewer, key);

    async Task<JsonElement> Submit(SubmitRequest request, string? key = null) =>
        (await (await Post("/api/applications", request, key: key ?? Guid.NewGuid().ToString("N"))).Json(201)).GetProperty("application");

    async Task<long> Referral(string preset = "thin-file") => (await Submit(Preset(preset))).GetProperty("review").Number("id");

    async Task<JsonElement> Claim(long id, string who) => await (await Post($"/api/reviews/{id}/claim", reviewer: who)).Json(200);

    Task<HttpResponseMessage> Act(long id, string who, string action, string? key = null, params string[] codes) =>
        Post($"/api/reviews/{id}/actions", new { action, reason = Reason, reasonCodes = codes }, who, key ?? Guid.NewGuid().ToString("N"));

    [Fact]
    public async Task Health_and_config_describe_the_demo()
    {
        Assert.Equal("memory", (await client.Get("/health")).Text("store"));
        var config = await client.Get("/api/config");
        Assert.True(config.GetProperty("demo").GetBoolean());
        Assert.Equal(300, config.Number("leaseSeconds"));
        Assert.Equal(["alex", "blair", "casey"], config.Strings("reviewers"));
        Assert.Equal(ReasonCodes.All.Count, config.GetProperty("reasonCodes").GetArrayLength());
        var presets = config.GetProperty("presets").EnumerateArray().ToList();
        Assert.Equal(["clean", "thin-file", "high-dti", "bureau-outage", "identity-mismatch"], presets.Select(p => p.Text("id")));
        Assert.All(presets, p =>
        {
            var a = p.GetProperty("application");
            Assert.StartsWith("900-00-000", a.Text("ssn"));
            Assert.Equal((1_800_000L, 60L, 2_200_000L, 700_000L),
                (a.Number("loanAmountCents"), a.Number("termMonths"), a.Number("collateralValueCents"), a.Number("statedMonthlyIncomeCents")));
        });
    }

    [Fact]
    public async Task Rules_show_the_version_in_effect()
    {
        var rules = await client.Get("/api/rules");
        Assert.Equal(2, rules.GetProperty("current").Number("version"));
        Assert.Equal("AtLeast", rules.GetProperty("current").GetProperty("rules")[0].Text("direction"));
        Assert.Equal([1L, 2L], rules.GetProperty("versions").EnumerateArray().Select(v => v.Number("version")));
    }

    [Theory]
    [InlineData("clean", "Approve", null)]
    [InlineData("thin-file", "Refer", "PolicyReferral")]
    [InlineData("high-dti", "Decline", null)]
    [InlineData("bureau-outage", "Refer", "PullFailure")]
    [InlineData("identity-mismatch", "Refer", "DataConflict")]
    public async Task Each_preset_reaches_its_documented_outcome_and_replays(string preset, string outcome, string? exception)
    {
        var application = await Submit(Preset(preset));
        var result = application.GetProperty("decision").GetProperty("result");
        Assert.Equal(outcome, result.Text("outcome"));
        Assert.Equal(exception, result.Text("exception"));
        Assert.Equal(outcome == "Refer" ? null : outcome, application.Text("finalOutcome"));
        Assert.Equal(preset == "high-dti" ? ["DEBT_TO_INCOME"] : [], result.Strings("adverseActionReasons"));

        var review = application.GetProperty("review");
        if (exception is null) Assert.Equal(JsonValueKind.Null, review.ValueKind);
        else Assert.Equal((exception, "Open", false, false), (review.Text("kind"), review.Text("status"), review.GetProperty("claimed").GetBoolean(), review.GetProperty("overdue").GetBoolean()));

        var replay = await (await Post($"/api/applications/{application.Number("id")}/replay")).Json(200);
        Assert.True(replay.GetProperty("matches").GetBoolean());
        Assert.Equal(2, replay.Number("ruleSetVersion"));
        Assert.Equal(outcome, replay.GetProperty("replayed").Text("outcome"));
        Assert.Equal(outcome, replay.GetProperty("recorded").Text("outcome"));
    }

    [Fact]
    public async Task A_referral_names_its_rules_and_missing_sources_and_has_an_sla()
    {
        var review = (await Submit(Preset("bureau-outage"))).GetProperty("review");
        Assert.Contains("unavailable:credit-bureau", review.Strings("reasons"));
        Assert.Contains("CREDIT_SCORE", review.Strings("reasons"));
        Assert.Equal(Samples.Now.AddHours(4), review.GetProperty("slaDueAt").GetDateTimeOffset());
        Assert.False(review.GetProperty("requiresSecondReviewer").GetBoolean());
        Assert.False(review.TryGetProperty("lastActionKey", out _));

        host.Clock.Advance(TimeSpan.FromHours(5));
        Assert.True((await client.Get("/api/reviews"))[0].GetProperty("overdue").GetBoolean());
    }

    [Fact]
    public async Task Detail_list_and_audit_show_the_application_without_the_ssn()
    {
        var id = (await Submit(Preset("clean"))).Number("id");
        await Submit(Preset("thin-file"));

        var detail = await client.Get($"/api/applications/{id}");
        Assert.Equal("0001", detail.Text("ssnLast4"));
        Assert.DoesNotContain("900-00-0001", detail.GetRawText());
        Assert.DoesNotContain("900000001", detail.GetRawText());
        Assert.Equal(1_800_000, detail.GetProperty("loan").Number("loanAmountCents"));
        Assert.Equal(3, detail.GetProperty("decision").GetProperty("pulls").GetArrayLength());
        Assert.Equal(["submitted", "decided"], detail.GetProperty("audit").EnumerateArray().Select(e => e.Text("action")));

        var list = await client.Get("/api/applications");
        Assert.Equal([2L, 1L], list.EnumerateArray().Select(a => a.Number("id")));
        Assert.Equal("Approve", list[1].Text("finalOutcome"));
        Assert.Equal(5, (await client.Get("/api/audit")).GetArrayLength());
        Assert.Equal(2, (await client.Get($"/api/audit?applicationId={id}")).GetArrayLength());
    }

    [Theory]
    [InlineData("/api/applications/99")]
    [InlineData("/api/nothing-here")]
    public async Task Unknown_things_are_404(string url) => Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync(url)).StatusCode);

    [Fact]
    public async Task Writes_to_unknown_ids_are_404()
    {
        Assert.Equal(HttpStatusCode.NotFound, (await Post("/api/applications/99/replay")).StatusCode);
        await Post("/api/applications/99/override", new { reason = Reason }, "alex").Fails(404, "not_found");
        await Post("/api/reviews/99/claim", reviewer: "alex").Fails(404, "not_found");
        await Act(99, "alex", "Approve").Fails(404, "not_found");
    }

    [Fact]
    public async Task A_repeat_returns_the_first_decision_without_pulling_again()
    {
        var first = await Submit(Preset("clean"), "same-key-1");
        var repeat = await (await Post("/api/applications", Preset("clean"), key: "same-key-1")).Json(200);
        // The same SSN without dashes and a padded name are the same submission.
        var reformatted = Preset("clean") with { Ssn = "900000001", ApplicantName = "  Jordan Sample " };
        await (await Post("/api/applications", reformatted, key: "same-key-1")).Json(200);

        Assert.True(repeat.GetProperty("duplicate").GetBoolean());
        Assert.Equal(first.Number("id"), repeat.GetProperty("application").Number("id"));
        Assert.Equal(1, host.Providers.Pulls);

        await Post("/api/applications", Preset("clean") with { LoanAmountCents = 1_900_000 }, key: "same-key-1").Fails(409, "idempotency_key_reuse");
        await Post("/api/applications", Preset("clean") with { Ssn = "900-00-0002" }, key: "same-key-1").Fails(409, "idempotency_key_reuse");
    }

    [Theory]
    [InlineData(null)]
    [InlineData("short")]
    [InlineData("has spaces in it")]
    public async Task A_bad_idempotency_key_is_400(string? key) =>
        Assert.Equal(HttpStatusCode.BadRequest, (await Post("/api/applications", Preset("clean"), key: key)).StatusCode);

    public static TheoryData<SubmitRequest> InvalidSubmissions()
    {
        var ok = Preset("clean");
        return new()
        {
            ok with { ApplicantName = null }, ok with { ApplicantName = " a " }, ok with { ApplicantName = new string('a', 101) },
            ok with { ApplicantName = "Line\nBreak" }, ok with { ApplicantName = "Bidi‮Override" }, ok with { ApplicantName = "Pat 900-00-0001" },
            ok with { Ssn = null }, ok with { Ssn = "90000000" }, ok with { Ssn = "900-000001" }, ok with { Ssn = "123-45-6789" },
            ok with { LoanAmountCents = 0 }, ok with { LoanAmountCents = 100_000_001 },
            ok with { TermMonths = 0 }, ok with { TermMonths = 601 },
            ok with { CollateralValueCents = -1 }, ok with { CollateralValueCents = long.MaxValue },
            ok with { StatedMonthlyIncomeCents = 0 }, ok with { StatedMonthlyIncomeCents = long.MaxValue },
        };
    }

    [Theory]
    [MemberData(nameof(InvalidSubmissions), DisableDiscoveryEnumeration = true)]
    public async Task Invalid_submissions_are_400_problems_and_pull_nothing(SubmitRequest request)
    {
        var problem = await (await Post("/api/applications", request, key: "valid-key-1")).Json(400);
        Assert.False(string.IsNullOrEmpty(problem.Text("detail")));
        Assert.Equal(0, host.Providers.Pulls);
    }

    [Theory]
    [InlineData("{not json")]
    [InlineData("""{"loanAmountCents":"lots"}""")]
    public async Task Malformed_json_is_400_without_internals(string json)
    {
        var response = await client.PostAsync("/api/applications", new StringContent(json, System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.DoesNotContain("Exception", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task An_oversize_body_is_413()
    {
        var response = await Post("/api/applications", Preset("clean") with { ApplicantName = new string('a', 20_000) }, key: "valid-key-1");
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, response.StatusCode);
    }

    [Fact]
    public async Task Claim_act_and_repeat()
    {
        var id = await Referral();
        var claimed = await Claim(id, "alex");
        Assert.Equal(("alex", true), (claimed.Text("claimedBy"), claimed.GetProperty("claimed").GetBoolean()));
        await Post($"/api/reviews/{id}/claim", reviewer: "blair").Fails(409, "claimed");
        await Act(id, "blair", "Approve").Fails(409, "not_claimed");

        var done = await (await Act(id, "alex", "Approve", "action-key-1")).Json(200);
        Assert.Equal(("Approved", "alex"), (done.Text("status"), done.Text("resolvedBy")));
        var rows = (await client.Get("/api/audit")).GetArrayLength();
        var again = await (await Act(id, "alex", "Approve", "action-key-1")).Json(200);
        Assert.Equal(done.Number("version"), again.Number("version"));
        Assert.Equal(rows, (await client.Get("/api/audit")).GetArrayLength());

        await Act(id, "alex", "Approve", "action-key-2").Fails(409, "already_resolved");
        await Post($"/api/reviews/{id}/claim", reviewer: "blair").Fails(409, "already_resolved");
        var application = await client.Get($"/api/applications/{done.Number("applicationId")}");
        Assert.Equal("Approve", application.Text("finalOutcome"));
        Assert.Equal(["submitted", "decided", "routed", "claimed", "approved"], application.GetProperty("audit").EnumerateArray().Select(e => e.Text("action")));
    }

    [Fact]
    public async Task An_expired_lease_cannot_act_and_another_reviewer_can_take_the_case()
    {
        var id = await Referral();
        await Claim(id, "alex");
        host.Clock.Advance(TimeSpan.FromSeconds(301));
        await Act(id, "alex", "Approve").Fails(409, "not_claimed");
        Assert.Equal("blair", (await Claim(id, "blair")).Text("claimedBy"));
    }

    [Fact]
    public async Task Request_info_then_decline_with_reason_codes()
    {
        var id = await Referral();
        await Claim(id, "alex");
        var waiting = await (await Act(id, "alex", "RequestInfo")).Json(200);
        Assert.Equal("InfoRequested", waiting.Text("status"));

        await Claim(id, "blair");
        await Act(id, "blair", "Decline").Fails(400, "invalid_reason_codes");
        await Act(id, "blair", "Decline", codes: "NOT_A_CODE").Fails(400, "invalid_reason_codes");
        await Post($"/api/reviews/{id}/actions", new { action = "Decline", reason = Reason, reasonCodes = new string?[] { null } }, "blair", "action-key-9")
            .Fails(400, "invalid_reason_codes");
        await Act(id, "blair", "Approve", codes: "THIN_FILE").Fails(400, "invalid_reason_codes");

        var declined = await (await Act(id, "blair", "Decline", codes: "THIN_FILE")).Json(200);
        Assert.Equal("Declined", declined.Text("status"));
        Assert.Equal(["THIN_FILE"], declined.Strings("reasonCodes"));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("too short")]
    [InlineData("The SSN is 900-00-0002, verified")]
    [InlineData("The SSN is 900000002, verified")]
    [InlineData("Spoke with riley example by phone")]
    [InlineData("A reason with a \u0007 bell in it")]
    public async Task A_reason_must_be_present_bounded_and_free_of_personal_data(string? reason)
    {
        var id = await Referral();
        await Claim(id, "alex");
        await Post($"/api/reviews/{id}/actions", new { action = "Approve", reason }, "alex", "action-key-1").Fails(400, "invalid_reason");
        await Post($"/api/reviews/{id}/actions", new { action = "Approve", reason = new string('x', 501) }, "alex", "action-key-2").Fails(400, "invalid_reason");
    }

    [Theory]
    [InlineData("""{"reason":"Checked the supporting documents"}""")]
    [InlineData("""{"action":"Escalate","reason":"Checked the supporting documents"}""")]
    [InlineData("""{"action":0,"reason":"Checked the supporting documents"}""")]
    public async Task A_missing_or_unknown_action_never_approves(string json)
    {
        var id = await Referral();
        await Claim(id, "alex");
        using var request = new HttpRequestMessage(HttpMethod.Post, $"/api/reviews/{id}/actions")
        {
            Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json"),
        };
        request.Headers.Add("X-Reviewer", "alex");
        request.Headers.Add("Idempotency-Key", "action-key-1");
        Assert.Equal(HttpStatusCode.BadRequest, (await client.SendAsync(request)).StatusCode);
        Assert.Equal("Open", (await client.Get("/api/reviews"))[0].Text("status"));
    }

    [Fact]
    public async Task An_action_needs_an_idempotency_key()
    {
        var id = await Referral();
        var response = await Post($"/api/reviews/{id}/actions", new { action = "Approve", reason = Reason }, "alex");
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Theory]
    [InlineData("/api/reviews/claim-next")]
    [InlineData("/api/reviews/1/claim")]
    [InlineData("/api/reviews/1/actions")]
    [InlineData("/api/applications/1/override")]
    public async Task Reviewer_writes_need_a_known_reviewer(string url)
    {
        await Post(url, new { reason = Reason }).Fails(401, "unknown_reviewer");
        await Post(url, new { reason = Reason }, "mallory").Fails(401, "unknown_reviewer");
        await Post(url, new { reason = Reason }, "Alex").Fails(401, "unknown_reviewer");
    }

    [Fact]
    public async Task Claim_next_hands_out_the_most_urgent_case_then_nothing()
    {
        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/reviews/claim-next", reviewer: "alex")).StatusCode);
        var slow = await Referral("thin-file");
        var urgent = await Referral("bureau-outage");
        var first = await (await Post("/api/reviews/claim-next", reviewer: "alex")).Json(200);
        var second = await (await Post("/api/reviews/claim-next", reviewer: "blair")).Json(200);
        Assert.Equal((urgent, slow), (first.Number("id"), second.Number("id")));
        Assert.Equal("Avery Placeholder", first.Text("applicantName"));
        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/reviews/claim-next", reviewer: "casey")).StatusCode);
    }

    [Fact]
    public async Task Approving_past_a_failed_rule_takes_two_reviewers()
    {
        // Bureau down and collateral far too small: referred for the missing data, but a rule has already failed.
        var application = await Submit(Preset("bureau-outage") with { CollateralValueCents = 1_000_000 });
        var review = application.GetProperty("review");
        Assert.True(review.GetProperty("requiresSecondReviewer").GetBoolean());
        var id = review.Number("id");

        await Claim(id, "alex");
        var first = await (await Act(id, "alex", "Approve")).Json(200);
        Assert.Equal(("AwaitingSecondReview", "alex"), (first.Text("status"), first.Text("firstReviewer")));
        await Post($"/api/reviews/{id}/claim", reviewer: "alex").Fails(409, "four_eyes");
        await Act(id, "alex", "Approve").Fails(409, "four_eyes");
        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/reviews/claim-next", reviewer: "alex")).StatusCode);

        await Claim(id, "blair");
        var second = await (await Act(id, "blair", "Approve")).Json(200);
        Assert.Equal(("Approved", "blair"), (second.Text("status"), second.Text("resolvedBy")));
        var actions = (await client.Get($"/api/audit?applicationId={application.Number("id")}")).EnumerateArray().Select(e => e.Text("action")).ToList();
        Assert.Contains("second_review_required", actions);
        Assert.Equal("approved", actions[0]);
    }

    [Fact]
    public async Task Overriding_a_decline_takes_a_second_reviewer()
    {
        var declined = (await Submit(Preset("high-dti"))).Number("id");
        var url = $"/api/applications/{declined}/override";
        await Post(url, new { reason = "no" }, "alex").Fails(400, "invalid_reason");

        var opened = await (await Post(url, new { reason = Reason }, "alex")).Json(201);
        Assert.Equal(("DeclineOverride", "AwaitingSecondReview", "alex"), (opened.Text("kind"), opened.Text("status"), opened.Text("firstReviewer")));
        await Post(url, new { reason = Reason }, "blair").Fails(409, "override_exists");
        var pending = await client.Get($"/api/applications/{declined}");
        Assert.Equal(JsonValueKind.Null, pending.GetProperty("finalOutcome").ValueKind);

        var id = opened.Number("id");
        await Post($"/api/reviews/{id}/claim", reviewer: "alex").Fails(409, "four_eyes");
        await Claim(id, "blair");
        await (await Act(id, "blair", "Approve")).Json(200);
        var final = await client.Get($"/api/applications/{declined}");
        Assert.Equal("Approve", final.Text("finalOutcome"));
        Assert.Equal("Decline", final.GetProperty("decision").GetProperty("result").Text("outcome"));

        var approved = (await Submit(Preset("clean"))).Number("id");
        await Post($"/api/applications/{approved}/override", new { reason = Reason }, "alex").Fails(409, "not_declined");
    }

    [Fact]
    public async Task Provider_switches_change_decisions_and_reset_clears_everything()
    {
        Assert.Equal(3, (await client.Get("/api/demo/providers")).GetArrayLength());
        var updated = await (await Post("/api/demo/providers/credit-bureau", new { outage = true })).Json(200);
        Assert.True(updated.GetProperty("outage").GetBoolean());
        Assert.Equal("Refer", (await Submit(Preset("clean"))).GetProperty("decision").GetProperty("result").Text("outcome"));

        Assert.Equal(HttpStatusCode.NotFound, (await Post("/api/demo/providers/nope", new { outage = true })).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await Post("/api/demo/providers/income", new { failNext = 21 })).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await Post("/api/demo/providers/income", new { latencyMs = -1 })).StatusCode);

        Assert.Equal(HttpStatusCode.OK, (await Post("/api/demo/reset")).StatusCode);
        Assert.Equal(0, (await client.Get("/api/applications")).GetArrayLength());
        Assert.False((await client.Get("/api/demo/providers"))[0].GetProperty("outage").GetBoolean());
    }

    [Theory]
    [InlineData("/health")]
    [InlineData("/api/applications")]
    [InlineData("/api/applications/99")]
    public async Task Responses_carry_security_headers(string url)
    {
        using var https = host.CreateClient(new() { BaseAddress = new Uri("https://localhost") });
        var response = await https.GetAsync(url);
        string Header(string name) => string.Join(",", response.Headers.GetValues(name));
        Assert.Equal("nosniff", Header("X-Content-Type-Options"));
        Assert.Equal("DENY", Header("X-Frame-Options"));
        Assert.Equal("no-referrer", Header("Referrer-Policy"));
        Assert.Contains("default-src 'self'", Header("Content-Security-Policy"));
        Assert.Contains("camera=()", Header("Permissions-Policy"));
        Assert.Contains("max-age", Header("Strict-Transport-Security"));
        if (url.StartsWith("/api")) Assert.Equal("no-store", Header("Cache-Control"));
    }

    [Fact]
    public async Task Nothing_personal_is_ever_logged()
    {
        var request = Preset("thin-file") with { ApplicantName = "Zebulon Quixote", Ssn = "987-65-4321", StatedMonthlyIncomeCents = 1_234_567 };
        var application = await Submit(request, "log-test-key");
        await Post("/api/applications", request, key: "log-test-key");
        await Post("/api/applications", request with { TermMonths = 12 }, key: "log-test-key");
        await Post("/api/applications", request with { TermMonths = 0 }, key: "log-test-key");
        await client.PostAsync("/api/applications", new StringContent("""{"ssn":"987-65-4321","applicantName":"Zebulon Quixote",""", System.Text.Encoding.UTF8, "application/json"));
        var id = application.GetProperty("review").Number("id");
        await Claim(id, "alex");
        await Post($"/api/reviews/{id}/actions", new { action = "Approve", reason = "Zebulon Quixote sent 987-65-4321" }, "alex", "action-key-1");
        await (await Act(id, "alex", "Approve")).Json(200);

        var logs = host.Logs.Text;
        Assert.Contains("decided Refer", logs);
        foreach (var secret in new[] { "Zebulon", "Quixote", "987-65-4321", "987654321", "1234567" })
            Assert.DoesNotContain(secret, logs, StringComparison.OrdinalIgnoreCase);
        var audit = (await client.Get("/api/audit")).GetRawText();
        Assert.DoesNotContain("Zebulon", audit);
        Assert.DoesNotContain("987-65-4321", audit);
    }
}
