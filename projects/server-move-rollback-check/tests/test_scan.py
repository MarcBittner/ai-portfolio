"""What the files of an old server give away."""

import pytest

from movecheck.errors import InputError
from movecheck.scan import Ref, find_refs, mask, read_connections, read_hosts, read_scripts, read_tasks, read_webconfig


def refs(text):
    return {(r.host, r.port) for r in find_refs(text)}


@pytest.mark.parametrize("text, expected", [
    (r"robocopy D:\Out \\files02.corp.example\ledger a.csv", {("files02.corp.example", 445)}),
    ("https://user:pw@rates.corp.example/v2", {("rates.corp.example", 443)}),
    ("http://10.20.4.44:8090/render", {("10.20.4.44", 8090)}),
    ("net.tcp://billing:809/svc", {("billing", 809)}),
    ("Data Source=tcp:sql01,1500;Initial Catalog=X;Password=a", {("sql01", 1500)}),
    ("Server=sql01;Database=X", {("sql01", 1433)}),
    (r"Server=sql01\CLAIMS;Database=X", {("sql01", None)}),
    (r"Server=sql01\CLAIMS,1444;Database=X", {("sql01", 1444)}),
    (r"Data Source=.\SQLEXPRESS;Initial Catalog=X", {("localhost", None)}),
    ("sqlcmd -S sql01 -E -i x.sql", {("sql01", 1433)}),
    ("bcp db.t out f -T -S sql01,1455", {("sql01", 1455)}),
    ("Send-MailMessage -SmtpServer mail.corp.example -From a@b.example", {("mail.corp.example", 25)}),
    ("Send-MailMessage -SmtpServer mail -Port 587", {("mail", 587)}),
    ("cache01:6379,password=x", {("cache01", 6379)}),
    (r"C:\Jobs\x.ps1 \\?\C:\long", set()),
    ("System.Web, Version=4.0.0.0, Culture=neutral", set()),
])
def test_places_named_in_one_line(text, expected):
    assert refs(text) == expected


def test_passwords_are_masked():
    assert mask("Server=a;User ID=sa;Password=s3cret;Database=x") == "Server=a;User ID=sa;Password=***;Database=x"
    assert mask("https://bob:s3cret@x.example/") == "https://***@x.example/"
    assert "s3cret" not in mask("sqlcmd -S a -U sa -P s3cret")
    assert "s3cret" not in mask('<add key="ApiKey" value="s3cret" />')


def test_connections_are_split_into_calls_out_and_calls_in():
    text = """
  TCP    0.0.0.0:443     0.0.0.0:0          LISTENING    4
  TCP    10.0.0.1:443    10.0.0.9:51544     ESTABLISHED  4
  TCP    10.0.0.1:49733  10.0.0.2:1433      ESTABLISHED  5120
  TCP    10.0.0.1:49734  10.0.0.2:1433      TIME_WAIT    0
  TCP    10.0.0.1:49735  10.0.0.3:1433      SYN_SENT     5
  TCP    [fd00::1]:49736 [fd00::2%12]:443   ESTABLISHED  5
  TCP    127.0.0.1:1     127.0.0.1:2        ESTABLISHED  5
"""
    found = read_connections(text)
    assert {(str(a), p) for (a, p) in found.outbound} == {("10.0.0.2", 1433), ("fd00::2", 443)}
    assert {(p, str(a)) for (p, a) in found.inbound} == {(443, "10.0.0.9")}


def test_listening_is_read_from_the_zero_address_so_other_languages_work():
    found = read_connections("TCP 0.0.0.0:443 0.0.0.0:0 ABHOEREN 4\nTCP 10.0.0.1:443 10.0.0.9:5000 HERGESTELLT 4")
    assert list(found.inbound) and not found.outbound


def test_hosts_keeps_the_first_answer_as_windows_does():
    assert {k: str(v[0]) for k, v in read_hosts("10.0.0.1 a B # x\n10.0.0.2 A\n").items()} == {
        "a": "10.0.0.1", "b": "10.0.0.1"}


@pytest.mark.parametrize("read, text, line", [
    (read_hosts, "10.0.0.1 a\nnonsense a", 2),
    (read_connections, "hello\nworld", None),
    (read_webconfig, "<a>\n<b></a>", 2),
    (read_webconfig, '<!DOCTYPE x [<!ENTITY a "b">]><a/>', 1),
    (read_tasks, "a,b\n1,2", 1),
])
def test_what_cannot_be_read_is_refused_with_its_line(read, text, line):
    with pytest.raises(InputError) as error:
        read(text)
    assert error.value.line == line


def test_webconfig_reads_settings_and_mail_host():
    found, encrypted = read_webconfig(
        '<configuration>\n<appSettings>\n<add key="A" value="https://x.example/" />\n</appSettings>\n'
        '<network host="mail" port="2525"/>\n<connectionStrings configProtectionProvider="Rsa"/>\n</configuration>')
    assert [(r.host, r.port, r.evidence.line) for r in found] == [("x.example", 443, 3), ("mail", 2525, 5)]
    assert encrypted == ["connectionStrings"]


def test_comments_in_scripts_do_not_count():
    scripts = read_scripts("=== C:\\Jobs\\A.cmd\nrem \\\\old\\share\n:: \\\\old2\\share\ncopy x \\\\new\\share\n")
    assert [(r.host, r.evidence.line) for r in scripts["c:\\jobs\\a.cmd"]] == [("new", 4)]


def test_ref_is_lower_case():
    assert next(iter(find_refs("https://RATES.corp.example/"))) == Ref("rates.corp.example", 443)
