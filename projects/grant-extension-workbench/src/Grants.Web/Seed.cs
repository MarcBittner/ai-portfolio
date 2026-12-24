using Grants.Plugins;
using Microsoft.Xrm.Sdk;

namespace Grants.Web;

public static class Seed
{
    public static readonly Guid Broadband = Guid.Parse("22222222-0000-0000-0000-000000000001");
    public static readonly Guid Facade = Guid.Parse("22222222-0000-0000-0000-000000000002");
    public static readonly Guid Maple = App(1), Cedar = App(2), Harbor = App(3), Pine = App(4), Quarry = App(5);

    private static Guid App(int n) => Guid.Parse($"33333333-0000-0000-0000-00000000000{n}");

    public static Platform New(DateTime today)
    {
        var p = new Platform(today);
        Opportunity(p, Broadband, "Rural Broadband Planning Grant", 250_000, 100_000, today.AddDays(30));
        Opportunity(p, Facade, "Main Street Facade Grant", 120_000, 25_000, today.AddDays(-10));
        var casey = Platform.Users[0];
        var morgan = Platform.Users[1];
        var south = Platform.Users[2];
        Application(p, Maple, "Maple Township", "00-1000001", 90_000, casey);
        Application(p, Cedar, "Cedar Valley Library District", "00-1000002", 95_000, casey);
        Application(p, Harbor, "Harbor Food Cooperative", "00-1000003", 80_000, casey);
        Application(p, Pine, "Pine Ridge Arts Trust", "00-1000004", 40_000, morgan);
        Application(p, Quarry, "Quarry Hill Water District", "00-1000005", 60_000, south);
        return p;
    }

    private static void Opportunity(Platform p, Guid id, string name, decimal budget, decimal ceiling, DateTime closes) =>
        p.Seed(new Entity(Tables.Opportunity, id)
        {
            ["grt_name"] = name,
            ["grt_budget"] = new Money(budget),
            ["grt_ceiling"] = new Money(ceiling),
            ["grt_closeson"] = closes,
        });

    private static void Application(Platform p, Guid id, string name, string tax, decimal amount, User by) =>
        p.Seed(new Entity(Tables.Application, id)
        {
            ["grt_name"] = name,
            ["grt_taxid"] = tax,
            ["grt_opportunityid"] = new EntityReference(Tables.Opportunity, Broadband),
            ["grt_requestedamount"] = new Money(amount),
            ["grt_matchamount"] = new Money(amount * 0.25m),
            ["statuscode"] = new OptionSetValue(Status.UnderReview),
            ["createdby"] = new EntityReference("systemuser", by.Id),
            ["grt_unit"] = by.Unit,
        });
}
