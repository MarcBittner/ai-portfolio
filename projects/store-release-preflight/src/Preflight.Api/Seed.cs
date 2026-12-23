namespace Preflight;

public static class Seed
{
    public const string RoutingKey = "Kitchen:RoutingProfile";

    public static State Data()
    {
        Role[] ordering = [Role.Kitchen, Role.Kiosk];
        var release = new Release("5.4.0", 19041, 600,
            [
                new("order-api", "8.0", [Role.Register, Role.Kiosk], "orders cannot be placed"),
                new("kitchen-router", "3.2", ordering, "orders never reach the kitchen screen"),
                new("payment-bridge", "2.3", [Role.Register, Role.Kiosk], "card payments are declined"),
            ],
            [new(RoutingKey, [Role.Kitchen], "the kitchen screen does not start")]);

        string[] names = ["Airport", "Riverside", "Old Town", "Harbor", "Campus", "Northgate"];
        var stores = names.Select((n, i) => new Store(101 + i, n,
            new HashSet<string>(i is 3 or 5 ? [] : [RoutingKey]))).ToArray();

        var devices = new List<Device>();
        void Add(int store, string name, Role role, int build, string edition, int free = 4200, string app = "5.3.2") =>
            devices.Add(new($"{store}-{name}", store, name, role, build, edition, app, free));
        Add(101, "REG1", Role.Register, 26200, "Pro"); Add(101, "KDS1", Role.Kitchen, 19044, "LTSC"); Add(101, "KIOSK1", Role.Kiosk, 26100, "Enterprise");
        Add(102, "REG1", Role.Register, 19045, "Pro"); Add(102, "REG2", Role.Register, 19044, "LTSC", 180); Add(102, "KDS1", Role.Kitchen, 19044, "LTSC");
        Add(103, "REG1", Role.Register, 17763, "LTSC"); Add(103, "KDS1", Role.Kitchen, 19044, "LTSC"); Add(103, "KIOSK1", Role.Kiosk, 26100, "Pro");
        Add(104, "REG1", Role.Register, 26200, "Pro"); Add(104, "KDS1", Role.Kitchen, 19044, "LTSC"); Add(104, "KIOSK1", Role.Kiosk, 26100, "Enterprise", 4200, "5.4.0");
        Add(105, "REG1", Role.Register, 26100, "Enterprise"); Add(105, "KDS1", Role.Kitchen, 22631, "Pro"); Add(105, "KIOSK1", Role.Kiosk, 26200, "Pro", 420);
        Add(106, "REG1", Role.Register, 19044, "LTSC"); Add(106, "KDS1", Role.Kitchen, 19044, "LTSC", 4200, "5.4.0");

        Service[] services = [new("order-api", "8.1"), new("kitchen-router", "3.1"), new("payment-bridge", "2.3")];

        Ticket[] tickets =
        [
            new("T-311", 104, "104-KIOSK1", "Guests pay at the kiosk but the kitchen never gets the order",
                ["12:04:11 kiosk POST /orders 201", "12:04:12 kitchen-router 422 unknown field 'courseTiming'", "12:04:12 kiosk retry 3 of 3 failed"]),
            new("T-312", 102, "102-REG2", "Register 2 restarts in the middle of the lunch rush",
                ["12:31:02 OfflineCache write", "12:31:02 System.IO.IOException: There is not enough space on the disk", "12:31:03 app exit 0xE0434352"]),
            new("T-313", 106, "106-KDS1", "Kitchen screen will not open after last night's update",
                ["06:02:40 app start 5.4.0", $"06:02:41 KeyNotFoundException: '{RoutingKey}'", "06:02:41 app exit 0xE0434352"]),
        ];
        return new(new(2026, 12, 23), release, stores, [.. devices], services, tickets);
    }
}
