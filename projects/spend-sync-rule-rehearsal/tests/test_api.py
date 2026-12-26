import asyncio

import pytest
from fastapi.testclient import TestClient

from spendsync import files
from spendsync.main import BIG_BODY, TooBig, create_app
from spendsync.sample import sample
from spendsync.suggest import suggest

RIGHT = {"double": "matched", "team": "hr_on_date", "key": "source", "cancelled": "reverse", "later_trips": "prepaid", "equipment": "limit"}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "none"))


@pytest.fixture
def book(client):
    return client.get("/api/sample").json()


def right(book):
    return book | {"draft": RIGHT | {"merchants": book["live"]["merchants"] | {"Tracewise": "6110", "Lumen Courses": "6410"}}}


def test_nothing_is_posted_while_a_rule_is_wrong(client, book):
    answer = client.post("/api/post", json={"book": book})
    assert answer.status_code == 409
    only_key_missing = right(book)
    only_key_missing["draft"]["key"] = "none"
    assert client.post("/api/post", json={"book": only_key_missing}).status_code == 409


def test_a_batch_that_broke_off_is_sent_again_and_nothing_lands_twice(client, book):
    b = right(book)
    first = client.post("/api/post", json={"book": b, "drop": True}).json()
    assert first["dropped"] and (first["sent"], first["left"]) == (10, 10)
    second = client.post("/api/post", json={"book": b | {"ledger": first["ledger"]}, "before": b["ledger"]}).json()
    assert (second["skipped"], second["sent"]) == (first["sent"], first["left"])
    whole = client.post("/api/post", json={"book": b}).json()
    assert sorted(map(str, second["ledger"])) == sorted(map(str, whole["ledger"]))
    done = client.post("/api/rehearse", json=b | {"ledger": second["ledger"]}).json()
    assert done["now"]["breaks"] == [] and done["trial"]["entries"] == []


def test_a_broken_book_gets_a_sentence(client, book):
    book["cards"][0]["person"] = "E-999"
    answer = client.post("/api/rehearse", json=book)
    assert (answer.status_code, answer.json()["problems"]) == (422, ["C-2009: E-999 is not in the HR export"])
    assert client.post("/api/rehearse", content=b"{").status_code == 422
    assert client.post("/api/rehearse", content=b" " * 4_100_000).status_code == 413


def test_big_months_go_through_one_at_a_time():
    inside, most = 0, 0

    async def inner(scope, receive, send):
        nonlocal inside, most
        inside += 1
        most = max(most, inside)
        await asyncio.sleep(0.01)
        inside -= 1

    async def ask(app, size):
        async def receive():
            return {"type": "http.request", "body": b" " * size}
        await app({"type": "http", "method": "POST"}, receive, None)

    async def six(size):
        app = TooBig(inner)
        await asyncio.gather(*(ask(app, size) for _ in range(6)))

    asyncio.run(six(BIG_BODY))
    assert most == 1
    asyncio.run(six(100))
    assert most == 6


class TestFiles:
    def test_what_is_written_reads_back(self):
        b = sample()
        assert files.read(files.write(b), b).ledger == b.ledger
        assert files.read(files.write(b), b).cards == b.cards

    def test_reading_files_keeps_the_draft_rules(self):
        b = sample()
        assert files.read(files.write(b), b).draft == b.draft

    def test_without_a_ledger_the_live_rules_write_one(self):
        b = sample()
        got = files.read(files.write(b) | {"ledger": ""}, b)
        assert len(got.ledger) == len(b.cards) + len(b.bookings)

    def test_spreadsheet_cells_us_dates_and_brackets(self):
        text = {"people": "person\tstart\tteam\nA\t1/2/2026\tSales", "cards": 'id\tdate\tperson\tmerchant\tkind\tamount\tteam\nX\t12/31/2026\tA\tShop\tOffice\t($1,234.50)\tSales'}
        got = files.read(text, sample())
        assert (got.cards[0].amount, got.cards[0].date.isoformat(), got.cards[0].kind) == (-123450, "2026-12-31", "office")

    def test_faults_name_file_and_line(self):
        text = {"people": "person,start,team\nA,2026-01-01,Sales", "cards": "id,date,person,merchant,kind,amount,team\nX,31.12.2026,A,S,office,1,Sales\nY,2026-12-01,A,S,office,1.234,Sales",
                "bookings": "id,booked\n1,2", "ledger": "ref,period,account,team,amount\nX,Dec,6110,Sales,1"}
        with pytest.raises(files.FileError) as e:
            files.read(text, sample())
        assert e.value.problems == [
            "Card charges, line 2: dates must look like 2026-12-31 and amounts like 1,234.50.", "Card charges, line 3: dates must look like 2026-12-31 and amounts like 1,234.50.",
            "Travel bookings: the first line must name the columns. Missing: travel, person, supplier, kind, amount, team.", "Ledger lines, line 2: period must look like 2026-12."]

    def test_an_empty_paste_is_refused(self):
        with pytest.raises(files.FileError):
            files.read({}, sample())


class TestSuggest:
    good = {"account": "6110", "reason": "It sells monitoring software."}

    def ask(self, **answers):
        return {x["merchant"]: x for x in suggest(sample(), ask=lambda facts: {"Tracewise": self.good, "Lumen Courses": {"account": "6410", "reason": "It sells courses."}} | answers)["lines"]}

    def test_rules_answer_without_a_model(self, monkeypatch):
        monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
        got = suggest(sample())
        assert {x["merchant"]: (x["account"], x["by"]) for x in got["lines"]} == {"Tracewise": ("6110", "rules"), "Lumen Courses": ("6410", "rules")}
        assert got["note"].startswith("No model is connected")

    def test_a_dead_model_address_falls_back(self, monkeypatch):
        monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
        got = suggest(sample())
        assert "did not give a usable answer" in got["note"] and {x["by"] for x in got["lines"]} == {"rules"}

    def test_a_good_suggestion_is_shown_as_the_models(self):
        assert self.ask()["Tracewise"]["by"] == "model"

    @pytest.mark.parametrize(("account", "why"), [("6115", "closed"), ("7777", "not in the chart"), ("9999", "not for card charges"), ("1500", "chosen by the amount"), ("6210", "does not go with")])
    def test_an_account_that_breaks_a_rule_is_refused(self, account, why):
        got = self.ask(Tracewise={"account": account, "reason": "It fits."})["Tracewise"]
        assert why in got["rejected"] and (got["account"], got["by"]) == ("6110", "rules")

    @pytest.mark.parametrize("answer", [None, "6110", {"account": "6110"}, {"account": "6110", "reason": "Saves 40 percent."}, {"account": ["6110"], "reason": "x"}])
    def test_odd_answers_fall_back(self, answer):
        assert self.ask(Tracewise=answer)["Tracewise"]["by"] == "rules"
