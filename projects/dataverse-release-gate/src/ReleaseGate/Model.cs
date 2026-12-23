namespace ReleaseGate;

public record Table(string Name, string[] Columns, string? AlternateKey, string[] Sensitive, bool ColumnSecurity);
public record Step(string Name, string Value);
public record Flow(string Name, string Connection, Step[] Steps);
public record Plugin(string Name, string Table, string Message, string Mode, bool CallsExternal);
public record Privilege(string Table, string Action, string Depth);
public record Role(string Name, Privilege[] Privileges);
public record EnvVar(string Name, Dictionary<string, string> Values);
public record Integration(string Name, string UpsertTable);
public record Agent(string Name, string[] Tables, bool HumanHandoff);
public record Lookup(string Component, string Table, string Column);

public record Release(
    string Id, string Title, string Summary, string PublisherPrefix, string ExportType,
    Table[] Tables, Table[] AlreadyInTarget, Flow[] Flows, Plugin[] Plugins, Role[] Roles,
    EnvVar[] EnvironmentVariables, Integration[] Integrations, Agent[] Agents, Lookup[] Uses);

public record Finding(string Id, string Severity, string Area, string Component, string Problem, string Fix);
public record Review(string Verdict, int Blockers, int Warnings, int ChecksRun, Finding[] Findings);
