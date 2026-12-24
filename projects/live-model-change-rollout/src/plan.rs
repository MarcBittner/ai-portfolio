//! Decides how a model change may reach a table that holds rows and keeps receiving them.
//! Pure: everything it needs to know about the live table arrives in `Facts`.
use crate::model::{quote, Model};
use crate::sqlgen::{convertible, widens, Diff, Script};
use serde::Serialize;
use std::collections::{BTreeMap, HashMap};

pub type Decisions = BTreeMap<String, String>;

/// ClickHouse refuses an insert that touches more partitions than this (max_partitions_per_insert_block).
pub const MAX_PARTITIONS: u64 = 100;

#[derive(Clone, Debug, Default, Serialize)]
pub struct Misfit {
    pub count: u64,
    pub samples: Vec<Sample>,
}

#[derive(Clone, Debug, Default, Serialize)]
pub struct Sample {
    pub value: String,
    pub count: u64,
    /// What a plain MODIFY COLUMN would store. None when it would stop here with an error.
    pub plain: Option<String>,
}

#[derive(Clone, Debug, Default, Serialize)]
pub struct Facts {
    pub rows: u64,
    pub bytes: u64,
    pub free_bytes: u64,
    /// By new column name: rows whose old value does not fit the new type.
    pub misfits: HashMap<String, Misfit>,
    /// By old column name: rows with something in a column that would go away.
    pub filled: HashMap<String, u64>,
    pub partitions_after: u64,
    pub rollup: Option<Rollup>,
    pub months: Vec<String>,
}

#[derive(Clone, Debug, Serialize)]
pub struct Rollup {
    pub name: String,
    pub reads: Vec<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Route {
    Nothing,
    InPlace,
    Rebuild,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    Ready,
    Decide,
    Blocked,
}

#[derive(Clone, Debug, Serialize)]
pub struct Change {
    pub title: String,
    pub why: String,
    pub route: Route,
}

#[derive(Clone, Debug, Serialize)]
pub struct Choice {
    pub value: String,
    pub label: String,
    pub effect: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Question {
    pub id: String,
    pub title: String,
    pub detail: String,
    pub samples: Vec<Sample>,
    pub options: Vec<Choice>,
    pub chosen: Option<String>,
}

#[derive(Clone, Debug, Serialize)]
pub struct Blocker {
    pub title: String,
    pub fix: String,
}

/// What applying the diff as written would do.
#[derive(Clone, Debug, Serialize)]
pub struct Naive {
    pub sql: String,
    pub effect: String,
    pub rows_lost: u64,
}

#[derive(Clone, Debug, Serialize)]
pub struct Step {
    pub key: String,
    pub title: String,
    pub detail: String,
    pub sql: Vec<String>,
    pub holds_writes: bool,
}

#[derive(Clone, Debug, Serialize)]
pub struct Plan {
    pub route: Route,
    pub status: Status,
    pub headline: String,
    pub changes: Vec<Change>,
    pub questions: Vec<Question>,
    pub blockers: Vec<Blocker>,
    pub naive: Vec<Naive>,
    pub steps: Vec<Step>,
}

pub fn thousands(n: u64) -> String {
    let s = n.to_string();
    let mut out = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i).is_multiple_of(3) {
            out.push(',');
        }
        out.push(c);
    }
    out
}

fn rows(n: u64) -> String {
    format!("{} row{}", thousands(n), if n == 1 { "" } else { "s" })
}

fn choice(value: &str, label: impl Into<String>, effect: impl Into<String>) -> Choice {
    Choice { value: value.into(), label: label.into(), effect: effect.into() }
}

struct Draft<'a> {
    from: &'a Model,
    to: &'a Model,
    facts: &'a Facts,
    d: &'a Decisions,
    changes: Vec<Change>,
    questions: Vec<Question>,
    blockers: Vec<Blocker>,
    naive: Vec<Naive>,
}

