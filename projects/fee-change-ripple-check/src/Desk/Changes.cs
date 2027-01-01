using FeeChange.AccountService;
using FeeChange.Contracts;

namespace FeeChange.Desk;

public sealed record Change(string Key, string Title, string Request, Release FirstWritten, Release Corrected)
{
    public string CorrectedNote { get; init; } = "";

    public Release For(string draft) => draft == "corrected" ? Corrected : FirstWritten;
}

public static class Changes
{
    private static readonly Release Base = Release.Current with
    {
        Approval = new ApprovalRule(true),
        Migration = Accounts.TwoPeopleRule,
    };

    private static Release Student(string code, string migration, bool included = true) => Base with
    {
        Rule = FeeRule.Current with { StudentAge = 25, StudentCode = code, StudentAgeIncluded = included },
        Reasons = code == "YTH" ? ReasonCodes.Current : ReasonCodes.Current.With(code, "Waived: student"),
        Migration = Base.Migration + migration,
    };

    private const string LongFirst = """
        DROP VIEW account_fee_v;
        ALTER TABLE account ALTER COLUMN account_no TYPE varchar(12);
        ALTER TABLE account_holder ALTER COLUMN account_no TYPE varchar(12);
        ALTER TABLE fee_charge ALTER COLUMN account_no TYPE varchar(12);
        CREATE VIEW account_fee_v AS
            SELECT a.account_no, a.balance_cents, c.born, c.is_student
            FROM account a JOIN account_holder h ON h.account_no = a.account_no
            JOIN customer c ON c.id = h.customer_id;
        """;

    private const string LongExpand = """
        ALTER TABLE account ADD COLUMN account_no_long varchar(12);
        UPDATE account SET account_no_long = lpad(account_no, 12, '0');
        CREATE FUNCTION fill_long_number() RETURNS trigger LANGUAGE plpgsql AS
            $$ BEGIN NEW.account_no_long := lpad(NEW.account_no, 12, '0'); RETURN NEW; END $$;
        CREATE TRIGGER fill_long_number BEFORE INSERT ON account FOR EACH ROW EXECUTE FUNCTION fill_long_number();
        """;

    public static readonly IReadOnlyList<Change> All =
    [
        new("reason", "Student waiver up to 25, new reason code",
            "Waive the monthly fee for students up to age 25, and record it under its own reason code.",
            Student("STUDENT", """
                ALTER TABLE fee_reason ALTER COLUMN code TYPE varchar(7);
                ALTER TABLE fee_charge ALTER COLUMN reason TYPE varchar(7);
                INSERT INTO fee_reason VALUES ('STUDENT', 'Waived: student');
                """),
            Student("STU", "INSERT INTO fee_reason VALUES ('STU', 'Waived: student');") with
            {
                Loader = LoaderSpec.Current with { Codes = [.. LoaderSpec.Current.Codes, "STU"] },
            }),
        new("age", "Only the age limit, reusing a code",
            "Waive the monthly fee for students up to age 25, using the reason code the youth waiver already has.",
            Student("YTH", "", included: false),
            Student("YTH", "")),
        new("number", "Account numbers go from 10 to 12 digits",
            "Open new accounts with 12-digit account numbers.",
            Base with { Numbers = new AccountNumber(12), Migration = Base.Migration + LongFirst },
            Base with
            {
                Layout = LedgerLayout.Current.Append("account_long", 12),
                Loader = LoaderSpec.Current with { LineLengths = [34, 46] },
                Migration = Base.Migration + LongExpand,
            })
        {
            CorrectedNote = "This release is the first of three steps: add the long number, move the readers, remove the old one. "
                + "12-digit numbers are not issued until the last step.",
        },
    ];

    public static Change? Find(string? key) => All.FirstOrDefault(c => c.Key == key);
}
