from lake import (
    all_but_grant,
    column_tags,
    db_tags,
    name_grant,
    owners,
    plan,
    policy,
    res,
    run,
    settings,
    table,
    table_tags,
    tag_grant,
)

from lakecheck.access import access, only_written

JOBS = table("m", "jobs", "id note phone")
WHO = owners({"ann": "athena", "bot": "full_table"}, {"m.jobs": "id note phone!"})
BASE = [JOBS, db_tags("m", domain="m", sensitivity="internal"),
        column_tags("m", "jobs", "phone", sensitivity="personal"), settings(), policy("ann"), policy("bot")]


def status(result, reader, column, table_name="m.jobs"):
    return result["after"].cell(reader, table_name, column).status


def test_rule_1_tags_are_inherited_and_a_lower_value_replaces_one_key_only():
    result = run([*BASE, tag_grant("ann", domain="m", sensitivity="internal")], WHO)
    assert [status(result, "ann", c) for c in ("id", "note", "phone")] == ["reads", "reads", "nothing"]
    # The column's own sensitivity did not take the database's domain away.
    assert status(run([*BASE, tag_grant("ann", domain="m")], WHO), "ann", "phone") == "reads"


def test_rule_2_keys_must_all_match_values_are_a_choice_and_grants_add_up():
    both = run([*BASE, tag_grant("ann", domain="m", sensitivity="personal")], WHO)
    assert [status(both, "ann", c) for c in ("id", "phone")] == ["nothing", "reads"]
    either = run([*BASE, tag_grant("ann", sensitivity="internal personal")], WHO)
    assert [status(either, "ann", c) for c in ("id", "phone")] == ["reads", "reads"]
    two = run([*BASE, tag_grant("ann", sensitivity="internal"),
               tag_grant("ann", name="second", sensitivity="personal")], WHO)
    assert [status(two, "ann", c) for c in ("id", "phone")] == ["reads", "reads"]


def test_rule_3_a_grant_by_name_and_a_grant_by_tag_add_up():
    old = {"Principal": {"DataLakePrincipalIdentifier": "arn:aws:iam::111122223333:role/ann"},
           "Resource": {"Table": {"DatabaseName": "m", "Name": "jobs"}}, "Permissions": ["SELECT"]}
    result = run([*BASE, tag_grant("ann", sensitivity="internal", actions=("create",))], WHO, [old])
    assert status(result, "ann", "phone") == "reads"


def test_rule_4_no_grant_takes_anything_away():
    wide = tag_grant("ann", domain="m")
    narrow = tag_grant("ann", name="narrow", sensitivity="internal", actions=("create",))
    result = run([*BASE, wide, narrow], WHO)
    assert status(result, "ann", "phone") == "reads"
    assert "deny" not in result["after"].cell("ann", "m.jobs", "phone").reason.lower()


def test_rule_5_a_partial_match_leaves_only_select_and_describe():
    result = run([*BASE, tag_grant("ann", permissions=("ALL",), sensitivity="internal")], WHO)
    assert result["after"].permissions("ann", "m.jobs") == {"SELECT", "DESCRIBE"}
    writer = run([*BASE, tag_grant("ann", permissions=("INSERT", "ALTER"), sensitivity="internal")], WHO)
    assert writer["after"].permissions("ann", "m.jobs") == {"DESCRIBE"}
    assert status(writer, "ann", "id") == "name"
    whole = run([*BASE, tag_grant("ann", permissions=("INSERT",), domain="m")], WHO)
    assert whole["after"].permissions("ann", "m.jobs") == {"INSERT"}


def test_rule_6_a_reader_that_cannot_hide_columns_gets_all_or_nothing():
    partial = run([*BASE, tag_grant("bot", sensitivity="internal")], WHO)
    assert [status(partial, "bot", c) for c in ("id", "note", "phone")] == ["nothing"] * 3
    whole = run([*BASE, tag_grant("bot", domain="m")], WHO)
    assert [status(whole, "bot", c) for c in ("id", "note", "phone")] == ["reads"] * 3
    off = [r for r in BASE if r["type"] != "aws_lakeformation_data_lake_settings"]
    closed = run([*off, settings(full_table=False), tag_grant("bot", domain="m")], WHO)
    assert status(closed, "bot", "id") == "nothing"


