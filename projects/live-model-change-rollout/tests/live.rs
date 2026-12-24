//! Runs real rollouts against a real ClickHouse, with inserts going on and things being killed.
//! Needs the binary: CLICKHOUSE_BIN=/path/to/clickhouse, or `clickhouse` on the PATH.
use rollout::ch::Server;
use rollout::plan::Decisions;
use rollout::rollout::{abandon, resume, start, Fault, Phase};
use rollout::workspace::Workspace;
use std::path::PathBuf;
use std::sync::atomic::Ordering;
use std::sync::Arc;
use std::time::Duration;
use tokio::time::sleep;

const LIVE: &str = include_str!("../samples/live.ts");

struct World {
    ws: Arc<Workspace>,
    dir: PathBuf,
}

impl Drop for World {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}

fn by_account(units: &str) -> String {
    LIVE.replace("units: string", &format!("units: {units}")).replace(r#"["at", "id"]"#, r#"["accountId", "at"]"#)
}

fn decide(pairs: &[(&str, &str)]) -> Decisions {
    pairs.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect()
}

async fn world(name: &str, source: &str) -> World {
    let bin = std::env::var("CLICKHOUSE_BIN").unwrap_or("clickhouse".into());
    let dir = std::env::temp_dir().join(format!("rollout-test-{}-{name}", std::process::id()));
    let server = Server::start(bin.as_ref(), &dir).await.expect("these tests need ClickHouse: set CLICKHOUSE_BIN");
    let ws = Workspace::open(server, "w_test".into(), source, source == LIVE).await.unwrap();
    World { ws, dir }
}

impl World {
    async fn n(&self, sql: &str) -> u64 {
        self.ws.ch.number(sql).await.unwrap()
    }

    async fn settle(&self) -> Phase {
        for _ in 0..1200 {
            let run = self.ws.run().unwrap();
            if !run.is_running() {
                return run.phase();
            }
            sleep(Duration::from_millis(50)).await;
        }
        panic!("the rollout did not end: {:?}", self.ws.run().unwrap().entries());
    }

    fn reason(&self) -> String {
        self.ws.run().unwrap().view()["reason"].as_str().unwrap().to_string()
    }

    fn journal(&self) -> String {
        self.ws.run().unwrap().entries().iter().map(|e| format!("{} {} {}\n", e.step, e.state, e.note)).collect()
    }

    /// Every event sent is stored once: in the table, or set aside with its reason.
    async fn nothing_lost_or_doubled(&self) {
        sleep(Duration::from_millis(900)).await;
        let _quiet = self.ws.gate.enter().await;
        let state = self.ws.shared.lock().unwrap().aside.clone();
        let mut ids = "SELECT id FROM UsageEvents".to_string();
        for t in state {
            ids += &format!(" UNION ALL SELECT id FROM {t}");
        }
        let total = self.n(&format!("SELECT count() FROM ({ids})")).await;
        let distinct = self.n(&format!("SELECT uniqExact(id) FROM ({ids})")).await;
        let highest = self.n(&format!("SELECT max(id) FROM ({ids})")).await;
        let rollup = self.n("SELECT sum(events) FROM UsageEventsByDay").await;
        assert!(total > 240_000, "the feed went on during the rollout");
        let journal = self.ws.run().map(|_| self.journal()).unwrap_or_default();
        assert_eq!((total, distinct, rollup), (highest, highest, highest), "rows, distinct ids and rollup must equal the events sent\n{journal}");
    }

    async fn only_these_tables(&self, extra: &[&str]) {
        let rows = self.ws.ch.rows("SELECT name FROM system.tables WHERE database = 'w_test' AND name LIKE 'UsageEvents%' ORDER BY name").await.unwrap();
        let names: Vec<_> = rows.iter().map(|r| r[0].as_str().unwrap()).collect();
        let mut want = vec!["UsageEvents", "UsageEventsByDay", "UsageEventsByDay__fill"];
        want.extend(extra);
        want.sort();
        assert_eq!(names, want);
    }
}

const ASIDE: [(&str, &str); 1] = [("misfit:units", "set_aside")];

#[tokio::test(flavor = "multi_thread")]
async fn a_rebuild_keeps_every_row_while_events_arrive() {
    let w = world("rebuild", LIVE).await;
    let bad = w.n("SELECT count() FROM UsageEvents WHERE toUInt64OrNull(units) IS NULL AND id <= 240000").await;
    let refused = start(&w.ws, &by_account("UInt64"), decide(&[]), Fault::None).await;
    assert!(refused.is_err(), "values that do not fit need an answer first");
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::None).await.unwrap();
    assert!(start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::None).await.is_err(), "one rollout at a time");
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    w.nothing_lost_or_doubled().await;
    assert_eq!(w.n("SELECT count() FROM UsageEvents WHERE units = 0").await, 0, "a bad value never becomes a 0, copied or live");
    assert_eq!(w.n("SELECT count() FROM UsageEvents__set_aside_v2 WHERE id <= 240000").await, bad);
    assert!(w.n("SELECT count() FROM UsageEvents__set_aside_v2 WHERE id > 240000").await > 0, "bad values that arrive meanwhile are set aside too");
    assert_eq!(w.ws.ch.text("SELECT sorting_key FROM system.tables WHERE database = 'w_test' AND name = 'UsageEvents'").await.unwrap(), "accountId, at");
    w.only_these_tables(&["UsageEvents__before", "UsageEvents__set_aside_v2"]).await;
    let last = w.ws.run().unwrap().entries().last().unwrap().data.clone();
    let read = last["lookup"]["read"].as_u64().unwrap();
    assert!(read > 0 && read < 120_000, "one account is found without reading the whole table: {read}");
}

