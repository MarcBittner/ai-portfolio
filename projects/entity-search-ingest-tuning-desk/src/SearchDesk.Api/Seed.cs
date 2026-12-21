namespace SearchDesk;

public sealed record RawRecord(string? Id, string? Name, string? Country, string? Source);

public static class Seed
{
    static readonly string[] Given = { "Mohammed", "Muhammad", "Ahmed", "Aleksandr", "Alexander", "Olga", "Yuki", "Wei", "Li", "Chen", "Maria", "José", "Jose", "Fatima", "Hassan", "Sergei", "Natalia", "Ivan", "Anna", "Carlos", "Elena", "Omar", "Dmitri", "Priya", "Ravi", "Kim", "Sofia", "Lars", "Ingrid", "Tariq" };
    static readonly string[] Middle = { "Abdul", "Karim", "Nikolaevich", "Luis", "Marie", "Jin", "Reza", "Pavel", "Isabel", "Hamid", "Andrei", "Lucia", "Tomas", "Yusuf", "Mei", "Rafael", "Ali", "Vera", "Stefan", "Nadia", "Emil", "Zara", "Bruno", "Leila", "Oleg", "Noor", "Pedro", "Hana", "Viktor", "Amal" };
    static readonly string[] Family = { "Al-Rashid", "Rashid", "Ivanov", "Petrov", "Smirnov", "Zhang", "Wang", "Nguyen", "García", "Garcia", "Hernández", "Hernandez", "Khan", "Hussein", "Müller", "Mueller", "Schmidt", "Kowalski", "Novak", "Haddad", "Sato", "Tanaka", "Park", "Silva", "Rossi", "Dubois", "Okafor", "Mensah", "Lindqvist", "Popescu" };
    static readonly string[] Countries = { "US", "RU", "CN", "MX", "DE", "EG", "IN", "BR", "FR", "NG", "JP", "KR", "PL", "SE", "RO" };
    static readonly string[] Sources = { "sanctions-list", "corporate-registry", "news-feed", "court-records" };

    public static readonly RawRecord[] Planted =
    {
        new("P-0001", "Mohammed Al-Rashid", "EG", "sanctions-list"),
        new("P-0002", "Muhammad Al Rashid", "EG", "news-feed"),
        new("P-0003", "José García Hernández", "MX", "corporate-registry"),
        new("P-0004", "Sergei Petrov Ivanov", "RU", "court-records"),
    };

    public static IEnumerable<RawRecord> Generate(int n, int seed, string prefix)
    {
        var r = new Random(seed);
        for (var i = 1; i <= n; i++)
        {
            var name = $"{Pick(r, Given)} {Pick(r, Middle)} {Pick(r, Family)}";
            yield return new RawRecord($"{prefix}{i:D5}", name, Pick(r, Countries), Pick(r, Sources));
        }
    }

    static string Pick(Random r, string[] a) => a[r.Next(a.Length)];
}
