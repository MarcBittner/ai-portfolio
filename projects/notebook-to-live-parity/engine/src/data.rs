//! Reads the three files and refuses anything it would otherwise have to guess about.

use std::collections::{BTreeMap, HashMap, HashSet};

use crate::tokens;

pub const MAX_BARS: usize = 60_000;
pub const MAX_HEADLINES: usize = 20_000;
/// A price this many times the one before, up or down, is a slip in the file.
const MAX_JUMP: f64 = 100.0;

#[derive(Clone, Debug)]
pub struct Headline {
    pub story: usize,
    pub revision: u32,
    pub symbol: usize,
    pub published: i64,
    pub received: i64,
    pub text: String,
    /// Score with the notebook's word splitter, then with the first port's.
    pub score: [f64; 2],
}

#[derive(Clone, Debug)]
pub struct Bar {
    pub time: i64,
    pub symbol: usize,
    pub close: f64,
}

#[derive(Debug)]
pub struct Data {
    pub symbols: Vec<String>,
    pub stories: Vec<String>,
    /// In order of arrival.
    pub headlines: Vec<Headline>,
    /// In order of time, then symbol.
    pub bars: Vec<Bar>,
    pub weights: HashMap<String, f64>,
    /// Bar positions of each symbol, in time order.
    pub by_symbol: Vec<Vec<usize>>,
}

/// Minutes since 1970 for `2026-03-02T14:05Z`; seconds are accepted when they are zero.
pub fn parse_time(s: &str) -> Option<i64> {
    let s = s.trim();
    let s = s.strip_suffix('Z').or_else(|| s.strip_suffix("+00:00")).unwrap_or(s);
    let b = s.as_bytes();
    if !s.is_ascii() || !(b.len() == 16 || (b.len() == 19 && &s[16..] == ":00")) {
        return None;
    }
    if b[4] != b'-' || b[7] != b'-' || !(b[10] == b'T' || b[10] == b' ') || b[13] != b':' {
        return None;
    }
    let n = |r: std::ops::Range<usize>| -> Option<i64> {
        let part = &s[r];
        if part.bytes().all(|c| c.is_ascii_digit()) { part.parse().ok() } else { None }
    };
    let (y, m, d, h, min) = (n(0..4)?, n(5..7)?, n(8..10)?, n(11..13)?, n(14..16)?);
    if !(1..=12).contains(&m) || h > 23 || min > 59 {
        return None;
    }
    let days = days_from_civil(y, m, d);
    // A day the month does not have rolls over, so it does not come back the same.
    if d < 1 || civil(days) != (y, m, d) {
        return None;
    }
    Some(days * 1440 + h * 60 + min)
}

fn days_from_civil(y: i64, m: i64, d: i64) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let doy = (153 * ((m + 9) % 12) + 2) / 5 + d - 1;
    era * 146_097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719_468
}

fn civil(days: i64) -> (i64, i64, i64) {
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(m <= 2), m, doy - (153 * mp + 2) / 5 + 1)
}

pub fn format_time(t: i64) -> String {
    let (y, m, d) = civil(t.div_euclid(1440));
    let r = t.rem_euclid(1440);
    format!("{y:04}-{m:02}-{d:02}T{:02}:{:02}Z", r / 60, r % 60)
}

/// Rows with the line each one starts on. Quoted fields may hold commas, quotes and line breaks.
fn rows(text: &str) -> Result<Vec<(usize, Vec<String>)>, String> {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let mut out = Vec::new();
    let (mut line, mut start) = (1, 1);
    let (mut row, mut field, mut quoted) = (Vec::new(), String::new(), false);
    let mut chars = text.chars().peekable();
    let mut end = |row: &mut Vec<String>, field: &mut String, start: usize| {
        row.push(std::mem::take(field));
        let full = std::mem::take(row);
        if full.len() > 1 || !full[0].trim().is_empty() {
            out.push((start, full));
        }
    };
    while let Some(c) = chars.next() {
        if c == '\n' {
            line += 1;
        }
        match c {
            '"' if quoted && chars.peek() == Some(&'"') => {
                chars.next();
                field.push('"');
            }
            '"' if quoted => quoted = false,
            '"' if field.is_empty() => quoted = true,
            ',' if !quoted => row.push(std::mem::take(&mut field)),
            '\r' if !quoted => {}
            '\n' if !quoted => {
                end(&mut row, &mut field, start);
                start = line;
            }
            _ => field.push(c),
        }
    }
    if quoted {
        return Err(format!("line {start}: a quote is opened and never closed"));
    }
    end(&mut row, &mut field, start);
    Ok(out)
}

struct Table {
    file: &'static str,
    columns: Vec<usize>,
    rows: Vec<(usize, Vec<String>)>,
}

impl Table {
    fn read(file: &'static str, text: &str, wanted: &[&str]) -> Result<Table, String> {
        let mut rows = rows(text).map_err(|e| format!("{file}, {e}"))?;
        if rows.is_empty() {
            return Err(format!("{file}: the file is empty"));
        }
        let head: Vec<String> = rows.remove(0).1.iter().map(|h| h.trim().to_lowercase()).collect();
        let mut columns = Vec::new();
        for w in wanted {
            match head.iter().position(|h| h == w) {
                Some(i) => columns.push(i),
                None => return Err(format!("{file}: the first line needs a column named {w}")),
            }
        }
        if rows.is_empty() {
            return Err(format!("{file}: there are no rows under the first line"));
        }
        Ok(Table { file, columns, rows })
    }