#[tokio::test(flavor = "multi_thread")]
async fn a_killed_database_leaves_a_half_copy_that_never_reaches_the_new_table() {
    let w = world("killdb", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::KillDatabase).await.unwrap();
    assert_eq!(w.settle().await, Phase::Interrupted, "{}", w.reason());
    assert_eq!(w.ws.server.restarts.load(Ordering::Relaxed), 1);
    resume(&w.ws).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    assert!(w.journal().contains("The last try died with"), "{}", w.journal());
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_dead_workers_insert_is_stopped_before_the_copy_is_made_again() {
    let w = world("killworker", LIVE).await;
    let run = start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::KillWorker).await.unwrap();
    assert_eq!(w.settle().await, Phase::Interrupted, "{}", w.reason());
    let running = format!("SELECT count() FROM system.processes WHERE startsWith(query_id, '{}')", run.id);
    assert_eq!(w.n(&running).await, 1, "the orphan INSERT is really there");
    resume(&w.ws).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn one_missing_row_stops_the_swap() {
    let w = world("loserow", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::LoseRow).await.unwrap();
    assert_eq!(w.settle().await, Phase::CheckFailed, "{}", w.reason());
    assert!(w.reason().contains("rows, the copy has"), "{}", w.reason());
    assert_eq!(w.ws.ch.text("SELECT sorting_key FROM system.tables WHERE database = 'w_test' AND name = 'UsageEvents'").await.unwrap(), "at, id");
    resume(&w.ws).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn an_abandoned_rollout_leaves_only_the_live_table() {
    let w = world("abandon", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::KillWorker).await.unwrap();
    assert!(abandon(&w.ws).await.is_err(), "not while it runs");
    assert_eq!(w.settle().await, Phase::Interrupted);
    abandon(&w.ws).await.unwrap();
    w.only_these_tables(&[]).await;
    w.nothing_lost_or_doubled().await;
    start(&w.ws, &by_account("UInt64"), decide(&[("misfit:units", "default")]), Fault::None).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    assert!(w.n("SELECT count() FROM UsageEvents WHERE units = 0").await > 0);
    w.nothing_lost_or_doubled().await;
}

/// SIGKILL again and again, wherever the rollout happens to be.
async fn chaos(name: &str, first: u64, every: u64) {
    let w = world(name, LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::None).await.unwrap();
    sleep(Duration::from_millis(first)).await;
    let mut kills = 0;
    while w.ws.run().unwrap().is_running() && kills < 8 {
        w.ws.server.kill().await;
        kills += 1;
        assert!(w.ws.ch.wait_up(Duration::from_secs(20)).await);
        sleep(Duration::from_millis(every)).await;
    }
    assert_eq!(w.settle().await, Phase::Done, "{} after {kills} kills\n{}", w.reason(), w.journal());
    assert!(kills > 0);
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn survives_kills_early() {
    chaos("chaos1", 30, 430).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn survives_kills_often() {
    chaos("chaos2", 170, 610).await;
}

/// ClickHouse can bring moved staging rows back after a kill. Moving those again would double them.
#[tokio::test(flavor = "multi_thread")]
async fn survives_a_kill_during_every_move() {
    let w = world("chaos4", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::None).await.unwrap();
    let staged = || w.ws.run().unwrap().entries().iter().filter(|e| e.state == "staged").count();
    for nth in 1..=5 {
        while staged() < nth && w.ws.run().unwrap().is_running() {
            sleep(Duration::from_micros(100)).await;
        }
        w.ws.server.kill().await;
        assert!(w.ws.ch.wait_up(Duration::from_secs(20)).await);
    }
    assert_eq!(w.settle().await, Phase::Done, "{}\n{}", w.reason(), w.journal());
    assert!(w.journal().contains("moves had gone through before the crash"), "{}", w.journal());
    w.nothing_lost_or_doubled().await;
}

/// The retry compares row contents and does not rely on ClickHouse's insert tokens.
#[tokio::test(flavor = "multi_thread")]
async fn the_feed_stores_each_event_once_whatever_is_killed() {
    let w = world("feed", LIVE).await;
    for i in 0..15u64 {
        sleep(Duration::from_millis(40 + i * 37 % 330)).await;
        w.ws.server.kill().await;
        assert!(w.ws.ch.wait_up(Duration::from_secs(20)).await);
    }
    w.ws.seen.store(rollout::workspace::now(), Ordering::Relaxed);
    sleep(Duration::from_secs(3)).await;
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_kill_by_one_visitor_is_no_error_for_another() {
    let w = world("others", LIVE).await;
    let to = rollout::model::parse(&by_account("UInt64")).unwrap();
    for i in 0..8 {
        let server = w.ws.server.clone();
        let kill = tokio::spawn(async move {
            sleep(Duration::from_millis(i * 7)).await;
            server.kill().await;
        });
        w.ws.plan(&to, &Decisions::new()).await.unwrap();
        kill.await.unwrap();
        assert!(w.ws.ch.wait_up(Duration::from_secs(20)).await);
    }
}

/// Kills aimed at the two moments where writes are held.
#[tokio::test(flavor = "multi_thread")]
async fn survives_a_kill_inside_the_cut_and_inside_the_swap() {
    let w = world("chaos3", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::None).await.unwrap();
    for step in ["cut", "swap"] {
        let started = || w.ws.run().unwrap().entries().iter().any(|e| e.step == step && e.state == "start");
        while !started() {
            sleep(Duration::from_millis(1)).await;
        }
        sleep(Duration::from_millis(4)).await;
        w.ws.server.kill().await;
        assert!(w.ws.ch.wait_up(Duration::from_secs(20)).await);
    }
    assert_eq!(w.settle().await, Phase::Done, "{}\n{}", w.reason(), w.journal());
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_rename_keeps_the_values_and_a_drop_keeps_an_old_copy() {
    let w = world("rename", LIVE).await;
    let eu = w.n("SELECT count() FROM UsageEvents WHERE region = 'eu-west' AND id <= 240000").await;
    let to = LIVE.replace("region:", "dataRegion:").replace("  units: string;\n", "  plan: WithDefault<string, \"free\">;\n  tier?: UInt8;\n");
    let d = decide(&[("rename:region", "rename"), ("rename:units", "separate"), ("drop:units", "drop")]);
    start(&w.ws, &to, d, Fault::None).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    assert_eq!(w.n("SELECT count() FROM UsageEvents WHERE dataRegion = 'eu-west' AND id <= 240000").await, eu);
    assert_eq!(w.n("SELECT count() FROM UsageEvents WHERE plan = 'free' AND tier IS NULL AND id <= 240000").await, 240_000);
    assert!(w.n("SELECT count() FROM UsageEvents__before WHERE units != ''").await > 239_000);
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn what_the_plan_warns_about_is_what_clickhouse_does() {
    let w = world("naive", LIVE).await;
    let ch = &w.ws.ch;
    ch.run("CREATE TABLE copy AS UsageEvents").await.unwrap();
    ch.run("INSERT INTO copy SELECT * FROM UsageEvents").await.unwrap();
    let _ = ch.ask("ALTER TABLE copy MODIFY COLUMN units UInt64", &[("mutations_sync", "0")]).await;
    assert!(ch.run("SELECT sum(units) FROM copy").await.is_err(), "a stuck MODIFY breaks reads of the column");
    assert!(w.n("SELECT count() FROM system.mutations WHERE table = 'copy' AND NOT is_done").await > 0);
    assert!(ch.run("ALTER TABLE copy MODIFY ORDER BY (accountId, at)").await.is_err());

    for (ty, value, stored) in [("Int64", "-1", "18446744073709551615"), ("Decimal(10, 2)", "7.25", "7")] {
        ch.run(&format!("CREATE OR REPLACE TABLE quiet (k UInt8, v {ty}) ENGINE = MergeTree ORDER BY k")).await.unwrap();
        ch.run(&format!("INSERT INTO quiet SELECT 1, {value}")).await.unwrap();
        ch.ask("ALTER TABLE quiet MODIFY COLUMN v UInt64", &[("mutations_sync", "1")]).await.unwrap();
        assert_eq!(ch.text("SELECT toString(v) FROM quiet").await.unwrap(), stored);
        assert_eq!(ch.text(&format!("SELECT toString(CAST(CAST({value}, '{ty}'), 'UInt64'))")).await.unwrap(), stored, "CAST predicts it");
    }

    for (value, ty, stored) in [("300", "UInt8", "44"), ("2026-02-30 00:00:00", "DateTime", "2026-03-02 00:00:00")] {
        ch.run("CREATE OR REPLACE TABLE quiet (k UInt8, v String) ENGINE = MergeTree ORDER BY k").await.unwrap();
        ch.run(&format!("INSERT INTO quiet SELECT 1, '{value}'")).await.unwrap();
        ch.ask(&format!("ALTER TABLE quiet MODIFY COLUMN v {ty}"), &[("mutations_sync", "1")]).await.unwrap();
        assert_eq!(ch.text("SELECT toString(v) FROM quiet").await.unwrap(), stored, "{value} is changed without an error");
    }

    let _quiet = w.ws.gate.enter().await;
    ch.run("ALTER TABLE UsageEvents RENAME COLUMN event TO kind").await.unwrap();
    let insert = ch.run("INSERT INTO UsageEvents (id, at) VALUES (1, now())").await;
    assert!(insert.is_err(), "renaming a column the rollup reads breaks inserts");
}

#[tokio::test(flavor = "multi_thread")]
async fn a_value_only_fits_when_nothing_of_it_is_lost() {
    use rollout::model::parse;
    use rollout::sqlgen::map;
    let w = world("casts", LIVE).await;
    let cases = [
        ("string", "UInt64", "'12'", true),
        ("string", "UInt64", "'1,024'", false),
        ("string", "UInt64", "''", false),
        ("string", "UInt8", "'256'", false),
        ("string", "Decimal<10, 2>", "'12.50'", true),
        ("string", "Decimal<10, 2>", "'12.555'", false),
        ("string", "Decimal<10, 2>", "'99999999'", true),
        ("string", "Decimal<10, 2>", "'100000000'", false),
        ("string", "Decimal<10, 2>", "'1e60'", false),
        ("string", "DateTime", "'2026-02-30 00:00:00'", false),
        ("string", "DateTime", "'2026-02-28 10:00:00'", true),
        ("Float64", "Decimal<10, 2>", "1.1", true),
        ("Float64", "Decimal<10, 2>", "1.005", false),
        ("Float64", "UInt32", "1.5", false),
        ("Decimal<10, 2>", "UInt8", "7", true),
        ("Decimal<10, 2>", "UInt8", "7.25", false),
        ("Decimal<10, 2>", "UInt8", "300", false),
        ("Int64", "UInt64", "-1", false),
        ("UInt8", "boolean", "1", true),
        ("UInt8", "boolean", "2", false),
        ("string | null", "string", "NULL", false),
        ("string | null", "UInt8 | null", "NULL", true),
        ("string | null", "UInt8 | null", "'x'", false),
        ("LowCardinality<string>", "UInt8", "'5'", true),
    ];
    let model = |t: &str| parse(&format!("interface R {{ k: UInt8; v: {t} }} const T = new OlapTable<R>(\"T\", {{ orderByFields: [\"k\"] }});")).unwrap();
    for (from, to, value, fits) in cases {
        let (a, b) = (model(from), model(to));
        let m = map(&a, &b, &Decisions::new()).remove(1);
        let sql = format!("SELECT toUInt8(ifNull({}, 0)) FROM (SELECT CAST({value}, '{}') AS v) AS s", m.misfit.unwrap(), a.columns[1].sql_type());
        assert_eq!(w.n(&sql).await == 0, fits, "{value} from {from} to {to}");
    }
}

#[tokio::test(flavor = "multi_thread")]
async fn a_default_that_does_not_fit_is_refused() {
    let w = world("defaults", LIVE).await;
    for (ty, ok) in [
        ("UInt8, 300", false),
        ("UInt8, 200", true),
        ("UInt8, \"many\"", false),
        ("Decimal<10, 2>, 1.239", false),
        ("Decimal<10, 2>, 1.23", true),
        ("DateTime, \"2026-02-30\"", false),
        ("DateTime, \"2026-02-28\"", true),
        ("boolean, true", true),
        ("Float64, 1.5", true),
        ("string, \"\"", true),
    ] {
        let to = rollout::model::parse(&LIVE.replace("units: string;", &format!("units: string; extra: WithDefault<{ty}>;"))).unwrap();
        let plan = w.ws.plan(&to, &Decisions::new()).await;
        assert_eq!(plan.is_ok(), ok, "{ty}: {:?}", plan.err());
    }
}

/// One row lost and another one doubled leave the row count as it was.
#[tokio::test(flavor = "multi_thread")]
async fn a_lost_row_and_a_doubled_row_do_not_cancel_out() {
    let w = world("cancel", LIVE).await;
    w.ws.refresh_totals().await.unwrap();
    let t = w.ws.totals();
    assert_eq!((t.missing, t.doubled), (0, 0));
    w.ws.ch.run("INSERT INTO UsageEvents SELECT * FROM UsageEvents WHERE id = 5").await.unwrap();
    w.ws.ch.ask("ALTER TABLE UsageEvents DELETE WHERE id = 7", &[("mutations_sync", "1")]).await.unwrap();
    w.ws.refresh_totals().await.unwrap();
    let t = w.ws.totals();
    assert_eq!((t.missing, t.doubled), (1, 1));
}

#[tokio::test(flavor = "multi_thread")]
async fn a_lost_row_stops_the_swap_even_when_the_database_died_too() {
    let w = world("loserowkill", LIVE).await;
    start(&w.ws, &by_account("UInt64"), decide(&ASIDE), Fault::LoseRow).await.unwrap();
    while !w.ws.run().unwrap().entries().iter().any(|e| e.state == "staged") {
        sleep(Duration::from_millis(5)).await;
    }
    w.ws.server.kill().await;
    assert_eq!(w.settle().await, Phase::CheckFailed, "{}\n{}", w.reason(), w.journal());
    resume(&w.ws).await.unwrap();
    assert_eq!(w.settle().await, Phase::Done, "{}", w.reason());
    w.nothing_lost_or_doubled().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_model_that_cannot_be_filled_leaves_the_old_table_in_place() {
    let bin = std::env::var("CLICKHOUSE_BIN").unwrap_or("clickhouse".into());
    let dir = std::env::temp_dir().join(format!("rollout-test-{}-keep", std::process::id()));
    let all = rollout::workspace::Workspaces::new(Server::start(bin.as_ref(), &dir).await.unwrap(), LIVE, 2);
    let db = all.get("aa").await.unwrap().db.clone();
    let e = all.replace("aa", Some(&LIVE.replace("toYYYYMM(", "toYYYYMMDD("))).await.err().unwrap();
    assert!(e.contains("more than 100 partitions") && !e.contains("ClickHouse error"), "{e}");
    assert_eq!(all.get("aa").await.unwrap().db, db);
    let left = all.server.ch.number("SELECT count() FROM system.databases WHERE name LIKE 'w\\_%'").await.unwrap();
    assert_eq!(left, 1, "nothing of the failed try stays behind");
    all.replace("aa", None).await.unwrap();
    let left = all.server.ch.number("SELECT count() FROM system.databases WHERE name LIKE 'w\\_%'").await.unwrap();
    assert_eq!(left, 1);
    let _ = std::fs::remove_dir_all(&dir);
}
