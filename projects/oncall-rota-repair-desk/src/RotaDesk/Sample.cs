namespace RotaDesk;

/// <summary>An invented support team in its first quarter, with a rota typed by hand in a spreadsheet.</summary>
public static class Sample
{
    const string Claims = "Claims Intake", Orders = "Order Hub", Dealer = "Dealer Portal", Field = "Field Inspections", Permits = "Permit Tracker";

    static Engineer Employee(string name, string zone, string[] fixes, string[] learning, double support, double project, double before) => new()
    {
        Name = name, Zone = zone, CanFix = [.. fixes], Learning = [.. learning], SupportHours = support, ProjectHours = project, LoadBefore = before,
        StandbyPerWeek = 400, HourlyRate = 75, HoursLimit = 160, MaxWeeks = 2, MaxNightWeeks = 1,
    };

    static Engineer Contractor(string name, string zone, string[] fixes, string[] learning, double limit, double support, double project, double before, double standby, double rate, int weeks = 2) => new()
    {
        Name = name, Employment = "contractor", Zone = zone, CanFix = [.. fixes], Learning = [.. learning], SupportHours = support, ProjectHours = project, LoadBefore = before,
        StandbyPerWeek = standby, HourlyRate = rate, HoursLimit = limit, MaxWeeks = weeks, MaxNightWeeks = 0, Window = "06:00-22:00",
    };

    public static Plan Plan() => new()
    {
        Start = new(2027, 3, 1), Weeks = 4, Budget = 8500,
        Apps =
        [
            new() { Name = Claims, Client = "Northgate Mutual", Stack = "ASP.NET Core, Azure SQL", ResponseMinutes = 15, DayCalls = 1, NightCalls = 0.5, HoursPerCall = 2 },
            new() { Name = Orders, Client = "Alder Foods", Stack = "Azure Functions, Service Bus", ResponseMinutes = 15, DayCalls = 1.5, NightCalls = 1, HoursPerCall = 1.5 },
            new() { Name = Dealer, Client = "Castlebar Motors", Stack = "ASP.NET Core, Entra ID", ResponseMinutes = 60, DayCalls = 1, NightCalls = 0.5, HoursPerCall = 2 },
            new() { Name = Field, Client = "Ridgeway Utilities", Stack = "Power Platform", ResponseMinutes = 60, DayCalls = 0.5, NightCalls = 0.5, HoursPerCall = 1.5 },
            new() { Name = Permits, Client = "Town of Eastmere", Stack = "SharePoint Online", ResponseMinutes = 0, DayCalls = 0.5, NightCalls = 0, HoursPerCall = 1 },
        ],
        Team =
        [
            Employee("Dana Whitlock", "America/Toronto", [Claims, Orders, Dealer], [Field], 110, 0, 46),
            Employee("Marcus Oyelaran", "America/Chicago", [Claims, Orders, Field], [Dealer], 120, 20, 38),
            Employee("Sofia Marchetti", "America/Toronto", [Claims, Orders, Permits], [Dealer], 100, 40, 18),
            Employee("Elise Tran", "America/Los_Angeles", [Orders, Dealer, Field], [Claims], 110, 30, 14),
            Contractor("Owen Pryce", "America/New_York", [Dealer, Field, Permits], [Orders], 120, 90, 20, 12, 350, 95, 1),
            Contractor("Ananya Rao", "Asia/Kolkata", [Claims, Orders, Dealer], [Field], 160, 130, 10, 40, 200, 45),
            Contractor("Rohan Iyer", "Asia/Kolkata", [Claims, Orders, Field], [Dealer], 160, 140, 0, 34, 200, 45),
            Contractor("Meera Nair", "Asia/Kolkata", [Dealer, Field, Orders], [Claims], 160, 100, 59, 16, 200, 40),
            Contractor("Farhan Qureshi", "Asia/Kolkata", [Dealer, Field], [Orders], 160, 120, 20, 20, 200, 40),
        ],
        Rota =
        [
            new(new("Dana Whitlock", "Marcus Oyelaran"), new("Ananya Rao", "Farhan Qureshi")),
            new(new("Elise Tran", "Sofia Marchetti"), new("Rohan Iyer", "Meera Nair")),
            new(new("Dana Whitlock", "Marcus Oyelaran"), new("Ananya Rao", "Farhan Qureshi")),
            new(new("Elise Tran", "Owen Pryce"), new("Rohan Iyer", "Meera Nair")),
        ],
    };
}
