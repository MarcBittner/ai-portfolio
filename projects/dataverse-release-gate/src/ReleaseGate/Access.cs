namespace ReleaseGate;

public record Unit(string Name, string? Parent);
public record User(string Name, string Unit, string Role);
public record Record(string Table, string Name, string Owner);
public record Decision(string Record, string Owner, string Unit, bool Allowed, string Why);

public static class Access
{
    public static readonly string[] Actions = ["Read", "Write", "Delete"];

    public static readonly Unit[] Units =
    [
        new("Company", null), new("Americas", "Company"), new("Americas Service", "Americas"), new("Europe", "Company")
    ];

    public static readonly User[] Users =
    [
        new("Field technician", "Americas Service", "Field Technician"),
        new("Service manager, Americas", "Americas", "Service Manager"),
        new("Seller, Europe", "Europe", "Seller"),
        new("Support lead", "Company", "Support Lead")
    ];

    public static readonly Record[] Records =
    [
        new("workorder", "Pump seal replacement", "Field technician"),
        new("workorder", "Compressor inspection", "Service manager, Americas"),
        new("workorder", "Line 2 motor fault", "Support lead"),
        new("opportunity", "Conveyor retrofit, Europe", "Seller, Europe"),
        new("opportunity", "Spare parts contract, Americas", "Service manager, Americas"),
        new("incident", "Warranty claim, gearbox", "Field technician"),
        new("incident", "Late shipment complaint", "Seller, Europe"),
        new("quote", "Quote for 12 valve kits", "Seller, Europe")
    ];

    public static bool Within(string unit, string ancestor)
    {
        for (var u = Units.FirstOrDefault(x => x.Name == unit); u is not null; u = Units.FirstOrDefault(x => x.Name == u.Parent))
            if (u.Name == ancestor) return true;
        return false;
    }

    public static Decision[] Check(Release release, string userName, string table, string action)
    {
        var user = Users.First(u => u.Name == userName);
        var depth = release.Roles.FirstOrDefault(r => r.Name == user.Role)?
            .Privileges.FirstOrDefault(p => p.Table == table && p.Action == action)?.Depth ?? "None";
        return [.. Records.Where(r => r.Table == table).Select(r =>
        {
            var unit = Users.First(u => u.Name == r.Owner).Unit;
            var (ok, why) = depth switch
            {
                "User" => (r.Owner == user.Name, r.Owner == user.Name ? "User depth: owns the record" : "User depth: owned by someone else"),
                "BusinessUnit" => (unit == user.Unit, unit == user.Unit ? "Business unit depth: same unit" : "Business unit depth: record is in another unit"),
                "ParentChild" => (Within(unit, user.Unit), Within(unit, user.Unit) ? "Parent and child depth: unit is at or below the user's" : "Parent and child depth: unit is outside the user's branch"),
                "Organization" => (true, "Organization depth: every record"),
                _ => (false, $"Role {user.Role} has no {action} privilege on {table}")
            };
            return new Decision(r.Name, r.Owner, unit, ok, why);
        })];
    }
}
