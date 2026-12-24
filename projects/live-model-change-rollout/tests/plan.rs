//! Each case was worked out by hand from ClickHouse's own rules, then checked against a real server.
use rollout::model::{parse, Model};
use rollout::plan::{build, Decisions, Facts, Misfit, Plan, Rollup, Route, Sample, Status};

const FIELDS: &str = "id: UInt64; at: DateTime; accountId: string; event: LowCardinality<string>; region: LowCardinality<string>; units: string;";

fn model(fields: &str, order: &str, partition: &str) -> Model {
    let order: Vec<_> = order.split(' ').map(|c| format!("\"{c}\"")).collect();
    parse(&format!(
        "export interface Row {{ {fields} }}\nexport const T = new OlapTable<Row>(\"Events\", {{ orderByFields: [{}], partitionBy: \"{partition}\" }});",
        order.join(",")
    ))
    .unwrap()
}

fn live() -> Model {
    model(FIELDS, "at id", "toYYYYMM(at)")
}

fn facts() -> Facts {
    Facts {
        rows: 1000,
        bytes: 1_000_000,
        free_bytes: 1_000_000_000,
        partitions_after: 6,
        rollup: Some(Rollup { name: "EventsByDay".into(), reads: vec!["at".into(), "event".into()] }),
        ..Facts::default()
    }
}

fn plan(to: &Model, f: &Facts, d: &[(&str, &str)]) -> Plan {
    let d: Decisions = d.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect();
    build(&live(), to, f, &d)
}

fn sample(value: &str, plain: Option<&str>) -> Sample {
    Sample { value: value.into(), count: 1, plain: plain.map(String::from) }
}

fn misfit(col: &str, count: u64) -> Facts {
    let mut f = facts();
    f.misfits.insert(col.into(), Misfit { count, samples: vec![sample("n/a", None)] });
    f
}

#[test]
fn a_new_column_is_added_in_place() {
    let to = model(&format!("{FIELDS} plan: WithDefault<string, \"free\">;"), "at id", "toYYYYMM(at)");
    let p = plan(&to, &facts(), &[]);
    assert_eq!((p.route, p.status), (Route::InPlace, Status::Ready));
}

#[test]
fn the_same_model_changes_nothing() {
    assert_eq!(plan(&live(), &facts(), &[]).route, Route::Nothing);
}

#[test]
fn a_new_sort_order_needs_a_rebuild_and_a_plain_diff_would_lose_every_row() {
    let to = model(FIELDS, "accountId at", "toYYYYMM(at)");
    let p = plan(&to, &facts(), &[]);
    assert_eq!((p.route, p.status), (Route::Rebuild, Status::Ready));
    assert!(p.naive.iter().any(|n| n.rows_lost == 1000 && n.sql.contains("DROP TABLE")));
}

