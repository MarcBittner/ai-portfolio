import os

import pytest

from rar.local import LocalStore
from scenario import check, run


@pytest.mark.skipif(not os.environ.get("RAR_ORACLE_DSN"), reason="needs an Oracle database (ci.sh starts one)")
def test_plsql_matches_local_twin():
    import oracledb

    from rar.oracle import OracleStore

    store = OracleStore(os.environ["RAR_ORACLE_USER"], os.environ["RAR_ORACLE_PASSWORD"], os.environ["RAR_ORACLE_DSN"])
    store.install()
    snap = run(store)
    check(snap)
    assert snap == run(LocalStore())
    with pytest.raises(oracledb.DatabaseError, match="ORA-20001"), store.db.cursor() as cur:
        cur.execute("UPDATE assets SET status = 'RETURNED' WHERE serial_no = 'SN-1004'")