impl Draft<'_> {
    fn change(&mut self, route: Route, title: String, why: impl Into<String>) {
        self.changes.push(Change { title, why: why.into(), route });
    }

    fn block(&mut self, title: String, fix: impl Into<String>) {
        self.blockers.push(Blocker { title, fix: fix.into() });
    }

    fn ask(&mut self, id: String, title: String, detail: String, samples: Vec<Sample>, options: Vec<Choice>) {
        let chosen = self.d.get(&id).filter(|v| options.iter().any(|o| o.value == **v)).cloned();
        self.questions.push(Question { id, title, detail, samples, options, chosen });
    }

    fn rollup_reads(&mut self, column: &str, what: &str) {
        let Some(r) = self.facts.rollup.as_ref().filter(|r| r.reads.iter().any(|c| c == column)) else { return };
        let title = format!("{} reads {column}, so it cannot be {what}", r.name);
        self.block(
            title,
            format!("The rollup runs inside every insert. With {column} gone, each insert into {} fails. Add the new column next to {column}, move the rollup to it, and remove {column} in a later change.", self.from.table),
        );
    }

    fn keys(&mut self, diff: &Diff) -> bool {
        let now = |name: &String| diff.renamed.iter().find(|(o, _)| o.name == *name).map_or(name.clone(), |(_, n)| n.name.clone());
        let mut rebuild = false;
        let old: Vec<String> = self.from.order_by.iter().map(now).collect();
        if old != self.to.order_by {
            let title = format!("Sort order {} becomes {}", self.from.order_sql(), self.to.order_sql()).replace('`', "");
            let tail = self.to.order_by.strip_prefix(old.as_slice());
            let only_new = tail.is_some_and(|t| t.iter().all(|c| diff.added.iter().any(|a| a.name == *c && a.default.is_none())));
            if only_new {
                self.change(Route::InPlace, title, "Only a column added by this same change joins at the end, so the rows on disk are already in this order.");
            } else {
                rebuild = true;
                self.change(Route::Rebuild, title, "The rows are stored in this order. ClickHouse cannot re-sort a table where it stands.");
            }
        }
        let part = |m: &Model| m.partition.as_ref().map_or("none".to_string(), |p| p.sql());
        let same = match (&self.from.partition, &self.to.partition) {
            (Some(a), Some(b)) => a.func == b.func && now(&a.column) == b.column,
            (a, b) => a == b,
        };
        if !same {
            rebuild = true;
            self.change(
                Route::Rebuild,
                format!("Partition {} becomes {}", part(self.from), part(self.to)).replace('`', ""),
                "A partition is a folder of rows on disk. Every row has to move.",
            );
        }
        rebuild
    }

    fn renames(&mut self, diff: &Diff) -> bool {
        let mut rebuild = false;
        let table = quote(&self.from.table);
        for (old, new) in &diff.maybe_renamed {
            let filled = self.facts.filled.get(old).copied().unwrap_or(0);
            self.ask(
                format!("rename:{old}"),
                format!("Is {new} the new name of {old}?"),
                format!("The diff only shows one column gone and one added. {} have a value in {old}.", rows(filled)),
                vec![],
                vec![
                    choice("rename", "Yes, rename it", "The values stay."),
                    choice("separate", "No, a different column", format!("{new} starts empty and {old} is dropped.")),
                ],
            );
        }
        for (old, new) in &diff.renamed {
            let filled = self.facts.filled.get(&old.name).copied().unwrap_or(0);
            self.rollup_reads(&old.name, "renamed");
            let key = self.from.is_key(&old.name);
            let retyped = old.sql_type() != new.sql_type() || old.default != new.default;
            rebuild |= key || retyped;
            let (route, why) = match (key, retyped) {
                (true, _) => (Route::Rebuild, "It is part of the sort order or the partition, where ClickHouse refuses a rename."),
                (_, true) => (Route::Rebuild, "It is renamed and changed at once, which one ALTER cannot do."),
                _ => (Route::InPlace, "Only the name changes. No row is touched."),
            };
            self.change(route, format!("{} is renamed to {}", old.name, new.name), why);
            self.naive.push(Naive {
                sql: format!("ALTER TABLE {table} DROP COLUMN {}, ADD COLUMN {}", quote(&old.name), new.definition()),
                effect: format!(
                    "Deletes {} of {}. {} starts empty.",
                    if filled == 1 { "1 value".into() } else { format!("{} values", thousands(filled)) },
                    old.name,
                    new.name
                ),
                rows_lost: 0,
            });
        }
        rebuild
    }

    fn drops(&mut self, diff: &Diff) -> bool {
        let mut rebuild = false;
        for old in &diff.dropped {
            self.rollup_reads(&old.name, "dropped");
            let key = self.from.is_key(&old.name);
            rebuild |= key;
            let (route, why) = if key {
                (Route::Rebuild, "It is part of the sort order or the partition, so it cannot be dropped in place.")
            } else {
                (Route::InPlace, "The column's files are deleted. The old copy keeps them until the next rollout.")
            };
            self.change(route, format!("{} is dropped", old.name), why);
            let filled = self.facts.filled.get(&old.name).copied().unwrap_or(0);
            if filled > 0 {
                self.ask(
                    format!("drop:{}", old.name),
                    format!("Drop {} for good?", old.name),
                    format!("{} have a value in it. To keep it, put the field back in the model.", rows(filled)),
                    vec![],
                    vec![choice("drop", format!("Drop {}", old.name), "It stays readable in the old copy until the next rollout.")],
                );
            }
        }
        rebuild
    }

    fn types(&mut self, diff: &Diff) -> bool {
        let mut rebuild = false;
        let table = quote(&self.from.table);
        for (old, new) in diff.pairs() {
            if old.sql_type() == new.sql_type() {
                if old.default != new.default && old.name == new.name {
                    self.change(Route::InPlace, format!("{} gets another default", new.name), "It counts for new rows. Stored values stay as they are.");
                }
                continue;
            }
            let title = format!("{}: {} becomes {}", new.name, old.sql_type(), new.sql_type());
            if !convertible(old, new) {
                self.block(
                    format!("{} cannot become {}", old.sql_type(), new.sql_type()),
                    format!("There is no meaning for this conversion. Add a new column next to {}.", old.name),
                );
                continue;
            }
            let key = self.from.is_key(&old.name) || self.to.is_key(&new.name);
            if widens(old, new) {
                rebuild |= key;
                let (route, why) = if key {
                    (Route::Rebuild, "Every value fits, but it is part of the sort order or the partition, which cannot change type in place.")
                } else {
                    (Route::InPlace, "Every possible value fits. ClickHouse rewrites this one column in the background.")
                };
                self.change(route, title, why);
                continue;
            }
            rebuild = true;
            self.rollup_reads(&old.name, "given a type that some values may not fit");
            self.change(
                Route::Rebuild,
                title,
                "Some values may not fit, now or in the next insert. They have to be caught one by one, not halfway through a rewrite.",
            );
            let m = self.facts.misfits.get(&new.name).cloned().unwrap_or_default();
            let effect = plain_effect(&m, &new.name);
            self.naive.push(Naive { sql: format!("ALTER TABLE {table} MODIFY COLUMN {}", new.definition()), effect, rows_lost: 0 });
            if m.count == 0 {
                continue;
            }
            let mut options = vec![choice(
                "set_aside",
                "Set the rows aside",
                "They move to a table of their own, with the original values and the reason. New ones that arrive go there too.",
            )];
            if new.nullable {
                options.push(choice("null", "Store NULL", "The row stays, without this value."));
            }
            // Without a default, a column that can be empty has nothing to store but NULL.
            if !new.nullable || new.default.is_some() {
                let effect = "The row stays. Nobody can tell these from real values later.";
                options.push(choice("default", format!("Store {}", new.fill_text()), effect));
            }
            self.ask(
                format!("misfit:{}", new.name),
                format!("{} do not fit {} in {}. What happens to them?", rows(m.count), new.sql_type(), new.name),
                "Found by reading the live table just now.".into(),
                m.samples,
                options,
            );
        }
        rebuild
    }
}

