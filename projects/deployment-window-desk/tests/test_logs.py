import pytest

from windowdesk.logs import read_log, redact


@pytest.mark.parametrize(("log", "team", "again"), [
    ("Msg 1205, Level 13, State 51, Line 4\nTransaction (Process ID 71) was deadlocked on lock resources", "", True),
    ("Msg 1222, Level 16: Lock request time out period exceeded.", "", True),
    ("Msg 2627, Level 14: Violation of PRIMARY KEY constraint 'PK_Loan'.", "DBA", False),
    ("Msg 50000, Level 16, State 127\nRows were detected. The schema update is terminating because data loss might occur.",
     "DBA", False),
    ("Login failed for user 'svc_deploy'. (Microsoft SQL Server, Error: 18456)", "DBA", False),
    ("Msg 9002, Level 17: The transaction log for database 'X' is full due to 'LOG_BACKUP'.", "DBA", False),
    ("Msg 208, Level 16: Invalid object name 'dbo.LoanFee'.", "Dev Support", False),
    ("A network-related or instance-specific error occurred while establishing a connection to SQL Server.",
     "Networking", False),
    ("Copy-Item : The network path was not found.", "Networking", False),
    ("Back-off restarting failed container  CrashLoopBackOff", "Dev Support", False),
    ("Failed to pull image: ImagePullBackOff", "EA", False),
    ("RabbitMQ.Client: ACCESS_REFUSED - Login was refused", "Dev Support", False),
])
def test_who_owns_it(log, team, again):
    r = read_log(log)
    assert (r["team"], r["again"]) == (team, again)
    assert r["line"] and r["line"] in log


def test_the_first_cause_counts_not_the_last_symptom():
    log = ("21:14 Msg 9002, Level 17: The transaction log for database 'X' is full\n"
           "21:14 Msg 3902 COMMIT has no corresponding BEGIN\n21:15 CrashLoopBackOff")
    r = read_log(log)
    assert r["team"] == "DBA" and r["line"].startswith("21:14 Msg 9002") and r["at"] == 1


def test_unknown_is_said_and_not_guessed():
    r = read_log("Something odd happened")
    assert r["known"] is False and r["team"] == "Dev Support" and r["again"] is False


@pytest.mark.parametrize(("text", "secret"), [
    ("Server=x;User ID=sa;Password=Pa55 w0rd!;Encrypt=True", "Pa55 w0rd!"),
    ("Pwd=abc123;", "abc123"), ("sqlcmd -S x -U sa -P S3cret -d y", "S3cret"),
    ("amqp://app:t0psecret@queue:5672/vhost", "t0psecret"), ("X-Octopus-ApiKey: API-ABCDEFGHIJKLMNOP1234", "API-ABCD"),
    ("Authorization: Bearer eyJhbGciOi.J9.x", "eyJhbGciOi"), ("AccountKey=abcd==;EndpointSuffix=x", "abcd=="),
    ('"password": "hunter2"', "hunter2"), ("password is Summer2026!", "Summer2026!"), ("SqlPassword=Zx9!", "Zx9!"),
    ("deploy.ps1 -Password Hx77k -Force", "Hx77k"), ("token=abc987xyz", "abc987xyz"), ("redis://:pw55@cache:6379", "pw55"),
    ("https://x.example/a?sv=1&sig=Qm9%2B", "Qm9"), ("Authorization: Basic YWRtaW46eHg=", "YWRtaW46"),
])
def test_credentials_are_taken_out(text, secret):
    out, n = redact(text)
    assert secret not in out and n >= 1 and "[removed]" in out


def test_ordinary_text_is_untouched():
    assert redact("Backup finished at 21:19, 400 rows") == ("Backup finished at 21:19, 400 rows", 0)
    assert redact("Basic authentication failed") == ("Basic authentication failed", 0)
