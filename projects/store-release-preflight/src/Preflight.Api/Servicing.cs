namespace Preflight;

public record OsInfo(string Name, DateOnly? Ends);

public static class Servicing
{
    // End of servicing dates from the Microsoft Lifecycle pages; ESU enrolment is not tracked.
    public static OsInfo Lookup(int build, string edition) => (build, edition) switch
    {
        (17763, "LTSC") => new("Windows 10 LTSC 2019", new(2029, 1, 9)),
        (19044, "LTSC") => new("Windows 10 IoT LTSC 2021", new(2032, 1, 13)),
        (19045, _) => new("Windows 10 22H2", new(2025, 10, 14)),
        (22631, "Pro") => new("Windows 11 23H2 Pro", new(2025, 11, 11)),
        (26100, "Pro") => new("Windows 11 24H2 Pro", new(2026, 10, 13)),
        (26100, "Enterprise") => new("Windows 11 24H2 Enterprise", new(2027, 10, 12)),
        (26200, "Pro") => new("Windows 11 25H2 Pro", new(2027, 10, 12)),
        _ => new($"Unknown build {build} {edition}", null),
    };
}