def test_rule_7_a_role_that_may_read_the_files_goes_around_every_tag():
    base = [r for r in BASE if r["address"] != "aws_iam_role_policy.ann"]
    allow = {"Effect": "Allow", "Action": "s3:Get*", "Resource": "arn:aws:s3:::lake/m/*"}
    result = run([*base, policy("ann", allow)], WHO)
    assert status(result, "ann", "phone") == "reads"
    assert "files" in result["after"].cell("ann", "m.jobs", "phone").reason
    elsewhere = {**allow, "Resource": "arn:aws:s3:::other/*"}
    assert status(run([*base, policy("ann", elsewhere)], WHO), "ann", "phone") == "nothing"
    refused = {"Effect": "Deny", "Action": "s3:*", "Resource": "*"}
    assert status(run([*base, policy("ann", allow, refused)], WHO), "ann", "phone") == "nothing"


def test_rule_8_super_for_iam_allowed_principals_opens_the_table_past_its_tags():
    left = {"Principal": {"DataLakePrincipalIdentifier": "IAM_ALLOWED_PRINCIPALS"},
            "Resource": {"Table": {"DatabaseName": "m", "Name": "jobs"}}, "Permissions": ["ALL"]}
    result = run(BASE, WHO, [left])
    assert status(result, "ann", "phone") == status(result, "bot", "phone") == "reads"
    no_catalog = [r for r in BASE if r["address"] != "aws_iam_role_policy.ann"]
    assert status(run(no_catalog, WHO, [left]), "ann", "phone") == "nothing"


def test_rule_8_a_new_table_takes_the_default_grant_left_in_the_settings():
    defaults = res("aws_lakeformation_data_lake_settings", "lake", {
        "create_table_default_permissions": [{"permissions": ["ALL"], "principal": "IAM_ALLOWED_PRINCIPALS"}]})
    new = table("m", "new", "id", actions=("create",))
    result = run([defaults, new, policy("ann")], owners({"ann": "athena"}, {"m.new": "id"}))
    assert status(result, "ann", "id", "m.new") == "reads"


def test_rule_9_a_new_untagged_column_is_open_at_once_and_unlisted_is_not_known():
    grown = table("m", "jobs", "id note phone added", actions=("update",), before=JOBS["values"])
    base = [grown, *BASE[1:], tag_grant("ann", sensitivity="internal")]
    listed = run(base, owners({"ann": "athena"}, {"m.jobs": "id note phone! added"}))
    assert status(listed, "ann", "added") == "reads"
    assert listed["before"].cell("ann", "m.jobs", "added").status == "nothing"
    unlisted = run(base, WHO)
    assert status(unlisted, "ann", "added") == "unknown"
    assert "nobody has said" in unlisted["after"].cell("ann", "m.jobs", "added").reason


def test_rule_10_a_grant_of_all_but_some_columns_opens_a_column_added_later():
    grown = table("m", "jobs", "id note phone mobile", actions=("update",), before=JOBS["values"])
    result = run([grown, *BASE[1:], all_but_grant("ann", "m", "jobs", "phone")],
                 owners({"ann": "athena"}, {"m.jobs": "id note phone! mobile!"}))
    assert [status(result, "ann", c) for c in ("phone", "mobile")] == ["nothing", "reads"]


def test_rule_11_tag_values_are_the_same_whatever_their_case():
    base = [JOBS, db_tags("m", sensitivity="Internal"), column_tags("m", "jobs", "phone", Sensitivity="PERSONAL")]
    result = run([*base, tag_grant("ann", sensitivity="Personal")], WHO)
    assert [status(result, "ann", c) for c in ("id", "phone")] == ["nothing", "reads"]


def test_rule_12_a_value_the_plan_does_not_know_yet_is_not_known_and_named():
    grant = tag_grant("ann", domain="x", actions=("create",))
    grant["values"]["lf_tag_policy"][0]["expression"][0].pop("values")
    grant["change"]["after_unknown"] = {"lf_tag_policy": [{"expression": [{"values": True}]}]}
    result = run([*BASE, grant], WHO)
    cell = result["after"].cell("ann", "m.jobs", "phone")
    assert cell.status == "unknown" and "aws_lakeformation_permissions.tag_ann_domain" in cell.reason
    who = tag_grant("ann", name="later", domain="m", actions=("create",))
    del who["values"]["principal"]
    who["change"]["after_unknown"] = {"principal": True}
    assert status(run([*BASE, who], WHO), "bot", "id") == "unknown"


