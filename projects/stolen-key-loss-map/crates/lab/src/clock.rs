use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

/// Minutes of the sample system. Live: an hour takes `ms_per_hour`. Manual: tests move it.
#[derive(Debug, Clone)]
pub enum Clock {
    Live { start_ms: u64, ms_per_hour: u64 },
    Manual(Arc<AtomicU64>),
}

pub fn now_ms() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_millis() as u64)
}

impl Clock {
    pub fn manual() -> Clock {
        Clock::Manual(Arc::new(AtomicU64::new(0)))
    }
    pub fn minute(&self) -> u64 {
        match self {
            Clock::Live { start_ms, ms_per_hour } => now_ms().saturating_sub(*start_ms) * 60 / ms_per_hour,
            Clock::Manual(m) => m.load(Ordering::SeqCst),
        }
    }
    pub fn set(&self, minute: u64) {
        if let Clock::Manual(m) = self {
            m.store(minute, Ordering::SeqCst);
        }
    }
    /// Milliseconds until this minute starts, on a live clock.
    pub fn ms_until(&self, minute: u64) -> u64 {
        match self {
            Clock::Live { start_ms, ms_per_hour } => (start_ms + (minute * ms_per_hour).div_ceil(60)).saturating_sub(now_ms()),
            Clock::Manual(_) => 0,
        }
    }
}
