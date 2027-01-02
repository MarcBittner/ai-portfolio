namespace LineStop;

public static class Sql
{
    public static string Read(string name)
    {
        using var stream = typeof(Sql).Assembly.GetManifestResourceStream($"{name}.sql")
            ?? throw new InvalidOperationException($"no SQL file {name}");
        return new StreamReader(stream).ReadToEnd();
    }
}