def test_an_unknown_tag_value_on_a_column_is_not_known():
    tags = column_tags("m", "jobs", "note", actions=("create",), sensitivity="x")
    del tags["values"]["lf_tag"][0]["value"]
    tags["change"]["after_unknown"] = {"lf_tag": [{"value": True}]}
    result = run([*BASE, tags, tag_grant("ann", sensitivity="internal")], WHO)
    assert status(result, "ann", "note") == "unknown"


def test_the_worked_example_on_the_aws_page():
    """docs.aws.amazon.com/lake-formation/latest/dg/tag-based-access-control.html, typed by hand."""
    tables = [table("a", "a1", "x"), table("a", "a2", "x"), table("b", "b1", "x"), table("b", "b2", "x"),
              table("c", "c1", "x"), table("c", "c2", "x"), table("c", "c3", "x")]
    tags = [db_tags("a", module="Sales"), table_tags("a", "a2", module="Orders"),
            db_tags("b", module="Orders"), table_tags("b", "b2", module="Customers"),
            db_tags("c", module="Customers")]
    granted = {"p1": ("Sales", "Customers"), "p2": ("Orders",), "p3": ("Customers",)}
    grants = [tag_grant(p, permissions=("SELECT", "INSERT"), name=f"{p}_{v}", module=v)
              for p, values in granted.items() for v in values]
    names = [t["name"].split("_")[1] for t in tables]
    who = owners({p: "athena" for p in granted}, {f"{n[0]}.{n}": "x" for n in names})
    after = access(plan(*tables, *tags, *grants), {}, who)["after"]
    reads = {p: {n for n in names if after.cell(p, f"{n[0]}.{n}", "x").status == "reads"} for p in granted}
    assert reads == {"p1": {"a1", "b2", "c1", "c2", "c3"}, "p2": {"a2", "b1"}, "p3": {"b2", "c1", "c2", "c3"}}
    for p in granted:
        for n in names:
            assert after.permissions(p, f"{n[0]}.{n}") == ({"SELECT", "INSERT"} if n in reads[p] else set())


def test_a_named_grant_on_a_database_reads_no_column():
    grant = res("aws_lakeformation_permissions", "db", {
        "principal": "arn:aws:iam::111122223333:role/ann", "permissions": ["DESCRIBE"], "database": [{"name": "m"}]})
    assert status(run([*BASE, grant], WHO), "ann", "id") == "nothing"
    every = name_grant("ann", "m", "jobs")
    every["values"]["table"] = [{"database_name": "m", "wildcard": True}]
    assert status(run([*BASE, every], WHO), "ann", "phone") == "reads"


def test_a_grant_through_a_data_filter_is_not_known_rather_than_ignored():
    grant = res("aws_lakeformation_permissions", "filtered", {
        "principal": "arn:aws:iam::111122223333:role/ann", "permissions": ["SELECT"],
        "data_cells_filter": [{"database_name": "m", "table_name": "jobs", "name": "north"}]}, actions=("create",))
    assert status(run([*BASE, grant], WHO), "ann", "phone") == "unknown"


def test_a_grant_to_every_principal_of_the_account_reaches_every_reader():
    grant = name_grant("ann", "m", "jobs", actions=("create",))
    grant["values"]["principal"] = "111122223333:IAMPrincipals"
    result = run([*BASE, grant], WHO)
    assert status(result, "ann", "phone") == status(result, "bot", "phone") == "reads"


def test_what_aws_fills_in_by_itself_is_not_unknown_but_a_grant_without_a_written_target_is():
    unknown = {"id": True, "table": True, "lf_tag_policy": [{"catalog_id": True, "expression": [{"values": [False]}]}]}
    kind = "aws_lakeformation_permissions"
    assert only_written(unknown, {"lf_tag_policy"}, kind) == {"lf_tag_policy": [{"expression": [{"values": [False]}]}]}
    assert only_written(unknown, {"principal"}, kind) == unknown
    assert only_written(unknown, None, kind) == unknown
