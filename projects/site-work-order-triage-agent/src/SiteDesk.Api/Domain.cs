namespace SiteDesk;

public enum Status { Open, InProgress, Done }

public sealed record WorkOrder(
    string Id, string AssetId, string Zone, string Trade, int Priority,
    string Summary, DateTime DueLocal, string[] DependsOn, Status Status);

public sealed record Asset(string Id, string Name, string Zone, bool LockedOut, string? LockedBy);

public static class Seed
{
    public static readonly DateTime SiteNow = new(2026, 3, 10, 14, 0, 0);

    public static readonly Asset[] Assets =
    {
        new("A-101", "Conveyor 4 drive", "B", false, null),
        new("A-102", "Press line 2 hydraulic pump", "B", true, "j.okafor (LOTO tag 7731)"),
        new("A-201", "Tower crane TC-2 slew motor", "C", false, null),
        new("A-202", "Concrete pump P-1", "C", false, null),
        new("A-301", "Packaging robot cell", "A", false, null),
        new("A-302", "Boiler feed pump", "A", true, "m.ruiz (LOTO tag 7740)"),
    };

    public static readonly WorkOrder[] Orders =
    {
        new("WO-1001", "A-101", "B", "mechanical", 2, "Replace conveyor 4 drive belt", new(2026, 3, 10, 6, 0, 0), Array.Empty<string>(), Status.Open),
        new("WO-1002", "A-101", "B", "electrical", 3, "Re-terminate drive motor leads", new(2026, 3, 10, 18, 0, 0), new[] { "WO-1001" }, Status.Open),
        new("WO-1003", "A-102", "B", "mechanical", 1, "Rebuild hydraulic pump seals", new(2026, 3, 9, 16, 0, 0), Array.Empty<string>(), Status.Open),
        new("WO-1004", "A-102", "B", "controls", 2, "Recalibrate pressure transducer", new(2026, 3, 11, 10, 0, 0), new[] { "WO-1003" }, Status.Open),
        new("WO-1005", "A-201", "C", "electrical", 1, "Megger test slew motor windings", new(2026, 3, 10, 7, 30, 0), Array.Empty<string>(), Status.InProgress),
        new("WO-1006", "A-201", "C", "inspection", 2, "Crane annual inspection sign-off", new(2026, 3, 12, 12, 0, 0), new[] { "WO-1005" }, Status.Open),
        new("WO-1007", "A-202", "C", "mechanical", 3, "Grease boom hinge points", new(2026, 3, 10, 6, 0, 0), Array.Empty<string>(), Status.Open),
        new("WO-1008", "A-202", "C", "inspection", 3, "Hose wear check before pour", new(2026, 3, 10, 5, 0, 0), new[] { "WO-1007" }, Status.Open),
        new("WO-1009", "A-301", "A", "controls", 2, "Update cell PLC safety program", new(2026, 3, 13, 9, 0, 0), Array.Empty<string>(), Status.Open),
        new("WO-1010", "A-301", "A", "mechanical", 4, "Replace gripper pads", new(2026, 3, 10, 15, 0, 0), new[] { "WO-1009" }, Status.Open),
        new("WO-1011", "A-302", "A", "mechanical", 1, "Replace feed pump mechanical seal", new(2026, 3, 10, 12, 0, 0), Array.Empty<string>(), Status.Open),
        new("WO-1012", "A-302", "A", "inspection", 2, "Post-repair vibration check", new(2026, 3, 11, 8, 0, 0), new[] { "WO-1011" }, Status.Open),
    };
}
