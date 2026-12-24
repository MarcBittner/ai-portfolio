import pytest
from firm import FILES, firm

from wallgate.bundle import BadExport, dump, parse


def test_round_trip_is_stable():
    once = dump(parse(FILES))
    assert dump(parse(once)) == once


@pytest.mark.parametrize("change, message", [
    (dict(security=[("D-2,document,WS-2", "D-2,document,WS-9")]),
     "security.csv line 5: parent WS-9 is not in the file"),
    (dict(security=[("D-2,", "D-1,")]), "security.csv line 5: D-1 appears twice"),
    (dict(security=[("WS-1,workspace,,Matter one,public", "WS-1,workspace,,Matter one,inherit")]),
     "security.csv line 2: a workspace needs its own security"),
    (dict(security=[("g:DEAL=read", "DEAL")]), 'security.csv line 4: cannot read "DEAL"'),
    (dict(security=[("g:DEAL=read", "g:DEAL=maybe")]), 'security.csv line 4: unknown level "maybe"'),
    (dict(walls=[("g:SCREEN", "")]), "walls.csv line 2: the wall names nobody"),
    (dict(walls=[("WS-1", "WS-7")]), "walls.csv line 2: workspace WS-7 is not in security.csv"),
    (dict(walls=[("2026-03-01T00:00:00Z", "soon")]), 'walls.csv line 2: cannot read the time "soon"'),
    (dict(users=[("user_id,", "id,")]), "users.csv: missing column user_id"),
    (dict(users=[("cat,Cat,e3", "cat,Cat,e2")]), "users.csv line 4: employee e2 appears twice"),
    (dict(connector=[('"svc"', '"ghost"')]), "connector.json: service_user ghost is not in users.csv"),
    (dict(connector=[("{", "")]), "connector.json: not valid JSON"),
    (dict(connector=[('"permission_sync_hours": 4', '"permission_sync_hours": -4')]),
     "connector.json: permission_sync_hours must be a number above 0"),
    (dict(sync=[("", "{oops")]), "sync.jsonl line 1: not valid JSON"),
])
def test_bad_exports_name_the_file_and_line(change, message):
    with pytest.raises(BadExport) as e:
        parse(firm(**change))
    assert message in str(e.value)


def test_missing_file_is_named():
    with pytest.raises(BadExport, match="walls.csv is missing"):
        parse({k: v for k, v in FILES.items() if k != "walls.csv"})


def test_folder_loop_is_refused():
    with pytest.raises(BadExport, match="contains itself"):
        parse(firm(security=[("", "F-1,folder,F-2,a,inherit,\nF-2,folder,F-1,b,inherit,\n")]))


def test_byte_order_mark_and_windows_line_ends():
    parse({k: "\ufeff" + v.replace("\n", "\r\n") for k, v in FILES.items()})
