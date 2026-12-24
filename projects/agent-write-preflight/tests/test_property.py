"""Random small rule sets run in the sandbox. Nothing may happen that was neither predicted nor marked unread."""
from helpers import export, mail, rule
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from preflight.conditions import ANY, Row
from preflight.instance import Instance
from preflight.predict import compare, predict
from preflight.rules import load
from preflight.sandbox import AGENT, Sandbox
from preflight.walk import Walk

TABLES, FIELDS, VALUES = ["alpha", "beta"], ["state", "kind", "owner"], ["", "1", "2"]
table, name, value = st.sampled_from(TABLES), st.sampled_from(FIELDS), st.sampled_from(VALUES)
quoted = value.map(repr)

atom = st.one_of(
    st.builds("{}={}".format, name, value), st.builds("{}!={}".format, name, value), name.map("{}ISEMPTY".format),
    name.map("{}ISNOTEMPTY".format), name.map("{}CHANGES".format), st.builds("{}CHANGESTO{}".format, name, value),
    st.builds("{}CHANGESFROM{}".format, name, value), st.builds("{}IN{},{}".format, name, value, value))
query = st.one_of(st.just(""), atom, st.builds("{}^{}".format, atom, atom), st.builds("{}^OR{}".format, atom, atom),
                  st.builds("{}^NQ{}".format, atom, atom))
test = st.one_of(
    st.builds("current.{} == {}".format, name, quoted), st.builds("current.{} != {}".format, name, quoted),
    st.builds("current.{} == {}".format, name, st.sampled_from([1, 2])),
    st.builds("previous.{} == {}".format, name, quoted),
    name.map("current.{}.nil()".format), name.map("!current.{}.nil()".format), name.map("current.{}.changes()".format),
    st.builds("current.{}.changesTo({})".format, name, quoted), name.map("current.getValue('{}')".format),
    name.map("current.{}".format), name.map("held == current.{}".format), st.just("held == '1'"), st.just("flag"),
    st.just("current.operation() == 'update'"))
test = st.one_of(test, st.builds("({} && {})".format, test, test), st.builds("({} || {})".format, test, test),
                 test.map("!({})".format))
source = st.one_of(quoted, name.map("current.{}".format), st.just("held"), st.builds("(held + {})".format, quoted),
                   st.builds("({} ? {} : {})".format, test, quoted, quoted), st.just("null"))


def search(body: str, t: str, f: str, v: str, more: str) -> str:
    return f"var r = new GlideRecord('{t}'); r.addQuery('{f}', {v}); {more} r.query(); {body}"


simple = st.one_of(
    st.builds("current.{} = {};".format, name, source), st.builds("held = {};".format, source),
    st.builds("flag = {};".format, test), st.builds("gs.eventQueue('ping', current, {}, '');".format, source),
    st.just("current.setAbortAction(true);"), st.just("current.update();"), st.just("return;"),
    st.just("new sn_ws.RESTMessageV2('m', 'f').execute();"), st.just("Helper.touch(current);"),
    st.builds("new Tool({}).go(current);".format, table.map(repr)))
row_step = st.one_of(
    st.builds("r.{} = {}; r.update();".format, name, source),
    st.builds("r.setValue('{}', {}); r.update();".format, name, quoted),
    st.just("r.deleteRecord();"), st.just("gs.eventQueue('ping', r, r.owner, '');"),
    st.builds("if ({}) {{ r.{} = {}; }} r.update();".format, test, name, quoted),
    st.just("r.setWorkflow(false); r.kind = '2'; r.update();"), st.just("held = r.owner + '';"),
    st.builds(("var q = new GlideRecord('{}'); q.addQuery('owner', r.owner); q.query(); "
               "while (q.next()) {{ q.kind = {}; q.update(); }}").format, table, quoted))
around = [row_step.map(shape.format) for shape in (
    "while (r.next()) {{ {} }}", "if (r.next()) {{ {} }}", "while (r.next()) {{ if (r.state == '1') continue; {} }}")]
extra = ["", "r.addNotNullQuery('kind');", "r.addEncodedQuery('state=1^ORstate=2');",
         "if (flag) r.addQuery('kind', '1');", "r.setLimit(1);"]