pub fn build(from: &Model, to: &Model, facts: &Facts, d: &Decisions) -> Plan {
    let diff = Diff::new(from, to, d);
    let mut p = Draft { from, to, facts, d, changes: vec![], questions: vec![], blockers: vec![], naive: vec![] };
    if from.table != to.table {
        p.block(
            format!("{} is another table", to.table),
            format!(
                "A rollout of this would create a new, empty table, and the {} would stay behind in {}. To change this table, keep its name. To try a table of your own, press Make this the live table first and then edit it.",
                rows(facts.rows),
                from.table
            ),
        );
        let headline = headline(Route::Nothing, Status::Blocked, 0, facts);
        return Plan {
            route: Route::Nothing,
            status: Status::Blocked,
            headline,
            changes: vec![],
            questions: vec![],
            blockers: p.blockers,
            naive: vec![],
            steps: vec![],
        };
    }
    let mut rebuild = p.keys(&diff);
    if rebuild {
        p.naive.push(Naive {
            sql: format!("DROP TABLE {0};\nCREATE TABLE {0} (...) ORDER BY {1}", quote(&from.table), to.order_sql()),
            effect: format!("Deletes {}. The new table starts empty.", rows(facts.rows)),
            rows_lost: facts.rows,
        });
    }
    rebuild |= p.renames(&diff);
    rebuild |= p.drops(&diff);
    for c in &diff.added {
        let fill = c.fill_text();
        let reads = if c.default.is_some() || c.nullable {
            format!("Rows already stored read as {fill}.")
        } else {
            format!("Rows already stored read as {fill}, which looks like a real value. Use a ? or a default if that matters.")
        };
        p.change(Route::InPlace, format!("{} is added", c.name), reads);
    }
    rebuild |= p.types(&diff);

    let route = match (p.changes.is_empty(), rebuild) {
        (true, _) => Route::Nothing,
        (_, true) => Route::Rebuild,
        _ => Route::InPlace,
    };
    if route == Route::Rebuild {
        if facts.partitions_after > MAX_PARTITIONS {
            p.block(
                format!("The new partition splits the rows over {} folders", thousands(facts.partitions_after)),
                format!("ClickHouse refuses an insert that touches more than {MAX_PARTITIONS}. Pick a coarser partition, such as toYYYYMM."),
            );
        }
        if facts.free_bytes < facts.bytes * 2 {
            p.block(
                "Not enough disk for a second copy".into(),
                format!("The table takes {} MB and merges need as much again, but only {} MB are free.", facts.bytes / 1_000_000, facts.free_bytes / 1_000_000),
            );
        }
    }
    let open = p.questions.iter().filter(|q| q.chosen.is_none()).count();
    let status = match (p.blockers.is_empty(), open) {
        (false, _) => Status::Blocked,
        (_, 0) => Status::Ready,
        _ => Status::Decide,
    };
    let headline = headline(route, status, open, facts);
    let steps = if status == Status::Blocked || route == Route::Nothing { vec![] } else { steps(from, to, facts, d, route) };
    Plan { route, status, headline, changes: p.changes, questions: p.questions, blockers: p.blockers, naive: p.naive, steps }
}

