namespace Licence.Api;

// The replacement. Each switch turns one porting mistake off.
public static class NewFees
{
    public static Charge Price(Sale s, Fixes fixes)
    {
        var agentFee = s.Agent ? 1.50m : 0m;
        if (s.Veteran) return new Charge(0m, fixes.Waived ? 0m : agentFee);

        decimal fee;
        if (s.Product == "boat")
        {
            var small = fixes.Length ? s.BoatFeet <= 16 : s.BoatFeet < 16;
            fee = small ? 24m : 48m;
        }
        else
        {
            var days = s.SoldOn.DayNumber - s.ResidentSince.DayNumber;
            var resident = fixes.Residency ? days >= 180 : days > 180;
            fee = s.Product == "fishing" ? (resident ? 29m : 74m) : (resident ? 38m : 190m);

            var on = fixes.Age ? s.SoldOn : Sales.SeasonStart;
            var age = on.Year - s.Born.Year;
            if (s.Born.AddYears(age) > on) age--;
            if (age < 16) fee = 5m;
            else if (age >= 65) fee = Math.Round(fee / 2, 2);
        }
        return new Charge(fee, agentFee);
    }
}
