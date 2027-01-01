"""The few parts of the Dataverse Web API this case needs: GET and PATCH, $select, $filter, $count, ETag, If-Match."""

import re
import threading
from urllib.parse import parse_qs

from . import data, rights

BASE = "/api/data/v9.2"
FIELDS = ("name", "address1_line1", "telephone1", "new_servicelevel", "creditlimit", "new_privatephone")
LEVELS = ("Standard", "Silver", "Gold")


class Problem(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.body = status, {"error": {"code": code, "message": message}}


def denied(what):
    return Problem(403, "0x80040220", f"Principal is missing the privilege to {what}.")


class Records:
    """One visitor's copy of the rows."""

    def __init__(self):
        world = data.load("world")
        self.lock = threading.Lock()
        self.accounts = {data.account_id(key): {**row, "key": key, "version": 1001}
                         for key, row in world["accounts"].items()}


def etag(row):
    return f'W/"{row["version"]}"'


def _all(identities, table, right, owner, account=None):
    return all(rights.may(who, table, right, owner, account) for who in identities)


def _view(identities, account_id, row, select):
    out = {"@odata.etag": etag(row), "accountid": account_id}
    for name in select:
        readable = all(rights.column(who, name, "read") for who in identities)
        out[name] = row[name] if readable else None
    return out


def _select(query):
    names = query.get("$select", [",".join(FIELDS)])[0].split(",")
    if not set(names) <= set(FIELDS):
        raise Problem(400, "0x80060888", "Unknown column in $select.")
    return names


def _need(identities, table, right):
    if not all(rights.has_privilege(who, table, right) for who in identities):
        raise denied(f"{right} {table}")


def list_accounts(records, identities, query_string):
    query = parse_qs(query_string)
    _need(identities, "account", "read")
    found = re.fullmatch(r"name eq '((?:[^']|'')*)'", query.get("$filter", [""])[0])
    if not found:
        raise Problem(400, "0x80060888", "Only $filter=name eq '...' is supported here.")
    wanted, select = found.group(1).replace("''", "'").casefold(), _select(query)
    with records.lock:
        return {"value": [_view(identities, key, row, select) for key, row in records.accounts.items()
                          if row["name"].casefold() == wanted
                          and _all(identities, "account", "read", row["owner"], row["key"])]}


def _row(records, identities, account_id, right):
    row = records.accounts.get(account_id)
    if not row:
        raise Problem(404, "0x80040217", "The record was not found.")
    if not _all(identities, "account", right, row["owner"], row["key"]):
        raise denied(f"{right} this account")
    return row


def get_account(records, identities, account_id, query_string):
    select = _select(parse_qs(query_string))
    with records.lock:
        return _view(identities, account_id, _row(records, identities, account_id, "read"), select)


def _valid(name, value):
    if name == "new_servicelevel":
        return value in LEVELS
    if name == "creditlimit":
        return type(value) is int and 0 <= value <= 1_000_000
    return isinstance(value, str) and 0 < len(value) <= 40


def patch_account(records, identities, account_id, body, if_match):
    writable = FIELDS[1:]
    if not isinstance(body, dict) or not body or not all(k in writable and _valid(k, v) for k, v in body.items()):
        raise Problem(400, "0x80048d19", "The body is not a valid update of this table.")
    with records.lock:
        row = _row(records, identities, account_id, "write")
        for name in body:
            if not all(rights.column(who, name, "update") for who in identities):
                raise denied(f"update the secured column {name}")
        if if_match not in (None, "*", etag(row)):
            raise Problem(412, "0x80060882",
                          "The version of the existing record doesn't match the RowVersion property provided.")
        row.update(body)
        row["version"] += 1


def list_incidents(records, identities, query_string):
    query = parse_qs(query_string)
    _need(identities, "incident", "read")
    found = re.fullmatch(r"_customerid_value eq ([0-9a-f-]{36}) and statecode eq 0", query.get("$filter", [""])[0])
    if not found:
        raise Problem(400, "0x80060888", "Only the open incidents of one customer are supported here.")
    row = records.accounts.get(found.group(1))
    owners = data.load("world")["complaints"].get(row["key"], []) if row else []
    rows = [{"_customerid_value": found.group(1), "statecode": 0}
            for owner in owners if _all(identities, "incident", "read", owner)]
    out = {"value": rows}
    if query.get("$count") == ["true"]:
        out["@odata.count"] = len(rows)
    return out
