using FeeChange.Contracts;
using FeeChange.Desk;
using Npgsql;

namespace FeeChange.Tests;

public sealed class AuditTests
{
    [Fact]
    public async Task The_point_is_open_without_the_rule_closed_with_it_and_open_again_when_it_is_removed()
    {
        await using var work = await Db.Open().Scratch();
        var db = work.Db;
        Assert.False((await Audit.Check(db)).Closed);
        await db.Run(AccountService.Accounts.TwoPeopleRule);
        var proof = await Audit.Check(db);
        Assert.True(proof.Closed);
        Assert.Equal(4, proof.Checks.Count(c => c.Ok));
        Assert.Equal(64, proof.Fingerprint.Length);
        await db.Run("ALTER TABLE fee_change DROP CONSTRAINT two_people");
        Assert.False((await Audit.Check(db)).Closed);
    }

    [Fact]
    public async Task A_direct_insert_by_one_person_is_refused_by_the_database()
    {
        await using var work = await Db.Open().Scratch();
        await work.Db.Run(AccountService.Accounts.TwoPeopleRule);
        var error = await Assert.ThrowsAsync<PostgresException>(() => work.Db.Run(
            "INSERT INTO fee_change(new_fee_cents, requested_by, approved_by) VALUES (0, 'you', 'you')"));
        Assert.Equal(PostgresErrorCodes.CheckViolation, error.SqlState);
    }
}
