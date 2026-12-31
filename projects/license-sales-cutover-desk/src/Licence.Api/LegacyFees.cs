namespace Licence.Api;

// Stands for the old system: its answers are what customers have been charged.
public static class LegacyFees
{
    public static Charge Price(Sale s)
    {
        if (s.Veteran) return new Charge(0m, 0m);

        decimal fee;
        if (s.Product == "boat")
        {
            fee = s.BoatFeet <= 16 ? 24m : 48m;
        }
        else
        {
            var resident = s.SoldOn.DayNumber - s.ResidentSince.DayNumber >= 180;
            fee = s.Product == "fishing" ? (resident ? 29m : 74m) : (resident ? 38m : 190m);

            var age = s.SoldOn.Year - s.Born.Year;
            if (s.Born.AddYears(age) > s.SoldOn) age--;
            if (age < 16) fee = 5m;
            else if (age >= 65) fee = Math.Round(fee / 2, 2);
        }
        return new Charge(fee, s.Agent ? 1.50m : 0m);
    }
}
