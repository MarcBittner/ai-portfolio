using System.Net;
using System.Text.RegularExpressions;
using CutoverDesk.Domain;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class DeskTests
{
    [Fact]
    public void Record_keeps_the_sign_and_leading_zeros()
    {
        var v = new Voucher("V0000001", "ACME", "000000001", -7525, new(2026, 11, 9), null, "0420", "E");
        var line = FixedRecord.Write(v);
        Assert.Equal(FixedRecord.Length, line.Length);
        Assert.Contains("0000000752N", line);
        Assert.Equal(v, FixedRecord.Read(line));
    }

    [Fact]
    public void First_load_has_differences_and_the_corrected_load_has_none()
    {
        var desk = new Desk();
        var before = desk.Reconcile();
        Assert.Contains(before.Differences, d => d.Field == "amount");
        Assert.Contains(before.Differences, d => d.Field == "fund");
        Assert.Contains(before.Differences, d => d.Field == "vendor");
        Assert.Contains(before.Differences, d => d.Field == "paid date");
        Assert.Contains(before.Differences, d => d.Field == "whole row");
        desk.Reload();
        var after = desk.Reconcile();
        Assert.Empty(after.Differences);
        Assert.Equal((after.Db2Count, after.Db2Cents), (after.SqlCount, after.SqlCents));
    }

    [Fact]
    public void Converter_rewrites_db2_and_leaves_string_literals_alone()
    {
        var r = Db2Converter.Convert("SELECT A || 'x||y' FROM T ORDER BY A FETCH FIRST 5 ROWS ONLY WITH UR;");
        Assert.Equal("SELECT TOP (5) A + 'x||y' FROM T ORDER BY A;", r.Sql);
        Assert.Single(r.NeedsPerson);
        Assert.Equal("SELECT DATEDIFF(day, S, COALESCE(P, CAST(SYSDATETIME() AS date))) FROM T;",
            Db2Converter.Convert("SELECT DAYS(VALUE(P, CURRENT DATE)) - DAYS(S) FROM T").Sql);
    }

    [Fact]
    public void Connection_string_never_carries_credentials()
    {
        var r = Db2Converter.ConnectionString(Desk.Db2Connection);
        Assert.Equal("Server=tcp:sqlprod.agency.example,1433;Database=APVOUCH;Integrated Security=True;Encrypt=True;", r.Sql);
    }

    [Fact]
    public void Web_form_writes_the_same_record_as_the_captured_mainframe_entries() =>
        Assert.All(new Desk().ParallelRun(), r => Assert.Equal(r.Mainframe, r.Web));

    [Fact]
    public void Entry_is_validated_and_the_enterer_cannot_approve()
    {
        var desk = new Desk();
        Assert.NotEmpty(desk.Enter(new VoucherInput { Vendor = "x", Tin = "1", Amount = "1.005" }, Desk.Users[0]).Errors);
        var input = new VoucherInput { Vendor = "New Vendor", Tin = "000999999", Amount = "10.00", ServiceDate = "2026-11-01", Fund = "0100" };
        var mine = desk.Enter(input, Desk.Users[1]).Voucher!;
        Assert.NotEmpty(desk.Enter(input, Desk.Users[0]).Errors);
        Assert.NotNull(desk.Approve(mine.Number, Desk.Users[0]));
        Assert.NotNull(desk.Approve(mine.Number, Desk.Users[1]));
        input.Amount = "11.00";
        var theirs = desk.Enter(input, Desk.Users[0]).Voucher!;
        Assert.Null(desk.Approve(theirs.Number, Desk.Users[1]));
    }

    [Fact]
    public async Task Pages_render_and_the_form_posts_with_its_token()
    {
        using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();
        foreach (var path in new[] { "/health", "/", "/data", "/sql", "/form", "/audit" })
            Assert.Equal(HttpStatusCode.OK, (await client.GetAsync(path)).StatusCode);
        var token = Regex.Match(await client.GetStringAsync("/form"), "name=\"__RequestVerificationToken\" type=\"hidden\" value=\"([^\"]+)\"").Groups[1].Value;
        var saved = await client.PostAsync("/form", new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["__RequestVerificationToken"] = token, ["Vendor"] = "Test Vendor", ["Tin"] = "000123123",
            ["Amount"] = "5.00", ["ServiceDate"] = "2026-11-02", ["Fund"] = "0100",
        }));
        Assert.Contains("waiting for a supervisor", await saved.Content.ReadAsStringAsync());
        var refused = await client.PostAsync("/reset", new FormUrlEncodedContent([]));
        Assert.Equal(HttpStatusCode.BadRequest, refused.StatusCode);
    }
}
