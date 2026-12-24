using Grants.Plugins;
using Microsoft.Xrm.Sdk;

namespace Grants.Web;

public sealed record Check(string Name, bool Passed, string Observed);

/// <summary>Plug-in scenarios, each on a fresh store. The page runs them and so does xUnit.</summary>
public static class Checks
{
    private static User Casey => Platform.Users[0];
    private static User Morgan => Platform.Users[1];
    private static User Sam => Platform.Users[2];

    public static List<Check> Run(DateTime today)
    {
        var results = new List<Check>();
        void Case(string name, Func<Platform, (bool, string)> body)
        {
            var (ok, seen) = body(Seed.New(today));
            results.Add(new(name, ok, seen));
        }

        Case("A manager awards an application and four payments are scheduled", p =>
        {
            var o = p.ApproveAward(Morgan, Seed.Maple);
            var paid = p.Table(Tables.Disbursement).Sum(d => d.GetAttributeValue<Money>("grt_amount").Value);
            return (o.Ok && p.Table(Tables.Disbursement).Count() == 4 && paid == 90_000, o.Message);
        });
        Case("Sending the same approval twice creates one award", p =>
        {
            p.ApproveAward(Morgan, Seed.Maple);
            var o = p.ApproveAward(Morgan, Seed.Maple);
            return (o.Ok && p.Table(Tables.Award).Count() == 1, o.Message);
        });
        Case("An award above the remaining budget is refused and nothing is written", p =>
        {
            p.ApproveAward(Morgan, Seed.Maple);
            p.ApproveAward(Morgan, Seed.Cedar);
            var o = p.ApproveAward(Morgan, Seed.Harbor);
            return (!o.Ok && p.Table(Tables.Award).Count() == 2 && StatusOf(p, Seed.Harbor) == Status.UnderReview, o.Message);
        });
        Case("A caseworker cannot approve", p => Refused(p.ApproveAward(Casey, Seed.Maple)));
        Case("The manager who entered an application cannot approve it", p => Refused(p.ApproveAward(Morgan, Seed.Pine)));
        Case("A manager in another business unit cannot read the record", p => Refused(p.ApproveAward(Sam, Seed.Maple)));
        Case("A request above the award ceiling is not saved", p => Refused(p.Create(Casey, New(Seed.Broadband, 150_000, 40_000))));
        Case("A closed opportunity takes no applications", p => Refused(p.Create(Casey, New(Seed.Facade, 20_000, 5_000))));
        Case("Match below 20% is stopped by configuration, before any code", p =>
        {
            var o = p.Create(Casey, New(Seed.Broadband, 50_000, 1_000));
            return (!o.Ok && o.Steps.All(s => s.Kind == "configuration"), o.Message);
        });
        Case("An edit cannot raise a request past the ceiling", p =>
            Refused(p.Update(Casey, new Entity(Tables.Application, Seed.Maple) { ["grt_requestedamount"] = new Money(120_000), ["grt_matchamount"] = new Money(30_000) })));
        return results;
    }

    public static Entity New(Guid opportunity, decimal requested, decimal match, string tax = "00-9000001", string name = "Alder County Schools") =>
        new(Tables.Application)
        {
            ["grt_name"] = name,
            ["grt_taxid"] = tax,
            ["grt_opportunityid"] = new EntityReference(Tables.Opportunity, opportunity),
            ["grt_requestedamount"] = new Money(requested),
            ["grt_matchamount"] = new Money(match),
            ["statuscode"] = new OptionSetValue(Status.Draft),
        };

    private static (bool, string) Refused(Outcome o) => (!o.Ok, o.Message);

    private static int StatusOf(Platform p, Guid id) => p.Get(Tables.Application, id).GetAttributeValue<OptionSetValue>("statuscode").Value;
}
