namespace Preflight;

public enum Role { Register, Kitchen, Kiosk }

public record Device(string Id, int Store, string Name, Role Role, int OsBuild, string Edition, string AppVersion, int FreeMb);
public record Store(int Number, string Name, IReadOnlySet<string> Settings);
public record Service(string Name, string Version);
public record Need(string Service, string Minimum, Role[] Roles, string Breaks);
public record Setting(string Key, Role[] Roles, string Breaks);
public record Release(string Version, int MinBuild, int PackageMb, Need[] Needs, Setting[] Settings);
public record Ticket(string Id, int Store, string DeviceId, string Title, string[] Log);

public record State(DateOnly AsOf, Release Release, Store[] Stores, Device[] Devices, Service[] Services, Ticket[] Tickets);
