mod api;
mod live;

use std::path::PathBuf;
use std::process::ExitCode;

fn main() -> ExitCode {
    // The services and the thief are this same program, started again with one part's name.
    if let Some(result) = lossmap_lab::child::run_if_asked() {
        return finish(result);
    }
    let runtime = tokio::runtime::Builder::new_multi_thread().enable_all().build();
    finish(match runtime {
        Ok(rt) => rt.block_on(serve()),
        Err(e) => Err(e.to_string()),
    })
}

fn finish(result: Result<(), String>) -> ExitCode {
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}

async fn serve() -> Result<(), String> {
    let port: u16 = match std::env::var("PORT") {
        Ok(p) => p.parse().map_err(|_| format!("PORT is not a port: {p}"))?,
        Err(_) => 8080,
    };
    let pages = PathBuf::from(std::env::var("WEB_DIST").unwrap_or_else(|_| "ui/dist".into()));
    let program = std::env::current_exe().map_err(|e| e.to_string())?;
    let seconds = |name: &str, usual| std::env::var(name).ok().and_then(|s| s.parse().ok()).unwrap_or(usual);
    let systems = live::Systems::new(program, seconds("LIVE_SECONDS", 300), seconds("UNWATCHED_SECONDS", 20));
    let app = api::router(systems.clone(), &pages);
    let listener = tokio::net::TcpListener::bind(("0.0.0.0", port)).await.map_err(|e| format!("port {port}: {e}"))?;
    println!("listening on {port}");
    let mut term = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()).map_err(|e| e.to_string())?;
    tokio::select! {
        r = async { axum::serve(listener, app).await } => r.map_err(|e| e.to_string())?,
        _ = term.recv() => {}
        _ = tokio::signal::ctrl_c() => {}
    }
    systems.end_all().await;
    Ok(())
}