#[test]
fn a_new_column_at_the_end_of_the_sort_order_stays_in_place() {
    let to = model(&format!("{FIELDS} seq: UInt32;"), "at id seq", "toYYYYMM(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::InPlace);
}

#[test]
fn a_new_column_with_a_default_cannot_join_the_sort_order_in_place() {
    let to = model(&format!("{FIELDS} seq: WithDefault<UInt32, 1>;"), "at id seq", "toYYYYMM(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::Rebuild);
}

#[test]
fn an_existing_column_cannot_join_the_sort_order_in_place() {
    let to = model(FIELDS, "at id region", "toYYYYMM(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::Rebuild);
}

#[test]
fn a_new_partition_needs_a_rebuild() {
    let to = model(FIELDS, "at id", "toMonday(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::Rebuild);
}

#[test]
fn more_than_a_hundred_partitions_is_blocked() {
    let to = model(FIELDS, "at id", "toYYYYMMDD(at)");
    let f = |n| Facts { partitions_after: n, ..facts() };
    assert_eq!(plan(&to, &f(100), &[]).status, Status::Ready);
    assert_eq!(plan(&to, &f(101), &[]).status, Status::Blocked);
}

#[test]
fn values_that_do_not_fit_wait_for_a_decision() {
    let to = model(&FIELDS.replace("units: string", "units: UInt64"), "at id", "toYYYYMM(at)");
    let p = plan(&to, &misfit("units", 74), &[]);
    assert_eq!((p.route, p.status), (Route::Rebuild, Status::Decide));
    let q = &p.questions[0];
    assert_eq!(q.id, "misfit:units");
    let values: Vec<_> = q.options.iter().map(|o| o.value.as_str()).collect();
    assert_eq!(values, ["set_aside", "default"], "null is not offered: the new column cannot hold it");
    assert_eq!(plan(&to, &misfit("units", 74), &[("misfit:units", "set_aside")]).status, Status::Ready);
}

#[test]
fn it_tells_an_error_from_a_silent_change() {
    let to = model(&FIELDS.replace("units: string", "units: UInt8"), "at id", "toYYYYMM(at)");
    let effect = |samples: Vec<Sample>| {
        let mut f = facts();
        f.misfits.insert("units".into(), Misfit { count: 2, samples });
        plan(&to, &f, &[]).naive[0].effect.clone()
    };
    assert!(effect(vec![sample("256", Some("0")), sample("n/a", None)]).contains("Stops at values such as \"n/a\""));
    assert!(effect(vec![sample("256", Some("0"))]).contains("256 becomes 0"));
}

#[test]
fn an_answer_that_was_never_offered_does_not_count() {
    let to = model(&FIELDS.replace("units: string", "units: UInt64"), "at id", "toYYYYMM(at)");
    assert_eq!(plan(&to, &misfit("units", 74), &[("misfit:units", "null")]).status, Status::Decide);
}

#[test]
fn a_nullable_target_offers_null() {
    let to = model(&FIELDS.replace("units: string", "units?: UInt64"), "at id", "toYYYYMM(at)");
    let p = plan(&to, &misfit("units", 3), &[("misfit:units", "null")]);
    assert_eq!(p.status, Status::Ready);
    let labels = |p: &Plan| p.questions[0].options.iter().map(|o| o.label.clone()).collect::<Vec<_>>();
    assert_eq!(labels(&p), ["Set the rows aside", "Store NULL"], "there is no 0 to store in this column");
    let to = model(&FIELDS.replace("units: string", "units?: WithDefault<UInt64, 7>"), "at id", "toYYYYMM(at)");
    assert_eq!(labels(&plan(&to, &misfit("units", 3), &[])), ["Set the rows aside", "Store NULL", "Store 7"]);
}

#[test]
fn a_new_column_says_what_old_rows_will_read() {
    for (field, says) in [
        ("x: DateTime", "read as 1970-01-01 00:00:00, which"),
        ("x: boolean", "read as false, which"),
        ("x?: UInt8", "read as NULL."),
        ("x: UInt8", "read as 0, which"),
    ] {
        let p = plan(&model(&format!("{FIELDS} {field};"), "at id", "toYYYYMM(at)"), &facts(), &[]);
        assert!(p.changes[0].why.contains(says), "{}", p.changes[0].why);
    }
}

#[test]
fn a_type_that_can_fail_goes_through_a_rebuild_even_when_every_row_fits_today() {
    let to = model(&FIELDS.replace("units: string", "units: UInt64"), "at id", "toYYYYMM(at)");
    let p = plan(&to, &misfit("units", 0), &[]);
    assert_eq!((p.route, p.status), (Route::Rebuild, Status::Ready));
}

#[test]
fn a_wider_type_is_changed_in_place_unless_it_is_in_the_sort_order() {
    let to = model(&FIELDS.replace("units: string", "units: LowCardinality<string>"), "at id", "toYYYYMM(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::InPlace);
    let to = model(&FIELDS.replace("id: UInt64", "id: string"), "at id", "toYYYYMM(at)");
    assert_eq!(plan(&to, &facts(), &[]).route, Route::Rebuild);
}

#[test]
fn a_rename_is_asked_about_and_never_guessed() {
    let to = model(&FIELDS.replace("region:", "dataRegion:"), "at id", "toYYYYMM(at)");
    let mut f = facts();
    f.filled.insert("region".into(), 990);
    let p = plan(&to, &f, &[]);
    assert_eq!(p.status, Status::Decide);
    assert_eq!(p.questions[0].id, "rename:region");
    assert!(p.naive.iter().any(|n| n.sql.contains("DROP COLUMN `region`") && n.rows_lost == 0));

    let p = plan(&to, &f, &[("rename:region", "rename")]);
    assert_eq!((p.route, p.status), (Route::InPlace, Status::Ready));

    let p = plan(&to, &f, &[("rename:region", "separate")]);
    assert_eq!(p.status, Status::Decide, "dropping filled values is a second decision");
    assert!(p.questions.iter().any(|q| q.id == "drop:region"));
}

#[test]
fn a_column_the_rollup_reads_cannot_be_renamed_or_dropped() {
    let to = model(&FIELDS.replace("event:", "kind:"), "at id", "toYYYYMM(at)");
    let p = plan(&to, &facts(), &[("rename:event", "rename")]);
    assert_eq!(p.status, Status::Blocked);
    assert!(p.blockers[0].title.contains("EventsByDay"));
}

#[test]
fn a_rebuild_needs_room_for_a_second_copy() {
    let to = model(FIELDS, "accountId at", "toYYYYMM(at)");
    let f = Facts { free_bytes: 1_500_000, ..facts() };
    assert_eq!(plan(&to, &f, &[]).status, Status::Blocked);
}

#[test]
fn another_table_name_is_not_a_change_to_this_table() {
    let mut to = live();
    to.table = "Other".into();
    to.columns.remove(3);
    let p = plan(&to, &facts(), &[]);
    assert_eq!(p.status, Status::Blocked);
    assert_eq!((p.blockers.len(), p.questions.len(), p.changes.len()), (1, 0, 0), "comparing two unrelated tables field by field says nothing");
}

#[test]
fn a_type_pair_with_no_meaning_is_blocked() {
    let to = model(&format!("{FIELDS} ok: boolean;"), "at id", "toYYYYMM(at)");
    let from = to.clone();
    let mut to = to;
    to.columns.last_mut().unwrap().base = rollout::model::Base::DateTime;
    assert_eq!(build(&from, &to, &facts(), &Decisions::new()).status, Status::Blocked);
}
