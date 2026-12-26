//! Replays a research signal the way production would have run it, and explains every difference.

pub mod batch;
pub mod data;
pub mod desk;
pub mod drill;
pub mod live;
pub mod tokens;

use std::cell::RefCell;

use serde::Deserialize;
use serde_json::{json, Value};

/// A headline counts for this many minutes after it is first seen.
pub const WINDOW: i64 = 60;
/// The score is scaled by the last 192 bars, and needs 96 before the first position.
pub const SCALE_BARS: usize = 192;
pub const MIN_BARS: usize = 96;

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Settings {
    pub threshold: f64,
    pub cost_bps: f64,
    pub notional: f64,
    /// Extra minutes added to every arrival.
    pub delay: i64,
    /// Further minutes of delay the signal must survive to be released.
    pub margin: i64,
}

impl Default for Settings {
    fn default() -> Self {
        Settings { threshold: 1.5, cost_bps: 5.0, notional: 100_000.0, delay: 0, margin: 3 }
    }
}

impl Settings {
    fn check(&self) -> Result<(), String> {
        let ok = |v: f64, lo: f64, hi: f64, what: &str| {
            if v.is_finite() && (lo..=hi).contains(&v) { Ok(()) } else { Err(format!("{what} must be from {lo} to {hi}")) }
        };
        ok(self.threshold, 0.1, 10.0, "Entry threshold")?;
        ok(self.cost_bps, 0.0, 100.0, "Cost per trade")?;
        ok(self.notional, 1.0, 1e9, "Position size")?;
        ok(self.delay as f64, 0.0, 240.0, "Extra feed delay")?;
        ok(self.margin as f64, 0.0, desk::DELAYS as f64, "Delay it must survive")
    }
}

/// Mean and sample standard deviation.
pub fn stats(values: impl Iterator<Item = f64> + Clone) -> (f64, f64) {
    let (mut n, mut sum) = (0usize, 0.0);
    for v in values.clone() {
        n += 1;
        sum += v;
    }
    if n < 2 {
        return (sum, 0.0);
    }
    let mean = sum / n as f64;
    let squares: f64 = values.map(|v| (v - mean) * (v - mean)).sum();
    (mean, (squares / (n - 1) as f64).sqrt())
}

/// Scaled score and the position it asks for: long above the threshold, short below minus it.
pub fn target(raw: f64, mean: f64, std: f64, threshold: f64) -> (f64, i8) {
    if std < 1e-9 {
        return (0.0, 0);
    }
    let z = (raw - mean) / std;
    (z, i8::from(z > threshold) - i8::from(z < -threshold))
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
enum Request {
    Load { headlines: String, bars: String, model: String },
    Report { fixed: [bool; batch::CAUSES], snapshots: bool, settings: Settings },
    Case { fixed: [bool; batch::CAUSES], bar: usize, settings: Settings },
    Drill { fixed: [bool; batch::CAUSES], snapshots: bool, damaged: bool, crash: i64, down: i64, settings: Settings },
    Expected { settings: Settings },
}

thread_local! {
    static DATA: RefCell<Option<data::Data>> = const { RefCell::new(None) };
}

/// One request as JSON, one answer as JSON: `{"ok": ...}` or `{"error": "..."}`.
pub fn answer(request: &str) -> String {
    match handle(request) {
        Ok(v) => json!({ "ok": v }).to_string(),
        Err(e) => json!({ "error": e }).to_string(),
    }
}

fn handle(request: &str) -> Result<Value, String> {
    let request: Request = serde_json::from_str(request).map_err(|e| format!("Request not understood: {e}"))?;
    if let Request::Load { headlines, bars, model } = &request {
        // A file that is refused leaves the data that was there.
        let new = data::load(headlines, bars, model)?;
        DATA.with(|d| *d.borrow_mut() = Some(new));
        return Ok(Value::Null);
    }
    DATA.with(|d| {
        let d = d.borrow();
        let data = d.as_ref().ok_or("No data loaded yet")?;
        let value = match request {
            Request::Load { .. } => unreachable!(),
            Request::Report { fixed, snapshots, settings } => {
                settings.check()?;
                serde_json::to_value(desk::report(data, &fixed, snapshots, &settings))
            }
            Request::Case { fixed, bar, settings } => {
                settings.check()?;
                serde_json::to_value(desk::case(data, &fixed, bar, &settings).ok_or("There is no such bar")?)
            }
            Request::Drill { fixed, snapshots, damaged, crash, down, settings } => {
                settings.check()?;
                if !(0..=1440).contains(&down) {
                    return Err("Down for must be from 0 to 1440 minutes".into());
                }
                let how = if snapshots { drill::Restart::Snapshot { damaged } } else { drill::Restart::Empty };
                let split = desk::sides(&fixed).1[batch::SPLIT_WORDS];
                serde_json::to_value(drill::Plan::new(data, split, &settings).run(crash, down, how))
            }
            Request::Expected { settings } => {
                settings.check()?;
                Ok(Value::String(desk::expected(data, &settings)))
            }
        };
        value.map_err(|e| e.to_string())
    })
}

/// Memory for a request of `len` bytes. `call` takes it back.
#[no_mangle]
pub extern "C" fn reserve(len: usize) -> *mut u8 {
    Box::into_raw(vec![0u8; len].into_boxed_slice()).cast()
}

/// Answers the request at `ptr`. The result holds its length in four bytes, then the JSON.
///
/// # Safety
/// `ptr` and `len` must come from one `reserve(len)` that has not been used yet.
#[no_mangle]
pub unsafe extern "C" fn call(ptr: *mut u8, len: usize) -> *mut u8 {
    let request = Box::from_raw(std::ptr::slice_from_raw_parts_mut(ptr, len));
    let text = answer(&String::from_utf8_lossy(&request));
    let mut out = Vec::with_capacity(text.len() + 4);
    out.extend((text.len() as u32).to_le_bytes());
    out.extend(text.as_bytes());
    Box::into_raw(out.into_boxed_slice()).cast()
}

/// Gives an answer of `call` back.
///
/// # Safety
/// `ptr` must come from `call` and be released once.
#[no_mangle]
pub unsafe extern "C" fn release(ptr: *mut u8) {
    let len = u32::from_le_bytes(std::ptr::read(ptr.cast::<[u8; 4]>())) as usize + 4;
    drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(ptr, len)));
}
