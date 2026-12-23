use consumer_gpu_gateway::{gateway::Gateway, nodes, App};
use pingora::{
    proxy::http_proxy_service,
    server::{configuration::ServerConf, Server},
};

fn main() {
    let port: u16 = std::env::var("PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8080);
    let app = App::new(port);
    let sim = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()
        .expect("runtime");
    sim.block_on(nodes::start(app.clone())).expect("simulated nodes");

    // Pingora's default drain is five minutes, longer than any host waits before killing.
    let conf = ServerConf {
        grace_period_seconds: Some(0),
        graceful_shutdown_timeout_seconds: Some(2),
        ..Default::default()
    };
    let mut server = Server::new_with_opt_and_conf(None, conf);
    server.bootstrap();
    let mut proxy = http_proxy_service(
        &server.configuration,
        Gateway {
            app,
            control: sim.handle().clone(),
        },
    );
    proxy.add_tcp(&format!("0.0.0.0:{port}"));
    server.add_service(proxy);
    server.run_forever();
}
