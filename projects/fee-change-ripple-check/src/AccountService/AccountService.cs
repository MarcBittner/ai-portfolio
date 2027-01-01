using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.AccountService;

public sealed record Holder(int Id, DateOnly Born, bool Student);

/// <summary>Owns the tables, opens accounts, serves them to the branch screen and approves fee changes.</summary>
public sealed class Accounts : IBankProgram
{
    public const string Schema = """
        CREATE TABLE customer(id int PRIMARY KEY, born date NOT NULL, is_student boolean NOT NULL);
        CREATE TABLE account(account_no varchar(10) PRIMARY KEY, balance_cents int NOT NULL);
        CREATE TABLE account_holder(account_no varchar(10) NOT NULL REFERENCES account, customer_id int NOT NULL REFERENCES customer);
        CREATE TABLE fee_reason(code varchar(4) PRIMARY KEY, label text NOT NULL);
        CREATE TABLE fee_charge(account_no varchar(10) NOT NULL REFERENCES account, fee_date date NOT NULL,
            reason varchar(4) NOT NULL REFERENCES fee_reason, amount_cents int NOT NULL);
        CREATE TABLE fee_change(id serial PRIMARY KEY, new_fee_cents int NOT NULL, requested_by text NOT NULL,
            approved_by text, approved_at timestamptz);
        CREATE TABLE fee_schedule(fee_cents int NOT NULL, change_id int REFERENCES fee_change);
        CREATE VIEW account_fee_v AS
            SELECT a.account_no, a.balance_cents, c.born, c.is_student
            FROM account a JOIN account_holder h ON h.account_no = a.account_no
            JOIN customer c ON c.id = h.customer_id;
        INSERT INTO fee_schedule VALUES (1200, NULL);
        """;

    /// <summary>Audit point A-14, held by the database itself: a direct insert is refused too.</summary>
    public const string TwoPeopleRule = """
        ALTER TABLE fee_change ADD CONSTRAINT two_people CHECK (approved_by IS NULL OR approved_by <> requested_by);
        CREATE FUNCTION fee_needs_approval() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM fee_change c WHERE c.id = NEW.change_id AND c.new_fee_cents = NEW.fee_cents
                           AND c.approved_by IS NOT NULL AND c.approved_by <> c.requested_by) THEN
                RAISE EXCEPTION 'the fee changes only through a request approved by a second person';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER fee_needs_approval BEFORE INSERT OR UPDATE ON fee_schedule
            FOR EACH ROW EXECUTE FUNCTION fee_needs_approval();
        """;

    public static async Task<int> AskFeeChange(NpgsqlConnection db, int newFeeCents, string user) =>
        (await db.Query("INSERT INTO fee_change(new_fee_cents, requested_by) VALUES ($1, $2) RETURNING id",
            r => r.GetInt32(0), newFeeCents, user)).Single();

    public static async Task Approve(NpgsqlConnection db, ApprovalRule rule, int change, string user)
    {
        var (requested, cents) = (await db.Query("SELECT requested_by, new_fee_cents FROM fee_change WHERE id = $1",
            r => (r.GetString(0), r.GetInt32(1)), change)).Single();
        if (rule.TwoPeople && requested == user)
            throw new InvalidOperationException("the person who asked for a fee change cannot approve it");
        await db.Run("UPDATE fee_change SET approved_by = $2, approved_at = now() WHERE id = $1", change, user);
        await db.Run("UPDATE fee_schedule SET fee_cents = $2, change_id = $1", change, cents);
    }

    private const string AccountRead = "SELECT account_no, reason, amount_cents FROM fee_charge";

    public string Key => "accounts";
    public string Name => "Account service";
    public string Job => "Keeps the accounts and approves fee changes";
    public IReadOnlyList<string> Reads(Release release) => [AccountRead];

    public static async Task Create(NpgsqlConnection db)
    {
        await db.Run(Schema);
        foreach (var (code, label) in ReasonCodes.Current.Labels)
            await db.Run("INSERT INTO fee_reason VALUES ($1, $2)", code, label);
    }

    public static async Task Open(NpgsqlConnection db, AccountNumber numbers, string number, int balanceCents, IEnumerable<Holder> holders)
    {
        if (number.Length > numbers.Digits || !number.All(char.IsAsciiDigit))
            throw new InvalidOperationException($"account numbers have {numbers.Digits} digits");
        await db.Run("INSERT INTO account(account_no, balance_cents) VALUES ($1, $2)", number, balanceCents);
        foreach (var h in holders)
        {
            await db.Run("INSERT INTO customer VALUES ($1, $2, $3)", h.Id, h.Born, h.Student);
            await db.Run("INSERT INTO account_holder VALUES ($1, $2)", number, h.Id);
        }
    }

    public static async Task<AccountView> Get(NpgsqlConnection db, string number) =>
        (await db.Query($"{AccountRead} WHERE account_no = $1",
            r => new AccountView(r.GetString(0), r.GetString(1), r.GetInt32(2)), number)).Single();
}
