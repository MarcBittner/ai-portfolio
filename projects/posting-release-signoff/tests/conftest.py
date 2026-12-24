from pathlib import Path

import pytest

SAMPLES = Path(__file__).parents[1] / "src/postdrill/samples"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def round1():
    return (SAMPLES / "1-as-submitted.sql").read_text()


@pytest.fixture
def round2():
    return (SAMPLES / "2-after-review.sql").read_text()


@pytest.fixture
def rename():
    return (SAMPLES / "3-column-rename.sql").read_text()


@pytest.fixture
def safe(round2):
    """Round 2 repaired by hand: the index stays, and the new version checks it too."""
    text = round2.replace("DROP INDEX ledger_entry_once;\n", "")
    text = text.replace("CREATE UNIQUE INDEX ledger_entry_once ON ledger_entry (tenant_id, event_id);\nDROP", "DROP")
    head, new = text.split("-- @new")
    new = new.replace("INSERT INTO ledger_entry", "INSERT OR IGNORE INTO ledger_entry").replace(
        "  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);\n",
        "  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);\nSKIP IF UNCHANGED;\n")
    return head + "-- @new" + new
