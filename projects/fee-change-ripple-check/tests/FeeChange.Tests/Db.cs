using FeeChange.Desk;
using Npgsql;

namespace FeeChange.Tests;

public static class Db
{
    public static string Url => Environment.GetEnvironmentVariable("DATABASE_URL")
        ?? "postgres://app@127.0.0.1:55432/postgres";

    public static Database Open() => new(Url);
}
