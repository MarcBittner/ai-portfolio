//! Every statement of a rollout is written here, once: the plan shows them and the worker runs them.
use crate::model::{literal, quote, Base, Column, Model};
use crate::plan::Decisions;

/// How two versions of a model line up, column by column.
pub struct Diff {
    pub added: Vec<Column>,
    pub dropped: Vec<Column>,
    pub renamed: Vec<(Column, Column)>,
    pub kept: Vec<(Column, Column)>,
    /// Old and new names that look like one column renamed. A diff alone cannot tell.
    pub maybe_renamed: Vec<(String, String)>,
}

impl Diff {
    pub fn new(from: &Model, to: &Model, d: &Decisions) -> Diff {
        let mut added: Vec<Column> = to.columns.iter().filter(|c| from.column(&c.name).is_none()).cloned().collect();
        let mut dropped = vec![];
        let (mut renamed, mut maybe_renamed) = (vec![], vec![]);
        for old in from.columns.iter().filter(|c| to.column(&c.name).is_none()) {
            let place = |cols: &[Column], name: &str| cols.iter().position(|c| c.name == name);
            let twin = added
                .iter()
                .position(|n| n.base == old.base)
                .or_else(|| added.iter().position(|n| place(&from.columns, &old.name) == place(&to.columns, &n.name)));
            let Some(i) = twin else {
                dropped.push(old.clone());
                continue;
            };
            maybe_renamed.push((old.name.clone(), added[i].name.clone()));
            if d.get(&format!("rename:{}", old.name)).is_some_and(|v| v == "separate") {
                dropped.push(old.clone());
            } else {
                renamed.push((old.clone(), added.remove(i)));
            }
        }
        let kept = to.columns.iter().filter_map(|n| from.column(&n.name).map(|o| (o.clone(), n.clone()))).collect();
        Diff { added, dropped, renamed, kept, maybe_renamed }
    }
    pub fn pairs(&self) -> impl Iterator<Item = &(Column, Column)> {
        self.kept.iter().chain(&self.renamed)
    }
}

/// True when every possible old value has the same meaning in the new type.
pub fn widens(from: &Column, to: &Column) -> bool {
    if from.nullable && !to.nullable {
        return false;
    }
    use Base::*;
    match (from.base, to.base) {
        (a, b) if a == b => true,
        (_, Str | LowCard) => true,
        (UInt(a), UInt(b)) | (Int(a), Int(b)) | (Float(a), Float(b)) => b >= a,
        (UInt(a), Int(b)) => b > a,
        (UInt(a) | Int(a), Float(64)) => a <= 32,
        (Decimal(p, s), Decimal(q, t)) => t >= s && q - t >= p - s,
        _ => false,
    }
}

pub fn convertible(from: &Column, to: &Column) -> bool {
    use Base::*;
    match (from.base, to.base) {
        (a, b) if a == b => true,
        (Str | LowCard, _) | (_, Str | LowCard) => true,
        (DateTime, UInt(_) | Int(_)) | (UInt(_) | Int(_), DateTime) => true,
        (DateTime, _) | (_, DateTime) => false,
        _ => true,
    }
}

/// The old value in the new type, or NULL when it does not fit without losing something.
fn fitted(src: &str, from: &Column, to: &Column) -> String {
    if from.base == to.base {
        return src.to_string();
    }
    let text = format!("toString({src})");
    if to.base.is_text() {
        return text;
    }
    // A Decimal cast straight to an integer is cut off without an error, so it goes through text.
    let value = if matches!(from.base, Base::LowCard | Base::Decimal(..)) { &text } else { src };
    let cast = format!("accurateCastOrNull({value}, '{}')", to.base.sql());
    match to.base {
        // ClickHouse cuts '12.555' to 12.55 for a Decimal(_, 2) and says nothing.
        Base::Decimal(p, s) => {
            let wide = format!("accurateCastOrNull({text}, 'Decimal(38, 12)')");
            let limit = format!("toDecimal128('1{}', 0)", "0".repeat((p - s) as usize));
            format!("if({wide} = {cast} AND abs({wide}) < {limit}, {cast}, NULL)")
        }
        // '2026-02-30' becomes 2 March without an error, so the text has to read back the same.
        Base::DateTime if from.base.is_text() => {
            format!("if(length({text}) IN (10, 19) AND startsWith(toString({cast}), {text}), {cast}, NULL)")
        }
        Base::Bool if !from.base.is_text() => format!("if({src} IN (0, 1), {cast}, NULL)"),
        _ => cast,
    }
}

/// NULL when the default of a column is not a value of its type. CAST alone would store 300 as 44.
pub fn default_value(c: &Column) -> Option<String> {
    let text = Column { name: c.name.clone(), base: Base::Str, nullable: false, default: None };
    c.default.as_ref().map(|v| fitted(&literal(v), &text, c))
}

pub struct Mapped {
    pub target: Column,
    /// Value for the new table.
    pub expr: String,
    /// True for a row whose old value does not fit. None when that cannot happen.
    pub misfit: Option<String>,
    pub source: Option<Column>,
    pub set_aside: bool,
}

