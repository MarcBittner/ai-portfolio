//! ClickHouse over HTTP, and the server process itself.
use serde_json::Value;
use std::future::Future;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;
use std::time::Duration;
use tokio::process::{Child, Command};
use tokio::sync::{watch, Notify, Semaphore};
use tokio::time::{sleep, timeout};

#[derive(Debug, Clone)]
pub enum ChError {
    /// No answer: the statement may or may not have been carried out.
    Down(String),
    Sql {
        code: i32,
        message: String,
    },
    /// The model asks for something that has no meaning.
    Invalid(String),
}

impl std::fmt::Display for ChError {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        match self {
            ChError::Down(m) => write!(f, "the database did not answer: {m}"),
            ChError::Invalid(m) => write!(f, "{m}"),
            ChError::Sql { code, message } => write!(f, "ClickHouse error {code}: {message}"),
        }
    }
}

pub type ChResult<T> = Result<T, ChError>;

#[derive(Clone)]
pub struct Ch {
    url: String,
    db: String,
    http: reqwest::Client,
    slots: Arc<Semaphore>,
    up: watch::Receiver<bool>,
}

pub struct Answer {
    pub body: String,
    pub read_rows: u64,
}

impl Ch {
    pub fn database(&self, db: &str) -> Ch {
        Ch { db: db.into(), ..self.clone() }
    }

    pub async fn ask(&self, sql: &str, settings: &[(&str, &str)]) -> ChResult<Answer> {
        // A few at a time: the server has little memory, and waiting here costs none.
        let _slot = self.slots.acquire().await.expect("never closed");
        let mut query = format!("database={}&wait_end_of_query=1", self.db);
        for (k, v) in settings {
            query.push_str(&format!("&{k}={v}"));
        }
        let down = |e: reqwest::Error| ChError::Down(if e.is_timeout() { "timed out".into() } else { "connection lost".into() });
        let r = self.http.post(format!("{}/?{query}", self.url)).body(sql.to_string()).send().await.map_err(down)?;
        let header = |name: &str| r.headers().get(name).and_then(|v| v.to_str().ok()).map(str::to_string);
        let code = header("x-clickhouse-exception-code").and_then(|c| c.parse().ok());
        let read_rows = header("x-clickhouse-summary")
            .and_then(|s| serde_json::from_str::<Value>(&s).ok())
            .and_then(|v| v["read_rows"].as_str()?.parse().ok())
            .unwrap_or(0);
        let ok = r.status().is_success();
        let body = r.text().await.map_err(down)?;
        match (code, ok) {
            (None, true) => Ok(Answer { body, read_rows }),
            (code, _) => Err(ChError::Sql { code: code.unwrap_or(0), message: short(&body) }),
        }
    }

    pub async fn run(&self, sql: &str) -> ChResult<String> {
        self.ask(sql, &[]).await.map(|a| a.body)
    }

    pub async fn rows(&self, sql: &str) -> ChResult<Vec<Vec<Value>>> {
        let settings = [("default_format", "JSONCompactEachRow"), ("output_format_json_quote_64bit_integers", "0")];
        let body = self.ask(sql, &settings).await?.body;
        Ok(body.lines().filter_map(|l| serde_json::from_str(l).ok()).collect())
    }

    pub async fn number(&self, sql: &str) -> ChResult<u64> {
        Ok(self.rows(sql).await?.first().and_then(|r| r.first()).and_then(Value::as_u64).unwrap_or(0))
    }

    pub async fn text(&self, sql: &str) -> ChResult<String> {
        Ok(self.rows(sql).await?.first().and_then(|r| r.first()).and_then(|v| v.as_str().map(String::from)).unwrap_or_default())
    }

    /// False when the server has not come back in time.
    pub async fn wait_up(&self, limit: Duration) -> bool {
        let mut up = self.up.clone();
        let ready = timeout(limit, up.wait_for(|u| *u)).await;
        matches!(ready, Ok(Ok(_)))
    }

    /// Repeats something harmless once if the database died under it.
    pub async fn patiently<T, F: Future<Output = ChResult<T>>>(&self, work: impl Fn() -> F) -> ChResult<T> {
        match work().await {
            Err(ChError::Down(_)) => {
                // The connection breaks a moment before the supervisor sees the process end.
                sleep(Duration::from_millis(300)).await;
                self.wait_up(Duration::from_secs(20)).await;
                work().await
            }
            done => done,
        }
    }

    pub fn is_up(&self) -> bool {
        *self.up.borrow()
    }
}

/// ClickHouse repeats the whole query in its errors. The first sentence is the useful one.
fn short(body: &str) -> String {
    let text = body.trim().trim_start_matches("Code: ");
    let text = text.split_once("DB::Exception: ").map_or(text, |(_, m)| m);
    let end = [": In scope", ": while executing", ": While executing", " (version "].iter().filter_map(|m| text.find(m)).min();
    let mut s: String = text[..end.unwrap_or(text.len())].chars().take(300).collect();
    if s.is_empty() {
        s = "no message".into();
    }
    s
}

pub struct Server {
    pub ch: Ch,
    pub restarts: AtomicU32,
    kill: Notify,
}

