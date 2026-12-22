namespace ParityDesk.Api;

public record SqlScript(string File, string Kind, string What, string Text);

public static class SqlScripts
{
    public static readonly SqlScript[] All =
    {
        Load("01_tables.sql", "Tables", "Claims, rule values, expected outcomes and parity results, with keys, checks and a filtered index on mismatches."),
        Load("02_functions.sql", "Function", "dbo.fn_ClaimOutcome: rules R1 to R3 as one inline table-valued function, so it runs set-based."),
        Load("03_procedures.sql", "Stored procedures", "dbo.usp_RefreshExpectedOutcomes, and dbo.usp_RunParity, which takes the web API's JSON and records every claim that pays differently."),
        Load("04_job.sql", "Agent job", "A nightly SQL Server Agent job that refreshes the expected outcomes."),
    };

    static SqlScript Load(string file, string kind, string what)
    {
        var asm = typeof(SqlScripts).Assembly;
        using var stream = asm.GetManifestResourceStream("sql/" + file)!;
        using var reader = new StreamReader(stream);
        return new SqlScript(file, kind, what, reader.ReadToEnd());
    }
}
