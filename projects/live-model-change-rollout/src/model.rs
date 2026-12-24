//! Reads the TypeScript data model into the table it describes.
//! Only the shapes listed in `Base` are accepted: anything else is an error with a line number,
//! because a type that is guessed at here becomes a wrong column in production.
use oxc_allocator::Allocator;
use oxc_ast::ast::{
    Argument, Declaration, Expression, ObjectPropertyKind, PropertyKey, Statement, TSLiteral, TSSignature, TSType, TSTypeName, VariableDeclaration,
};
use oxc_parser::Parser;
use oxc_span::{GetSpan, SourceType, Span};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Base {
    Str,
    LowCard,
    UInt(u8),
    Int(u8),
    Float(u8),
    Decimal(u8, u8),
    Bool,
    DateTime,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Column {
    pub name: String,
    pub base: Base,
    pub nullable: bool,
    pub default: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Partition {
    pub func: Option<String>,
    pub column: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Model {
    pub table: String,
    pub columns: Vec<Column>,
    pub order_by: Vec<String>,
    pub partition: Option<Partition>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct ModelError {
    pub line: usize,
    pub message: String,
}

pub const PARTITION_FUNCS: [&str; 4] = ["toYYYYMM", "toYYYYMMDD", "toMonday", "toYear"];
const MAX_SOURCE: usize = 20_000;
const MAX_COLUMNS: usize = 60;
const MAX_NESTING: usize = 60;
/// The parser calls itself for each level, also for a row of `!` or `new`, which no bracket shows.
/// Only the part that is used takes memory.
const PARSER_STACK: usize = 128 << 20;
/// ClickHouse adds the first ones to each table by itself: a field of that name would hide them,
/// and the copy picks its rows by `_partition_id`. The last one is the rollout's own.
const TAKEN: [&str; 13] = [
    "_part",
    "_part_index",
    "_part_offset",
    "_part_uuid",
    "_partition_id",
    "_partition_value",
    "_sample_factor",
    "_row_exists",
    "_block_number",
    "_block_offset",
    "_database",
    "_table",
    "_reason",
];

pub fn quote(name: &str) -> String {
    format!("`{name}`")
}

pub fn literal(value: &str) -> String {
    format!("'{}'", value.replace('\\', "\\\\").replace('\'', "\\'"))
}

impl Base {
    pub fn sql(&self) -> String {
        match self {
            Base::Str => "String".into(),
            Base::LowCard => "LowCardinality(String)".into(),
            Base::UInt(n) => format!("UInt{n}"),
            Base::Int(n) => format!("Int{n}"),
            Base::Float(n) => format!("Float{n}"),
            Base::Decimal(p, s) => format!("Decimal({p}, {s})"),
            Base::Bool => "Bool".into(),
            Base::DateTime => "DateTime".into(),
        }
    }
    pub fn is_text(&self) -> bool {
        matches!(self, Base::Str | Base::LowCard)
    }
}

impl Column {
    pub fn sql_type(&self) -> String {
        match (self.nullable, self.base) {
            (true, Base::LowCard) => "LowCardinality(Nullable(String))".into(),
            (true, b) => format!("Nullable({})", b.sql()),
            (false, b) => b.sql(),
        }
    }
    pub fn definition(&self) -> String {
        let default = match &self.default {
            Some(v) => format!(" DEFAULT {}", self.default_sql(v)),
            None => String::new(),
        };
        format!("{} {}{default}", quote(&self.name), self.sql_type())
    }
    fn default_sql(&self, value: &str) -> String {
        if self.base.is_text() {
            literal(value)
        } else {
            format!("CAST({}, '{}')", literal(value), self.base.sql())
        }
    }
    /// The same as `fill`, for a person.
    pub fn fill_text(&self) -> String {
        match (&self.default, self.nullable, self.base) {
            (Some(v), _, _) if v.is_empty() => "an empty text".into(),
            (Some(v), _, _) => v.clone(),
            (None, true, _) => "NULL".into(),
            (None, false, Base::Str | Base::LowCard) => "an empty text".into(),
            (None, false, Base::DateTime) => "1970-01-01 00:00:00".into(),
            (None, false, Base::Bool) => "false".into(),
            _ => "0".into(),
        }
    }
    /// What a row that has no value for this column reads as.
    pub fn fill(&self) -> String {
        match (&self.default, self.nullable, self.base) {
            (Some(v), _, _) => self.default_sql(v),
            (None, true, _) => "NULL".into(),
            (None, false, b) if b.is_text() => "''".into(),
            (None, false, Base::DateTime) => "toDateTime(0)".into(),
            (None, false, b) => format!("CAST(0, '{}')", b.sql()),
        }
    }
}

impl Partition {
    pub fn over(&self, column_sql: &str) -> String {
        match &self.func {
            Some(f) => format!("{f}({column_sql})"),
            None => column_sql.into(),
        }
    }
    pub fn sql(&self) -> String {
        self.over(&quote(&self.column))
    }
}

impl Model {
    pub fn column(&self, name: &str) -> Option<&Column> {
        self.columns.iter().find(|c| c.name == name)
    }
    pub fn is_key(&self, name: &str) -> bool {
        self.order_by.iter().any(|c| c == name) || self.partition.as_ref().is_some_and(|p| p.column == name)
    }
    pub fn order_sql(&self) -> String {
        let cols: Vec<_> = self.order_by.iter().map(|c| quote(c)).collect();
        format!("({})", cols.join(", "))
    }
    /// The whole row as one number, the same for the same content whatever table it is in.
    pub fn row_hash(&self) -> String {
        let cols: Vec<_> = self.columns.iter().map(|c| format!("ifNull(toString({}), '\\\\N')", quote(&c.name))).collect();
        format!("cityHash64({})", cols.join(", "))
    }
    pub fn create_sql(&self, name: &str) -> String {
        let cols: Vec<_> = self.columns.iter().map(|c| format!("  {}", c.definition())).collect();
        let part = self.partition.as_ref().map(|p| format!("\nPARTITION BY {}", p.sql())).unwrap_or_default();
        format!("CREATE TABLE {} (\n{}\n) ENGINE = MergeTree{part}\nORDER BY {}", quote(name), cols.join(",\n"), self.order_sql())
    }
}

struct Reader<'s> {
    source: &'s str,
}

type Res<T> = Result<T, ModelError>;

impl<'s> Reader<'s> {
    fn line(&self, offset: u32) -> usize {
        self.source.bytes().take(offset as usize).filter(|b| *b == b'\n').count() + 1
    }
    fn err<T>(&self, span: Span, message: impl Into<String>) -> Res<T> {
        Err(ModelError { line: self.line(span.start), message: message.into() })
    }
    fn name(&self, span: Span, name: &str) -> Res<String> {
        let ok = !name.is_empty()
            && name.len() <= 60
            && !name.starts_with(|c: char| c.is_ascii_digit())
            && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '_');
        if !ok {
            return self.err(span, format!("\"{name}\" cannot be a name: use letters, digits and _"));
        }
        if name.contains("__") {
            return self.err(span, format!("\"{name}\": two underscores in a row are kept for the rollout's own tables"));
        }
        if TAKEN.contains(&name) {
            return self.err(span, format!("the name {name} is taken: ClickHouse or the rollout uses it itself"));
        }
        Ok(name.to_string())
    }

    fn column(&self, sig: &TSSignature) -> Res<(Column, bool)> {
        let TSSignature::TSPropertySignature(p) = sig else {
            return self.err(sig.span(), "only plain fields are allowed in a row type");
        };
        let name = match &p.key {
            PropertyKey::StaticIdentifier(id) => id.name.to_string(),
            PropertyKey::StringLiteral(s) => s.value.to_string(),
            _ => return self.err(p.span, "a field needs a plain name"),
        };
        let name = self.name(p.span, &name)?;
        let Some(ann) = &p.type_annotation else {
            return self.err(p.span, format!("{name} has no type"));
        };
        let mut found = Found::default();
        self.ty(&ann.type_annotation, &mut found)?;
        let Some(base) = found.base else {
            return self.err(p.span, format!("{name} has no usable type"));
        };
        let column = Column { name, base, nullable: p.optional || found.nullable, default: found.default };
        Ok((column, found.key))
    }

    fn ty(&self, ty: &TSType, out: &mut Found) -> Res<()> {
        match ty {
            TSType::TSStringKeyword(_) => out.base = Some(Base::Str),
            TSType::TSNumberKeyword(_) => out.base = Some(Base::Float(64)),
            TSType::TSBooleanKeyword(_) => out.base = Some(Base::Bool),
            TSType::TSUnionType(u) => {
                for t in &u.types {
                    match t {
                        TSType::TSNullKeyword(_) | TSType::TSUndefinedKeyword(_) => out.nullable = true,
                        t if out.base.is_none() => self.ty(t, out)?,
                        t => return self.err(t.span(), "a column can only be one type, or that type | null"),
                    }
                }
            }
            TSType::TSTypeReference(r) => {
                let TSTypeName::IdentifierReference(id) = &r.type_name else {
                    return self.err(r.span, "this type is not supported");
                };
                let args = r.type_arguments.as_ref().map(|a| a.params.as_slice()).unwrap_or(&[]);
                self.named(r.span, id.name.as_str(), args, out)?;
            }
            other => return self.err(other.span(), "this type is not supported in a table column"),
        }
        Ok(())
    }

    fn named(&self, span: Span, name: &str, args: &[TSType], out: &mut Found) -> Res<()> {
        let want = |n: usize| -> Res<()> {
            if args.len() == n {
                return Ok(());
            }
            self.err(span, format!("{name} takes {n} type argument(s)"))
        };
        let sized = |prefix: &str, sizes: &[u8]| name.strip_prefix(prefix).and_then(|n| n.parse::<u8>().ok()).filter(|n| sizes.contains(n));
        match name {
            "Key" => {
                want(1)?;
                out.key = true;
                self.ty(&args[0], out)?;
            }
            "LowCardinality" => {
                want(1)?;
                self.ty(&args[0], out)?;
                if out.base != Some(Base::Str) {
                    return self.err(span, "LowCardinality is supported for string only");
                }
                out.base = Some(Base::LowCard);
            }
            "WithDefault" => {
                want(2)?;
                self.ty(&args[0], out)?;
                out.default = Some(match &args[1] {
                    TSType::TSLiteralType(l) => match &l.literal {
                        TSLiteral::StringLiteral(s) => s.value.to_string(),
                        TSLiteral::NumericLiteral(n) => n.value.to_string(),
                        TSLiteral::BooleanLiteral(b) => b.value.to_string(),
                        _ => return self.err(span, "a default must be a string, a number or true/false"),
                    },
                    _ => return self.err(span, "a default must be a string, a number or true/false"),
                });
            }
            "Decimal" => {
                want(2)?;
                let digits = |t: &TSType| match t {
                    TSType::TSLiteralType(l) => match &l.literal {
                        TSLiteral::NumericLiteral(n) if n.value.fract() == 0.0 && n.value >= 0.0 => Some(n.value as u8),
                        _ => None,
                    },
                    _ => None,
                };
                match (digits(&args[0]), digits(&args[1])) {
                    (Some(p), Some(s)) if (1..=18).contains(&p) && s <= p => out.base = Some(Base::Decimal(p, s)),
                    _ => return self.err(span, "Decimal needs precision 1 to 18 and a scale no larger, as in Decimal<12, 2>"),
                }
            }
            "Date" | "DateTime" => {
                want(0)?;
                out.base = Some(Base::DateTime);
            }
            _ => {
                let base = sized("UInt", &[8, 16, 32, 64])
                    .map(Base::UInt)
                    .or_else(|| sized("Int", &[8, 16, 32, 64]).map(Base::Int))
                    .or_else(|| sized("Float", &[32, 64]).map(Base::Float));
                match base {
                    Some(b) => {
                        want(0)?;
                        out.base = Some(b);
                    }
                    None => {
                        return self.err(
                            span,
                            format!("{name} is not supported. Use string, number, boolean, DateTime, UInt8-64, Int8-64, Float32/64, Decimal<P, S>, LowCardinality<string>, Key<T> or WithDefault<T, value>"),
                        )
                    }
                }
            }
        }
        Ok(())
    }

    fn table(&self, decl: &VariableDeclaration, rows: &HashMap<String, Vec<(Column, bool)>>) -> Res<Option<Model>> {
        for d in &decl.declarations {
            let Some(Expression::NewExpression(n)) = &d.init else { continue };
            match &n.callee {
                Expression::Identifier(id) if id.name == "OlapTable" => {}
                other => return self.err(other.span(), "only OlapTable is read here"),
            }
            let row = n.type_arguments.as_ref().and_then(|a| a.params.first()).and_then(|t| match t {
                TSType::TSTypeReference(r) => match &r.type_name {
                    TSTypeName::IdentifierReference(id) => Some(id.name.to_string()),
                    _ => None,
                },
                _ => None,
            });
            let Some(row) = row else {
                return self.err(n.span, "OlapTable needs its row type, as in new OlapTable<UsageEvent>(...)");
            };
            let Some(cols) = rows.get(&row) else {
                return self.err(n.span, format!("the row type {row} is not defined in this file"));
            };
            let Some(Argument::StringLiteral(name)) = n.arguments.first() else {
                return self.err(n.span, "OlapTable needs a table name as its first argument");
            };
            let mut model = Model {
                table: self.name(name.span, name.value.as_str())?,
                columns: cols.iter().map(|c| c.0.clone()).collect(),
                order_by: vec![],
                partition: None,
            };
            match n.arguments.get(1) {
                None => {}
                Some(Argument::ObjectExpression(o)) => {
                    for prop in &o.properties {
                        let ObjectPropertyKind::ObjectProperty(p) = prop else {
                            return self.err(prop.span(), "spread is not supported in the table config");
                        };
                        let PropertyKey::StaticIdentifier(key) = &p.key else {
                            return self.err(p.span, "a config key must be a plain name");
                        };
                        self.config(key.name.as_str(), p.span, &p.value, &mut model)?;
                    }
                }
                Some(other) => return self.err(other.span(), "the table config must be an object"),
            }
            if model.order_by.is_empty() {
                model.order_by = cols.iter().filter(|c| c.1).map(|c| c.0.name.clone()).collect();
            }
            if model.order_by.is_empty() {
                return self.err(n.span, "no sort order: set orderByFields, or mark a field with Key<...>");
            }
            self.check_keys(n.span, &model)?;
            return Ok(Some(model));
        }
        Ok(None)
    }

    fn config(&self, key: &str, span: Span, value: &Expression, model: &mut Model) -> Res<()> {
        match (key, value) {
            ("orderByFields", Expression::ArrayExpression(a)) => {
                for el in &a.elements {
                    match el.as_expression() {
                        Some(Expression::StringLiteral(s)) => model.order_by.push(s.value.to_string()),
                        _ => return self.err(span, "orderByFields must be a list of field names in quotes"),
                    }
                }
                Ok(())
            }
            ("partitionBy", Expression::StringLiteral(s)) => {
                let text: String = s.value.chars().filter(|c| !c.is_whitespace()).collect();
                model.partition = Some(match text.split_once('(') {
                    None => Partition { func: None, column: text },
                    Some((f, rest)) if PARTITION_FUNCS.contains(&f) && rest.ends_with(')') => {
                        Partition { func: Some(f.into()), column: rest[..rest.len() - 1].into() }
                    }
                    _ => return self.err(span, format!("partitionBy can be a field, or {} of a field", PARTITION_FUNCS.join(", "))),
                });
                Ok(())
            }
            ("engine", Expression::StaticMemberExpression(m)) if m.property.name == "MergeTree" => Ok(()),
            ("engine", _) => {
                self.err(span, "only the MergeTree engine is handled: other engines drop or merge rows on their own, which this check cannot tell from a loss")
            }
            _ => self.err(span, format!("{key} is not handled here. Known: orderByFields, partitionBy, engine")),
        }
    }

    fn check_keys(&self, span: Span, m: &Model) -> Res<()> {
        for (i, c) in m.order_by.iter().enumerate() {
            match m.column(c) {
                None => return self.err(span, format!("orderByFields names {c}, which is not a field")),
                Some(col) if col.nullable => return self.err(span, format!("{c} can be null, and ClickHouse refuses a nullable column in the sort order")),
                _ => {}
            }
            if m.order_by[..i].contains(c) {
                return self.err(span, format!("{c} is in orderByFields twice"));
            }
        }
        if let Some(p) = &m.partition {
            match m.column(&p.column) {
                None => return self.err(span, format!("partitionBy names {}, which is not a field", p.column)),
                Some(c) if c.nullable => return self.err(span, format!("{} can be null, so it cannot be the partition", c.name)),
                Some(c) if p.func.is_some() && c.base != Base::DateTime => {
                    return self.err(span, format!("partitionBy uses a date function, and {} is not a DateTime", c.name))
                }
                _ => {}
            }
        }
        Ok(())
    }
}

#[derive(Default)]
struct Found {
    base: Option<Base>,
    nullable: bool,
    key: bool,
    default: Option<String>,
}

pub fn parse(source: &str) -> Result<Model, ModelError> {
    if source.len() > MAX_SOURCE {
        return Err(ModelError { line: 1, message: "the model is longer than 20,000 characters".into() });
    }
    if let Some(line) = too_deep(source) {
        return Err(ModelError { line, message: format!("nested too deeply: more than {MAX_NESTING} brackets are open here") });
    }
    let busy = |_| ModelError { line: 1, message: "the server is too busy to read the model, try again".into() };
    std::thread::scope(|s| {
        let reader = std::thread::Builder::new().stack_size(PARSER_STACK).spawn_scoped(s, || read(source)).map_err(busy)?;
        reader.join().unwrap_or(Err(ModelError { line: 1, message: "the TypeScript parser gave up on this text".into() }))
    })
}

/// The line where more brackets are open than any table needs.
fn too_deep(source: &str) -> Option<usize> {
    let (mut open, mut line, mut before) = (0usize, 1, b' ');
    for b in source.bytes() {
        match b {
            b'\n' => line += 1,
            b'(' | b'[' | b'{' | b'<' => open += 1,
            b'>' if before == b'=' => {}
            b')' | b']' | b'}' | b'>' => open = open.saturating_sub(1),
            _ => {}
        }
        if open > MAX_NESTING {
            return Some(line);
        }
        before = b;
    }
    None
}

fn read(source: &str) -> Result<Model, ModelError> {
    let allocator = Allocator::default();
    let parsed = Parser::new(&allocator, source, SourceType::ts()).parse();
    let r = Reader { source };
    let problem = parsed.errors.first().map(|d| {
        let at = d.labels.iter().flatten().next().map(|l| l.offset()).unwrap_or(0);
        ModelError { line: r.line(at as u32), message: format!("TypeScript syntax: {}", d.message) }
    });
    if let Some(e) = problem {
        return Err(e);
    }
    let mut rows: HashMap<String, Vec<(Column, bool)>> = HashMap::new();
    let mut tables = vec![];
    for st in &parsed.program.body {
        let decl = match st {
            Statement::ExportNamedDeclaration(e) => e.declaration.as_ref(),
            other => other.as_declaration(),
        };
        let (name, members) = match decl {
            Some(Declaration::TSInterfaceDeclaration(i)) => (&i.id, i.body.body.as_slice()),
            Some(Declaration::TSTypeAliasDeclaration(a)) => match &a.type_annotation {
                TSType::TSTypeLiteral(l) => (&a.id, l.members.as_slice()),
                other => return r.err(other.span(), "a row type must list its fields"),
            },
            Some(Declaration::VariableDeclaration(v)) => {
                tables.push(v);
                continue;
            }
            _ => continue,
        };
        let mut cols: Vec<(Column, bool)> = vec![];
        for m in members {
            let c = r.column(m)?;
            if cols.iter().any(|x| x.0.name == c.0.name) {
                return r.err(m.span(), format!("{} is defined twice", c.0.name));
            }
            cols.push(c);
        }
        if cols.is_empty() || cols.len() > MAX_COLUMNS {
            return r.err(name.span, format!("{} needs 1 to {MAX_COLUMNS} fields", name.name));
        }
        rows.insert(name.name.to_string(), cols);
    }
    let mut found = vec![];
    for v in tables {
        found.extend(r.table(v, &rows)?);
    }
    match found.len() {
        1 => Ok(found.remove(0)),
        0 => Err(ModelError { line: 1, message: "no table found: export const X = new OlapTable<Row>(\"X\", { ... })".into() }),
        _ => Err(ModelError { line: 1, message: "one table at a time: this file defines more than one".into() }),
    }
}
