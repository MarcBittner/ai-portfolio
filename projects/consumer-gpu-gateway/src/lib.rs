pub mod api;
pub mod fleet;
pub mod gateway;
pub mod meter;
pub mod nodes;

use std::sync::{
    atomic::{AtomicU64, Ordering},
    Arc, Mutex,
};

pub struct App {
    pub port: u16,
    pub fleet: Mutex<fleet::Fleet>,
    pub meter: meter::Meter,
    pub batch: Mutex<api::Batch>,
    ids: AtomicU64,
}

impl App {
    pub fn new(port: u16) -> Arc<App> {
        Arc::new(App {
            port,
            fleet: Mutex::new(fleet::Fleet::sample()),
            meter: meter::Meter::new(),
            batch: Mutex::default(),
            ids: AtomicU64::new(1),
        })
    }

    pub fn next_id(&self) -> u64 {
        self.ids.fetch_add(1, Ordering::Relaxed)
    }

    pub fn fleet(&self) -> std::sync::MutexGuard<'_, fleet::Fleet> {
        self.fleet.lock().unwrap_or_else(|e| e.into_inner())
    }
}