    fn cell(&self, row: usize, column: usize) -> &str {
        self.rows[row].1.get(self.columns[column]).map_or("", |s| s.trim())
    }

    fn fail<T>(&self, row: usize, why: &str) -> Result<T, String> {
        Err(format!("{}, line {}: {why}", self.file, self.rows[row].0))
    }

    fn time(&self, row: usize, column: usize, name: &str) -> Result<i64, String> {
        match parse_time(self.cell(row, column)) {
            Some(t) => Ok(t),
            None => self.fail(row, &format!("{name} must look like 2026-03-02T14:05Z")),
        }
    }
}

pub fn load(headlines: &str, bars: &str, model: &str) -> Result<Data, String> {
    let t = Table::read("Model", model, &["token", "weight"])?;
    let mut weights = HashMap::new();
    for i in 0..t.rows.len() {
        let token = t.cell(i, 0).to_lowercase();
        match t.cell(i, 1).parse::<f64>() {
            Ok(w) if w.is_finite() && w.abs() <= 1e6 && !token.is_empty() => {
                if weights.insert(token.clone(), w).is_some() {
                    return t.fail(i, &format!("the token {token} has two weights"));
                }
            }
            _ => return t.fail(i, "needs a token and a number as its weight"),
        }
    }

    let t = Table::read("Prices", bars, &["time", "symbol", "close"])?;
    if t.rows.len() > MAX_BARS {
        return Err(format!("Prices: {} rows, the limit is {MAX_BARS}", t.rows.len()));
    }
    let mut names: BTreeMap<String, usize> = BTreeMap::new();
    for i in 0..t.rows.len() {
        if t.cell(i, 1).is_empty() {
            return t.fail(i, "the symbol is missing");
        }
        names.insert(t.cell(i, 1).to_string(), 0);
    }
    for (i, slot) in names.values_mut().enumerate() {
        *slot = i;
    }
    let mut out = Vec::new();
    let mut last: HashMap<usize, (i64, f64)> = HashMap::new();
    for i in 0..t.rows.len() {
        let time = t.time(i, 0, "time")?;
        let symbol = names[t.cell(i, 1)];
        let close = match t.cell(i, 2).parse::<f64>() {
            Ok(c) if c.is_finite() && c > 0.0 => c,
            _ => return t.fail(i, "close must be a number above zero"),
        };
        if let Some((before, price)) = last.insert(symbol, (time, close)) {
            if before >= time {
                return t.fail(i, "bars of one symbol must be in time order, each time once");
            }
            if !(1.0 / MAX_JUMP..=MAX_JUMP).contains(&(close / price)) {
                return t.fail(i, "close is more than 100 times above or below the bar before");
            }
        }
        out.push(Bar { time, symbol, close });
    }
    out.sort_by_key(|b| (b.time, b.symbol));
    let mut by_symbol = vec![Vec::new(); names.len()];
    for (i, b) in out.iter().enumerate() {
        by_symbol[b.symbol].push(i);
    }
    for (name, i) in &names {
        let n = by_symbol[*i].len();
        if n <= crate::MIN_BARS {
            return Err(format!(
                "Prices: {name} has {n} bars. The signal takes no position before bar {}, so give it more than that",
                crate::MIN_BARS
            ));
        }
    }

    let t = Table::read(
        "Headlines",
        headlines,
        &["story", "revision", "symbol", "published_at", "received_at", "text"],
    )?;
    if t.rows.len() > MAX_HEADLINES {
        return Err(format!("Headlines: {} rows, the limit is {MAX_HEADLINES}", t.rows.len()));
    }
    let (mut ids, mut stories): (HashMap<String, usize>, Vec<String>) = Default::default();
    let mut owner: Vec<usize> = Vec::new();
    let mut seen = HashSet::new();
    let mut news = Vec::new();
    for i in 0..t.rows.len() {
        let id = t.cell(i, 0).to_string();
        if id.is_empty() {
            return t.fail(i, "the story id is missing");
        }
        let Ok(revision) = t.cell(i, 1).parse::<u32>() else {
            return t.fail(i, "revision must be a whole number, 0 for the first version");
        };
        let Some(&symbol) = names.get(t.cell(i, 2)) else {
            return t.fail(i, &format!("no prices for symbol \"{}\"", t.cell(i, 2)));
        };
        let published = t.time(i, 3, "published_at")?;
        let received = t.time(i, 4, "received_at")?;
        if received < published {
            return t.fail(i, "received before it was published: one of the two clocks is wrong");
        }
        let story = *ids.entry(id.clone()).or_insert_with(|| {
            stories.push(id.clone());
            owner.push(symbol);
            stories.len() - 1
        });
        if owner[story] != symbol {
            return t.fail(i, "this story belongs to another symbol above");
        }
        if !seen.insert((story, revision)) {
            return t.fail(i, "this story already has a row with the same revision");
        }
        let text = t.cell(i, 5).to_string();
        let score = |words: Vec<String>| words.iter().filter_map(|w| weights.get(w)).sum();
        let score = [score(tokens::notebook(&text)), score(tokens::first_port(&text))];
        news.push(Headline { story, revision, symbol, published, received, text, score });
    }
    news.sort_by_key(|h| (h.received, h.story, h.revision));
    Ok(Data { symbols: names.into_keys().collect(), stories, headlines: news, bars: out, weights, by_symbol })
}
