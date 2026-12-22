namespace CutoverDesk.Api;

public record Client(string Id, string Name, string AgencyId);

public record User(string Id, string Name, string AgencyId, string LegacyRole, bool Mfa, string[] ClientIds, string[] ContractAgencyIds);

public record Mapping(Dictionary<string, string> RoleMap, bool CarryContracts);

public record Agency(string Id, string Name, string Kind);

public static class Actions
{
    public const string ViewSchedule = "view_visit_schedule";
    public const string ClockVisit = "clock_visit";
    public const string EditVisit = "edit_visit_record";
    public const string ExportPhi = "export_health_records";

    public static readonly Dictionary<string, string> All = new()
    {
        [ViewSchedule] = "See a client's visit schedule",
        [ClockVisit] = "Clock in and out of a visit",
        [EditVisit] = "Correct a visit record",
        [ExportPhi] = "Export a client's health records",
    };
}

public static class Seed
{
    public static readonly Agency[] Agencies =
    [
        new("maple", "Maple Home Care", "Home care agency"),
        new("harbor", "Harbor Aide Services", "Home care agency"),
        new("cedar", "Cedar Family Care", "Home care agency"),
        new("prairie", "Prairie Health Plan", "Managed care payer"),
    ];

    public static readonly Client[] Clients =
    [
        new("c1", "R. Alvarez", "maple"), new("c2", "D. Osei", "maple"),
        new("c3", "M. Kowalski", "harbor"), new("c4", "T. Nguyen", "harbor"),
        new("c5", "J. Whitfield", "cedar"), new("c6", "S. Haddad", "cedar"),
    ];

    public static readonly User[] Users =
    [
        new("u1", "Ana (caregiver)", "maple", "AIDE", false, ["c1"], []),
        new("u2", "Ben (agency administrator)", "maple", "ADMIN", true, [], []),
        new("u3", "Carla (client's daughter)", "maple", "FAMILY", false, ["c2"], []),
        new("u4", "Dev (caregiver)", "harbor", "AIDE", false, ["c3"], []),
        new("u5", "Elena (scheduler)", "harbor", "SCHED", true, [], []),
        new("u6", "Farid (agency administrator)", "harbor", "ADMIN", true, [], []),
        new("u7", "Gina (caregiver)", "cedar", "AIDE", false, ["c5"], []),
        new("u8", "Hal (care coordinator)", "cedar", "COORD", true, [], []),
        new("u9", "Ines (payer auditor)", "prairie", "AUDITOR", true, [], ["maple"]),
    ];

    public static Dictionary<string, Mapping> Mappings() => new()
    {
        ["maple"] = new(new() { ["AIDE"] = "caregiver", ["ADMIN"] = "agency_admin", ["FAMILY"] = "family_delegate" }, true),
        ["harbor"] = new(new() { ["AIDE"] = "caregiver", ["ADMIN"] = "agency_admin" }, true),
        ["cedar"] = new(new() { ["AIDE"] = "caregiver", ["COORD"] = "agency_admin" }, true),
        ["prairie"] = new(new() { ["AUDITOR"] = "payer_auditor" }, false),
    };
}
