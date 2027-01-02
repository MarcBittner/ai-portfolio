"""Loading the copy of the client database in batches."""

import json

from callprep import corpus, db


def read_batch(name):
    return json.loads((corpus.DATA / "crm" / name).read_text())


def load_batch(cur, client_id, batch):
    """Rows are kept whenever they arrive. Only a whole batch moves the covered-until point."""
    for row in batch["rows"]:
        cur.execute(db.sql("add_row"), [client_id, row["row_id"], row["kind"], row["happened_at"], row["text"]])
    if batch.get("complete") is True:
        cur.execute(db.sql("move_cover"), [batch["covered_until"], client_id])
