use rollout::api::router;
use rollout::ch::Server;
use rollout::workspace::Workspaces;
use std::env::{temp_dir, var};
use std::path::PathBuf;
use std::sync::Arc;
use tokio::signal::unix::{signal, SignalKind};

const SAMPLE: &str = include_str!("../samples/live.ts");
/// Each visitor's table takes a few MB of disk.
const MAX_VISITORS: usize = 5;

#[tokio::main]
async fn main() -> std::io::Result<()> {
    let port = var("PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8080);
    let dist = PathBuf::from(var("WEB_DIST").unwrap_or("web/dist".into()));
    let binary = PathBuf::from(var("CLICKHOUSE_BIN").unwrap_or("clickhouse".into()));
    let listener = tokio::net::TcpListener::bind(("0.0.0.0", port)).await?;
    let server = Server::start(&binary, &temp_dir().join("live-model-change-rollout")).await?;
    let all = Arc::new(Workspaces::new(server, SAMPLE, MAX_VISITORS));
    println!("listening on {port}");
    let mut term = signal(SignalKind::terminate())?;
    tokio::select! {
        done = axum::serve(listener, router(all, &dist)) => done,
        _ = term.recv() => Ok(()),
        _ = tokio::signal::ctrl_c() => Ok(()),
    }
}
