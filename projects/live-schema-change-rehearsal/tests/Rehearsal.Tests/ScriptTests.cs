using Rehearsal.Api;

namespace Rehearsal.Tests;

public class ScriptTests
{
    [Fact]
    public void Semicolons_inside_quotes_comments_and_dollar_bodies_do_not_split()
    {
        var parts = SqlScript.Split("""
            -- a; b
            INSERT INTO t VALUES ('x;y', E'it\'s;', "c;d"); /* ; /* nested; */ */
            DO $body$ BEGIN PERFORM ';'; END $body$;
            UPDATE t SET a = 1
            """);
        Assert.Equal(3, parts.Count);
        Assert.StartsWith("INSERT", parts[0].Sql);
        Assert.Equal("a; b", parts[0].Comment);
        Assert.StartsWith("DO $body$", parts[1].Sql);
    }

    [Fact]
    public void Transactions_and_phases_are_read_from_the_script()
    {
        var steps = SqlScript.Migration("""
            SET lock_timeout = '1s';
            START TRANSACTION; ALTER TABLE a ADD x int; ALTER TABLE a ADD y int; COMMIT;
            -- phase: after rollout
            ALTER TABLE a DROP COLUMN z;
            """);
        Assert.Equal([1, 2, 2, 3], steps.Select(s => s.Unit));
        Assert.Equal([false, true, true, false], steps.Select(s => s.InTransaction));
        Assert.Equal([false, false, false, true], steps.Select(s => s.AfterRollout));
    }

    [Theory]
    [InlineData("COPY t TO PROGRAM 'id';", "COPY")]
    [InlineData("CREATE EXTENSION dblink;", "CREATE EXTENSION")]
    [InlineData("SET ROLE postgres;", "SET")]
    [InlineData("SELECT 1;", "SELECT")]
    [InlineData("BEGIN; ALTER TABLE a ADD x int;", "COMMIT")]
    [InlineData("COMMIT;", "COMMIT")]
    [InlineData("ALTER TABLE a ADD x text DEFAULT 'oops;", "quote")]
    [InlineData("  -- nothing", "no statement")]
    public void Input_that_cannot_be_rehearsed_is_refused_by_name(string sql, string named) =>
        Assert.Contains(named, Assert.Throws<InputException>(() => SqlScript.Migration(sql)).Message);

    [Fact]
    public void Queries_need_a_name_each()
    {
        var q = SqlScript.Queries("-- Open\nSELECT 1;\n-- Save\nUPDATE t SET a = 1;", "old");
        Assert.Equal([("Open", true), ("Save", false)], q.Select(x => (x.Name, x.IsRead)));
        Assert.Throws<InputException>(() => SqlScript.Queries("SELECT 1;", "old"));
        Assert.Throws<InputException>(() => SqlScript.Queries("-- A\nSELECT 1;\n-- A\nSELECT 2;", "old"));
        Assert.Throws<InputException>(() => SqlScript.Queries("-- A\nDROP TABLE t;", "old"));
    }
}
