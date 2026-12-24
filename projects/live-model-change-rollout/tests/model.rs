use rollout::model::{parse, Base};

const GOOD: &str = r#"
// comments and imports are fine
import { OlapTable } from "somewhere";
export interface UsageEvent {
  id: Key<UInt64>;
  at: Date;
  price?: Decimal<12, 2>;
  note: string | null;
  plan: WithDefault<LowCardinality<string>, "it's free">;
}
export const UsageEvents = new OlapTable<UsageEvent>("UsageEvents", {
  partitionBy: "toYYYYMM(at)",
  engine: ClickHouseEngines.MergeTree,
});
"#;

fn fails(source: &str, line: usize, part: &str) {
    let e = parse(source).unwrap_err();
    assert!(e.message.contains(part), "{e:?} should mention {part}");
    assert_eq!(e.line, line, "{e:?}");
}

#[test]
fn reads_a_model() {
    let m = parse(GOOD).unwrap();
    assert_eq!(m.table, "UsageEvents");
    assert_eq!(m.order_by, ["id"], "Key<> is the sort order when orderByFields is missing");
    assert_eq!(m.column("price").unwrap().base, Base::Decimal(12, 2));
    assert!(m.column("price").unwrap().nullable && m.column("note").unwrap().nullable);
    assert!(m.create_sql("UsageEvents").contains(r"`plan` LowCardinality(String) DEFAULT 'it\'s free'"));
}

#[test]
fn says_which_line_is_wrong() {
    fails(&GOOD.replace("Decimal<12, 2>", "Money"), 7, "Money is not supported");
    fails(&GOOD.replace("Decimal<12, 2>", "Decimal<40, 2>"), 7, "precision 1 to 18");
    fails(&GOOD.replace("note:", "id:"), 8, "defined twice");
    fails(&GOOD.replace("note:", "\"a`; DROP\":"), 8, "cannot be a name");
}

#[test]
fn refuses_what_it_cannot_prove() {
    fails(&GOOD.replace(".MergeTree", ".ReplacingMergeTree"), 13, "only the MergeTree engine");
    fails(&GOOD.replace("engine: ClickHouseEngines.MergeTree", "ttl: \"at + 1\""), 13, "ttl is not handled");
    fails(&GOOD.replace("toYYYYMM(at)", "cityHash64(at)"), 12, "partitionBy can be");
    fails("", 1, "no table found");
    fails("export interface {", 1, "TypeScript syntax");
}

#[test]
fn a_deeply_nested_paste_is_an_error_and_not_a_crash() {
    let deep = |open: &str, close: &str, n: usize| format!("type A = {{ a: {}string{} }}", open.repeat(n), close.repeat(n));
    fails(&deep("(", ")", 9000), 1, "nested too deeply");
    fails(&deep("Key<", ">", 3900), 1, "nested too deeply");
    // No bracket to count here, so these need the room.
    for (unit, n) in [("!", 19_000), ("typeof ", 2_800), ("a=>", 6_600), ("new ", 4_900), ("if(a)", 3_900), ("a?b:", 4_900), ("- ", 9_900), ("keyof ", 3_300)] {
        assert!(parse(&format!("const x = {}1", unit.repeat(n))).is_err());
        assert!(parse(&format!("{}1", unit.repeat(n))).is_err());
        assert!(parse(&format!("type A = {{ a: {}string }}", unit.repeat(n))).is_err());
    }
}

#[test]
fn refuses_names_that_clickhouse_or_the_rollout_uses_itself() {
    for name in ["_partition_id", "_part", "_reason"] {
        fails(&GOOD.replace("note:", &format!("{name}:")), 8, "is taken");
    }
}