pub fn map(from: &Model, to: &Model, d: &Decisions) -> Vec<Mapped> {
    let diff = Diff::new(from, to, d);
    to.columns
        .iter()
        .map(|target| {
            let Some((old, _)) = diff.pairs().find(|(_, n)| n.name == target.name) else {
                return Mapped { target: target.clone(), expr: target.fill(), misfit: None, source: None, set_aside: false };
            };
            // The alias `s` matters: a bare name would pick up the converted value of the same name
            // from the SELECT list, and the WHERE below would then never see a bad one.
            let src = format!("s.{}", quote(&old.name));
            let value = fitted(&src, old, target);
            let can_fail = !widens(old, target);
            let misfit =
                can_fail.then(
                    || {
                        if old.nullable && target.nullable {
                            format!("({src} IS NOT NULL AND {value} IS NULL)")
                        } else {
                            format!("({value} IS NULL)")
                        }
                    },
                );
            let rule = d.get(&format!("misfit:{}", target.name)).map(String::as_str);
            let set_aside = can_fail && !matches!(rule, Some("default" | "null"));
            let expr = match rule {
                _ if !can_fail || (rule == Some("null") && target.nullable) => value,
                Some("default") => format!("ifNull({value}, {})", target.fill()),
                _ if target.nullable => value,
                _ => format!("assumeNotNull({value})"),
            };
            Mapped { target: target.clone(), expr, misfit, source: Some(old.clone()), set_aside }
        })
        .collect()
}

/// The names a rollout uses next to the live table.
#[derive(Clone)]
pub struct Names {
    pub live: String,
    pub next: String,
    pub stage: String,
    pub snap: String,
    pub before: String,
    pub aside: String,
    pub aside_stage: String,
    pub to_next: String,
    pub to_aside: String,
    pub check_old: String,
    pub check_new: String,
}

impl Names {
    pub fn new(table: &str, version: u32) -> Names {
        let n = |s: &str| format!("{table}__{s}");
        Names {
            live: table.into(),
            next: n("next"),
            stage: n("stage"),
            snap: n("snapshot"),
            before: n("before"),
            aside: n(&format!("set_aside_v{version}")),
            aside_stage: n("set_aside_stage"),
            to_next: n("to_next"),
            to_aside: n("to_set_aside"),
            check_old: n("check_old"),
            check_new: n("check_new"),
        }
    }
}

pub struct Script<'a> {
    pub from: &'a Model,
    pub to: &'a Model,
    pub map: Vec<Mapped>,
    pub names: Names,
}

