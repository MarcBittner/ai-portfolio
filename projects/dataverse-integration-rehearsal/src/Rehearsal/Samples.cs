namespace Rehearsal;

public sealed record Sample(string Id, string Label, Job Job, Design Draft);

public static class Samples
{
    public static readonly Sample[] All =
    [
        new("night", "Nightly sales orders",
            new Job
            {
                Name = "Nightly sales orders, ERP to Dataverse", Table = "salesorder", Changes = 180000, ChangedTwice = 9000,
                StartsAt = "22:00", DeadlineMinutes = 240, LogicMsPerRow = 350, LostReplyEvery = 2000,
                OutageAtMinute = 45, OutageMinutes = 4, EarlyRows = 60, ParentDelayMinutes = 25,
            },
            new Design { Write = Write.LookupThenWrite, Parallel = 16, Throttle = Throttle.FixedRetries, FailedRows = FailedRows.Park }),
        new("day", "Price changes through the day",
            new Job
            {
                Name = "Price changes through the day", Table = "productpricelevel", Changes = 9000, ChangedTwice = 1500,
                StartsAt = "09:00", ArriveOverMinutes = 120, DeadlineMinutes = 15, LogicMsPerRow = 120, LostReplyEvery = 400,
                OutageAtMinute = 40, OutageMinutes = 3,
            },
            new Design { Route = Route.Flow, Write = Write.LookupThenWrite, Parallel = 20 }),
        new("small", "Weekly branch list",
            new Job
            {
                Name = "Weekly branch list", Table = "account", Changes = 1200, StartsAt = "18:00", DeadlineMinutes = 60,
                LogicMsPerRow = 80, LostReplyEvery = 300,
            },
            new Design { Write = Write.UpsertMultiple, BatchSize = 100, Parallel = 8, Lanes = true, FailedRows = FailedRows.SplitAndReplay }),
    ];
}