fn plain_effect(m: &Misfit, column: &str) -> String {
    if let Some(s) = m.samples.iter().find(|s| s.plain.is_none()) {
        let value = if s.value.is_empty() { "an empty text".into() } else { format!("\"{}\"", s.value) };
        return format!("Stops at values such as {value}. The change stays half done, and queries on {column} fail until someone kills the mutation.");
    }
    match m.samples.first() {
        Some(Sample { value, plain: Some(p), .. }) => {
            format!("Runs without an error and stores wrong values: {value} becomes {p}. {} are changed this way.", rows(m.count))
        }
        _ => "Works on today's rows. A value that does not fit can still arrive in the next insert.".into(),
    }
}

fn headline(route: Route, status: Status, open: usize, facts: &Facts) -> String {
    let n = rows(facts.rows);
    match (status, route) {
        (Status::Blocked, _) => "Do not roll this out".into(),
        (_, Route::Nothing) => "Nothing to roll out: the model matches the live table".into(),
        (Status::Decide, Route::Rebuild) => format!("Needs a rebuild of {n}, and {open} answer{} from you first", if open == 1 { "" } else { "s" }),
        (Status::Decide, _) => format!("Safe in place once you answer {open} question{}", if open == 1 { "" } else { "s" }),
        (_, Route::Rebuild) => format!("Ready: rebuild {n} next to the live table, then swap"),
        (_, Route::InPlace) => "Ready: safe to change in place".into(),
    }
}