impl Server {
    /// Starts ClickHouse on an empty folder and keeps it running until the returned value is dropped.
    pub async fn start(binary: &Path, dir: &Path) -> std::io::Result<Arc<Server>> {
        let _ = tokio::fs::remove_dir_all(dir).await;
        tokio::fs::create_dir_all(dir).await?;
        let port = std::net::TcpListener::bind("127.0.0.1:0")?.local_addr()?.port();
        tokio::fs::write(dir.join("config.xml"), config(port, dir)).await?;
        let (tx, up) = watch::channel(false);
        let http = reqwest::Client::builder().no_proxy().timeout(Duration::from_secs(60)).build().map_err(std::io::Error::other)?;
        let ch = Ch { url: format!("http://127.0.0.1:{port}"), db: "default".into(), http, slots: Arc::new(Semaphore::new(3)), up };
        let server = Arc::new(Server { ch, restarts: AtomicU32::new(0), kill: Notify::new() });
        let first = spawn(binary, dir)?;
        tokio::spawn(supervise(Arc::downgrade(&server), first, binary.to_path_buf(), dir.to_path_buf(), tx));
        Ok(server)
    }

    /// SIGKILL, as the out-of-memory killer does it. Returns once the process is gone.
    pub async fn kill(&self) {
        let mut up = self.ch.up.clone();
        self.kill.notify_one();
        let _ = timeout(Duration::from_secs(5), up.wait_for(|u| !*u)).await;
    }
}

fn spawn(binary: &Path, dir: &Path) -> std::io::Result<Child> {
    let log = std::fs::File::create(dir.join("stderr.log"))?;
    Command::new(binary)
        .arg("server")
        .arg(format!("--config-file={}", dir.join("config.xml").display()))
        .current_dir(dir)
        .env("CLICKHOUSE_WATCHDOG_ENABLE", "0")
        .env("TZ", "UTC")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(log)
        .kill_on_drop(true)
        .spawn()
}

async fn supervise(server: std::sync::Weak<Server>, first: Child, binary: PathBuf, dir: PathBuf, up: watch::Sender<bool>) {
    let mut next = Some(first);
    loop {
        let Some(mut child) = next.take().or_else(|| spawn(&binary, &dir).ok()) else {
            sleep(Duration::from_secs(1)).await;
            continue;
        };
        loop {
            let Some(s) = server.upgrade() else { return };
            if !*up.borrow() && s.ch.http.get(format!("{}/ping", s.ch.url)).send().await.is_ok_and(|r| r.status().is_success()) {
                let _ = up.send(true);
            }
            let pause = if *up.borrow() { 1000 } else { 50 };
            tokio::select! {
                _ = child.wait() => break,
                _ = s.kill.notified() => { let _ = child.start_kill(); let _ = child.wait().await; break }
                _ = sleep(Duration::from_millis(pause)) => {}
            }
        }
        let _ = up.send(false);
        if let Some(s) = server.upgrade() {
            s.restarts.fetch_add(1, Ordering::Relaxed);
        }
        sleep(Duration::from_millis(300)).await;
    }
}

/// Small pools and caches, so that the server fits next to the app in 256 MB.
fn config(port: u16, dir: &Path) -> String {
    let dir = dir.display();
    format!(
        "<clickhouse>
<logger><level>error</level><console>1</console></logger>
<http_port>{port}</http_port><listen_host>127.0.0.1</listen_host><timezone>UTC</timezone>
<path>{dir}/data/</path><tmp_path>{dir}/data/tmp/</tmp_path><user_files_path>{dir}/data/user_files/</user_files_path>
<mlock_executable>false</mlock_executable><cgroups_memory_usage_observer_wait_time>0</cgroups_memory_usage_observer_wait_time>
<max_server_memory_usage_to_ram_ratio>8</max_server_memory_usage_to_ram_ratio>
<mark_cache_size>4194304</mark_cache_size><index_mark_cache_size>1048576</index_mark_cache_size>
<uncompressed_cache_size>0</uncompressed_cache_size><mmap_cache_size>16</mmap_cache_size><compiled_expression_cache_size>0</compiled_expression_cache_size>
<max_thread_pool_size>200</max_thread_pool_size><max_thread_pool_free_size>0</max_thread_pool_free_size>
<background_pool_size>2</background_pool_size><background_merges_mutations_concurrency_ratio>1</background_merges_mutations_concurrency_ratio>
<background_move_pool_size>1</background_move_pool_size><background_fetches_pool_size>1</background_fetches_pool_size>
<background_common_pool_size>1</background_common_pool_size><background_schedule_pool_size>2</background_schedule_pool_size>
<background_buffer_flush_schedule_pool_size>1</background_buffer_flush_schedule_pool_size>
<background_message_broker_schedule_pool_size>1</background_message_broker_schedule_pool_size>
<background_distributed_schedule_pool_size>1</background_distributed_schedule_pool_size>
<database_atomic_delay_before_drop_table_sec>0</database_atomic_delay_before_drop_table_sec>
<merge_tree><old_parts_lifetime>2</old_parts_lifetime><cleanup_delay_period>3</cleanup_delay_period><max_cleanup_delay_period>6</max_cleanup_delay_period><merge_max_block_size>2048</merge_max_block_size>
<number_of_free_entries_in_pool_to_execute_mutation>0</number_of_free_entries_in_pool_to_execute_mutation>
<number_of_free_entries_in_pool_to_lower_max_size_of_merge>0</number_of_free_entries_in_pool_to_lower_max_size_of_merge>
<number_of_free_entries_in_pool_to_execute_optimize_entire_partition>0</number_of_free_entries_in_pool_to_execute_optimize_entire_partition></merge_tree>
<profiles><default><max_threads>1</max_threads><max_insert_threads>1</max_insert_threads><max_block_size>8192</max_block_size>
<max_memory_usage>80000000</max_memory_usage><max_execution_time>50</max_execution_time><log_queries>0</log_queries>
<alter_sync>0</alter_sync><mutations_sync>0</mutations_sync></default></profiles>
<users><default><password></password><networks><ip>127.0.0.1</ip></networks><profile>default</profile><quota>default</quota></default></users>
<quotas><default/></quotas>
</clickhouse>"
    )
}