impl<'a> Script<'a> {
    pub fn new(from: &'a Model, to: &'a Model, d: &Decisions, version: u32) -> Script<'a> {
        Script { from, to, map: map(from, to, d), names: Names::new(&from.table, version) }
    }

    pub fn sets_aside(&self) -> bool {
        self.map.iter().any(|m| m.set_aside)
    }

    fn bad(&self) -> String {
        let all: Vec<_> = self.map.iter().filter(|m| m.set_aside).filter_map(|m| m.misfit.clone()).collect();
        if all.is_empty() {
            "0".into()
        } else {
            all.join(" OR ")
        }
    }

    fn fits(&self) -> String {
        if self.sets_aside() {
            format!("\nWHERE NOT ({})", self.bad())
        } else {
            String::new()
        }
    }

    fn select(&self, source: &str) -> String {
        let cols: Vec<_> = self.map.iter().map(|m| format!("  {} AS {}", m.expr, quote(&m.target.name))).collect();
        format!("SELECT\n{}\nFROM {source} AS s{}", cols.join(",\n"), self.fits())
    }

    fn select_aside(&self, source: &str, only: &str) -> String {
        let cols: Vec<_> = self.from.columns.iter().map(|c| format!("s.{0} AS {0}", quote(&c.name))).collect();
        let why: Vec<_> = self
            .map
            .iter()
            .filter(|m| m.set_aside)
            .filter_map(|m| {
                let reason = format!("{} does not fit {}", m.source.as_ref()?.name, m.target.sql_type());
                Some(format!("{}, {}", m.misfit.as_ref()?, literal(&reason)))
            })
            .collect();
        format!("SELECT {}, multiIf({}, '') AS `_reason`\nFROM {} AS s\nWHERE {only}({})", cols.join(", "), why.join(", "), source, self.bad())
    }

    /// Any one row, for the test of the check itself.
    pub fn lose_row(&self) -> String {
        let hash = self.to.row_hash();
        let next = quote(&self.names.next);
        format!("ALTER TABLE {next} DELETE WHERE {hash} = (SELECT min({hash}) FROM {next})")
    }

    pub fn create_next(&self) -> String {
        self.to.create_sql(&self.names.next)
    }

    pub fn merge_stage(&self) -> String {
        format!("OPTIMIZE TABLE {} FINAL", quote(&self.names.stage))
    }

    pub fn create_stage(&self) -> String {
        self.to.create_sql(&self.names.stage)
    }

    /// Puts a batch into the new tables if a crash stopped it after the live one. `rows` selects it.
    pub fn repair(&self, rows: &str) -> Vec<String> {
        let source = format!("({rows})");
        let missing = |m: &Model, select: String| {
            let (table, hash) = (quote(&m.table), m.row_hash());
            let cols: Vec<_> = m.columns.iter().map(|c| format!("CAST({0}, {1}) AS {0}", quote(&c.name), literal(&c.sql_type()))).collect();
            format!("INSERT INTO {table} SELECT * FROM (SELECT {} FROM ({select})) WHERE {hash} NOT IN (SELECT {hash} FROM {table})", cols.join(", "))
        };
        let next = Model { table: self.names.next.clone(), ..self.to.clone() };
        let mut all = vec![missing(&next, self.select(&source))];
        if self.sets_aside() {
            all.push(missing(&self.aside_model(&self.names.aside), self.select_aside(&source, "")));
        }
        all
    }

    fn aside_model(&self, name: &str) -> Model {
        let mut m = Model { table: name.into(), partition: None, ..self.from.clone() };
        m.columns.push(Column { name: "_reason".into(), base: Base::Str, nullable: false, default: None });
        m
    }

    pub fn create_aside(&self, name: &str) -> String {
        self.aside_model(name).create_sql(name)
    }

    pub fn view_next(&self) -> String {
        format!("CREATE MATERIALIZED VIEW {} TO {} AS {}", quote(&self.names.to_next), quote(&self.names.next), self.select(&quote(&self.names.live)))
    }

    pub fn view_aside(&self) -> String {
        format!(
            "CREATE MATERIALIZED VIEW {} TO {} AS {}",
            quote(&self.names.to_aside),
            quote(&self.names.aside),
            self.select_aside(&quote(&self.names.live), "")
        )
    }

    pub fn copy_month(&self, id: &str) -> String {
        let join = if self.sets_aside() { " AND" } else { "\nWHERE" };
        format!("INSERT INTO {}\n{}{join} s._partition_id = {}", quote(&self.names.stage), self.select(&quote(&self.names.snap)), literal(id))
    }

    pub fn copy_aside(&self, id: &str) -> String {
        let only = format!("s._partition_id = {} AND ", literal(id));
        format!("INSERT INTO {}\n{}", quote(&self.names.aside_stage), self.select_aside(&quote(&self.names.snap), &only))
    }

    /// Rows and an order-free fingerprint per new partition: as they should be, from the old rows.
    pub fn expected(&self, source: &str, id: Option<&str>) -> String {
        let only = id.map(|id| format!(" AND s._partition_id = {}", literal(id))).unwrap_or_default();
        let cols: Vec<_> = self.map.iter().map(|m| format!("CAST({}, {}) AS {}", m.expr, literal(&m.target.sql_type()), quote(&m.target.name))).collect();
        format!(
            "SELECT {} FROM (SELECT {} FROM {} AS s WHERE NOT ({}){only}) GROUP BY p ORDER BY p",
            self.fingerprint(),
            cols.join(", "),
            quote(source),
            self.bad()
        )
    }

    pub fn actual(&self, table: &str) -> String {
        format!("SELECT {} FROM {} GROUP BY p ORDER BY p", self.fingerprint(), quote(table))
    }

    fn fingerprint(&self) -> String {
        let part = self.to.partition.as_ref().map(|p| p.sql()).unwrap_or("'all rows'".into());
        format!("toString({part}) AS p, count(), toString(sum({})) ", self.to.row_hash())
    }

    /// One statement, so ClickHouse takes all of it or none of it.
    pub fn alter(&self, d: &Decisions) -> String {
        let diff = Diff::new(self.from, self.to, d);
        let mut parts = vec![];
        for (old, new) in &diff.renamed {
            parts.push(format!("RENAME COLUMN {} TO {}", quote(&old.name), quote(&new.name)));
        }
        for c in &diff.added {
            parts.push(format!("ADD COLUMN {}", c.definition()));
        }
        for (old, new) in diff.pairs() {
            if old.sql_type() != new.sql_type() || (new.default.is_some() && old.default != new.default) {
                // A column cannot be renamed and changed in one statement, so that pair is a rebuild.
                parts.push(format!("MODIFY COLUMN {}", new.definition()));
            } else if old.default.is_some() && new.default.is_none() {
                parts.push(format!("MODIFY COLUMN {} REMOVE DEFAULT", quote(&new.name)));
            }
        }
        for c in &diff.dropped {
            parts.push(format!("DROP COLUMN {}", quote(&c.name)));
        }
        if self.from.order_by != self.to.order_by {
            parts.push(format!("MODIFY ORDER BY {}", self.to.order_sql()));
        }
        format!("ALTER TABLE {}\n  {}", quote(&self.from.table), parts.join(",\n  "))
    }

    pub fn partitions_after(&self) -> Option<String> {
        let p = self.to.partition.as_ref()?;
        let m = self.map.iter().find(|m| m.target.name == p.column)?;
        Some(format!("SELECT uniqExact({}) FROM {} AS s WHERE NOT ({})", p.over(&format!("({})", m.expr)), quote(&self.from.table), self.bad()))
    }
}