loop = st.builds(search, st.one_of(*around), table, name, source, st.sampled_from(extra))
insert = st.builds("var n = new GlideRecord('{}'); n.initialize(); n.{} = {}; n.insert();".format, table, name, source)
many = st.builds("var m = new GlideRecord('{}'); m.addQuery('{}', {}); m.{} = {}; m.updateMultiple();".format,
                 table, name, quoted, name, quoted)
fetch = st.builds(("var g = new GlideRecord('{}'); if (g.get('owner', current.owner)) "
                   "{{ g.{} = {}; g.update(); }}").format, table, name, quoted)
step = st.one_of(simple, simple, loop, insert, many, fetch)
step = st.one_of(step, st.builds("if ({}) {{ {} }}".format, test, step),
                 st.builds("if ({}) {{ {} }} else {{ {} }}".format, test, step, step),
                 st.builds("if ({}) return;".format, test))
body = st.lists(step, min_size=1, max_size=3).map(lambda s: "var held = '1', flag = false; " + "\n".join(s))
script = st.one_of(body.map("(function run(current, previous) {{ {} }})(current, previous);".format))

INCLUDES = {
    "Helper": "var Helper = { touch: function (rec) { var o = new GlideRecord('beta'); o.addQuery('state', rec.state); "
              "o.query(); while (o.next()) { o.owner = '2'; o.update(); } } };",
    "Tool": "var Tool = Class.create(); Tool.prototype = { initialize: function (t) { this.t = t; }, "
            "go: function (rec) { var o = new GlideRecord(this.t); o.addQuery('kind', rec.kind); o.query(); "
            "if (o.next()) { o.state = '1'; o.update(); } } };",
}


@st.composite
def rule_sets(draw):
    records = []
    for i in range(draw(st.integers(1, 4))):
        ops = draw(st.lists(st.sampled_from(["insert", "update", "delete"]), min_size=1, max_size=3, unique=True))
        records.append(rule(f"r{i}", draw(table), draw(st.sampled_from(["before", "after", "after", "async"])),
                            draw(script), draw(query), ops, draw(st.integers(1, 3))))
    records.append(mail("on ping", "alpha", generation_type="event", event_name="ping", event_parm_1="true"))
    records.append(mail("on change", draw(table), action_update="true", action_insert="true", condition=draw(query),
                        recipient_fields="owner"))
    rows = st.fixed_dictionaries({f: value for f in FIELDS})
    data = {t: [{"sys_id": f"{t}{i}", **r} for i, r in enumerate(draw(st.lists(rows, min_size=1, max_size=3)))]
            for t in TABLES}
    op = draw(st.sampled_from(["insert", "update", "update"]))
    return records, data, draw(table), op, draw(st.dictionaries(name, value, min_size=1))


@settings(max_examples=400, deadline=None, suppress_health_check=list(HealthCheck))
@given(rule_sets())
def test_nothing_happens_that_was_not_predicted_or_marked_unread(case):
    records, data, where, op, sent = case
    book = load(export(*records), INCLUDES)
    box = Sandbox(book, data, ["itil"])
    instance = Instance("http://sandbox", box.transport())
    target = instance.get(where, f"{where}0") if op == "update" else None
    prediction = predict(book, instance, where, op, target, sent, AGENT)
    if op == "update":
        box.handle("PATCH", f"/api/now/table/{where}/{where}0", {}, sent)
    else:
        box.handle("POST", f"/api/now/table/{where}", {}, sent)
    observed = box.last.get("effects", [])
    assert compare(prediction, observed)["surprises"] == [], records
    if not observed:
        return
    # The report speaks about any record, so what one record can set off must be in it too.
    walk, cur, prev = Walk(book), *any_record(op, sent)
    walk.write(where, op, cur, prev, True)
    walk.finish()
    listed = {(e.kind, e.name if e.kind in ("email", "abort", "field") else e.table) for e in walk.effects.values()}
    blind = {u.rule for u in walk.unread.values()}
    for e in observed:
        what = (e["kind"], e["name"] if e["kind"] in ("email", "abort", "field") else e["table"])
        assert e["kind"] == "rest" or what in listed or "" in blind or blind & set(e["stack"]), (what, records)


def any_record(op: str, sent: dict) -> tuple[Row, Row | None]:
    before = Row(default=ANY)
    return before.write(sent), before if op == "update" else None
