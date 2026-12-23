namespace Planner.Api;

public enum Plan { Fers, Csrs }
public enum ServiceKind { Civilian, Temporary, Military }
public enum Survivor { None, Partial, Full }

public record ServicePeriod(DateOnly Start, DateOnly? End, ServiceKind Kind, bool DepositPaid, string Office);
public record Salary(DateOnly Effective, decimal Annual);
public record Employee(string Id, string Title, Plan Plan, DateOnly BirthDate, int SickLeaveHours,
    decimal SocialSecurityAt62, IReadOnlyList<ServicePeriod> Service, IReadOnlyList<Salary> Salaries);
