using Microsoft.Xrm.Sdk;

namespace Grants.Plugins;

/// <summary>PostOperation on Create of grt_award: four quarterly payments that add up to the award.</summary>
public sealed class DisbursementSchedulePlugin : PluginBase
{
    public static decimal[] Split(decimal amount, int parts)
    {
        var each = Math.Floor(amount * 100m / parts) / 100m;
        var result = Enumerable.Repeat(each, parts).ToArray();
        result[^1] = amount - each * (parts - 1);
        return result;
    }

    protected override void Run(PluginScope scope)
    {
        var award = (Entity)scope.Context.InputParameters["Target"];
        var parts = Split(award.GetAttributeValue<Money>("grt_amount").Value, 4);
        for (var i = 0; i < parts.Length; i++)
        {
            scope.System.Create(new Entity(Tables.Disbursement)
            {
                ["grt_awardid"] = new EntityReference(Tables.Award, award.Id),
                ["grt_quarter"] = i + 1,
                ["grt_amount"] = new Money(parts[i]),
            });
        }
        scope.Trace.Trace("scheduled {0} payments", parts.Length);
    }
}
