namespace Planner.Domain;

public record Engineer(int Id, string Name, string Stream);
public record VelocitySample(string Stream, int Sprint, double Points, int Engineers);
public record RoadmapItem(int Id, string Name, string Customer, int TargetSprint, bool Promised, Dictionary<string, int> Points);
public record Hire(int Id, string Stream, int StartSprint);
public record Transfer(int EngineerId, string ToStream);
public record Plan(List<int> Order, List<int> Deferred, List<Hire> Hires, List<Transfer> Transfers);
public record Change(string Type, int? ItemId = null, string? Stream = null, int? Sprint = null, int? EngineerId = null, int? HireId = null);
public record Inputs(List<Engineer> Engineers, List<VelocitySample> Velocity, List<RoadmapItem> Items);

public record ItemForecast(int ItemId, string Status, int? TypicalSprint, int? SlowSprint, string? HeldUpBy);
public record StreamLoad(string Stream, double Velocity, double SlowVelocity, int Demand, double Capacity, int ShortBy, int? ShortAtSprint);
public record Forecast(List<ItemForecast> Items, List<StreamLoad> Streams, int OnTrack, int AtRisk, int Misses, int PromisedLate);
