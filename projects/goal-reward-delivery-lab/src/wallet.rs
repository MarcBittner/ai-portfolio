//! The wallet service, reached only over gRPC (wallet.v1).

use std::collections::HashSet;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use tokio::net::TcpListener;
use tokio::task::JoinHandle;
use tokio_stream::wrappers::TcpListenerStream;
use tonic::transport::{Channel, Endpoint, Server};
use tonic::{Request, Response, Status};

use crate::store::Store;

pub mod proto {
    tonic::include_proto!("wallet.v1");
}

use proto::wallet_client::WalletClient;
use proto::wallet_server::{Wallet, WalletServer};
use proto::{CreditReply, CreditRequest};

pub const CALL_DEADLINE: Duration = Duration::from_millis(300);
const LOST_REPLY_STALL: Duration = Duration::from_millis(600);

struct Service {
    store: Store,
    lose_reply_for: Arc<Mutex<HashSet<String>>>,
}

#[tonic::async_trait]
impl Wallet for Service {
    async fn credit(
        &self,
        request: Request<CreditRequest>,
    ) -> Result<Response<CreditReply>, Status> {
        let call = request.into_inner();
        let (balance, replayed) = self
            .store
            .credit(&call.fan_id, call.coins, &call.idempotency_key)
            .map_err(|error| Status::internal(error.to_string()))?;
        let lose = self
            .lose_reply_for
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .remove(&call.fan_id);
        if lose {
            // The money has moved; only the answer is late.
            tokio::time::sleep(LOST_REPLY_STALL).await;
        }
        Ok(Response::new(CreditReply { balance, replayed }))
    }
}

pub struct Running {
    pub client: WalletClient<Channel>,
    server: JoinHandle<()>,
}

impl Drop for Running {
    fn drop(&mut self) {
        self.server.abort();
    }
}

pub async fn start(
    store: Store,
    lose_reply_for: HashSet<String>,
) -> Result<Running, Box<dyn std::error::Error + Send + Sync>> {
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let address = listener.local_addr()?;
    let service = WalletServer::new(Service {
        store,
        lose_reply_for: Arc::new(Mutex::new(lose_reply_for)),
    });
    let server = tokio::spawn(async move {
        let served = Server::builder()
            .add_service(service)
            .serve_with_incoming(TcpListenerStream::new(listener))
            .await;
        if let Err(error) = served {
            eprintln!("wallet service stopped: {error}");
        }
    });
    let channel = Endpoint::from_shared(format!("http://{address}"))?
        .connect()
        .await?;
    Ok(Running {
        client: WalletClient::new(channel),
        server,
    })
}