fn steps(from: &Model, to: &Model, facts: &Facts, d: &Decisions, route: Route) -> Vec<Step> {
    let s = Script::new(from, to, d, 0);
    let n = Script::new(from, to, d, 0).names;
    let step = |key: &str, title: &str, detail: &str, sql: Vec<String>, holds_writes| Step {
        key: key.into(),
        title: title.into(),
        detail: detail.into(),
        sql: sql.into_iter().map(|q| q.replace("_v0", "")).collect(),
        holds_writes,
    };
    let clone = |to: &str, from: &str| {
        vec![format!("CREATE TABLE {0} AS {1}", quote(to), quote(from)), format!("ALTER TABLE {} ATTACH PARTITION ... FROM {}", quote(to), quote(from))]
    };
    if route == Route::InPlace {
        return vec![
            step(
                "alter",
                "Change the table",
                "Keeps a hard-linked copy of the old table, then one ALTER: ClickHouse takes all of it or none.",
                [clone(&n.before, &n.live), vec![s.alter(d)]].concat(),
                true,
            ),
            step(
                "settle",
                "Wait for the background rewrite",
                "Watches the mutation and reports its error instead of leaving it stuck.",
                vec!["SELECT ... FROM system.mutations WHERE NOT is_done".into()],
                false,
            ),
        ];
    }
    let aside = s.sets_aside();
    let mut prepare = vec![s.create_next(), s.create_stage()];
    let mut cut = vec![s.view_next()];
    let mut copy = vec![s.copy_month("..."), s.merge_stage()];
    if aside {
        prepare.extend([s.create_aside(&n.aside), s.create_aside(&n.aside_stage)]);
        cut.push(s.view_aside());
        copy.push(s.copy_aside("..."));
    }
    cut.extend(clone(&n.snap, &n.live));
    copy.push(format!("ALTER TABLE {} MOVE PARTITION ... TO TABLE {}", quote(&n.stage), quote(&n.next)));
    let count = facts.months.len();
    vec![
        step("prepare", "Create the new table next to the live one", "Nothing reads or writes it yet.", prepare, false),
        step(
            "cut",
            "Draw the line between old rows and new rows",
            "Writes wait in the buffer for a moment. From here every insert reaches both tables, and a hard-linked snapshot holds everything before it.",
            cut,
            true,
        ),
        step(
            "copy",
            &format!("Copy the snapshot, {count} partition{}", if count == 1 { "" } else { "s" }),
            "Each one is copied to a staging table, compared, and moved over in one go. A copy that dies halfway never reaches the new table.",
            copy,
            false,
        ),
        step(
            "check",
            "Compare every row",
            "Row count and fingerprint of each partition, old against new, on frozen copies while writes go on.",
            vec![s.expected(&n.check_old, None), s.actual(&n.check_new)],
            false,
        ),
        step(
            "swap",
            "Swap the two tables",
            "Writes wait again. The counts must agree to the row, or nothing is swapped.",
            vec![
                format!("DROP VIEW {}", quote(&n.to_next)),
                format!("EXCHANGE TABLES {} AND {}", quote(&n.live), quote(&n.next)),
                format!("RENAME TABLE {} TO {}", quote(&n.next), quote(&n.before)),
            ],
            true,
        ),
        step("clean", "Clear up", "The old table stays as a copy until the next rollout.", vec![format!("DROP TABLE {}", quote(&n.snap))], false),
    ]
}
