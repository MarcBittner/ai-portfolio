Rails.application.routes.draw do
  root "desk#show"
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }

  post "/demo/offline", to: "desk#go_offline"
  post "/demo/reconnect/:device", to: "desk#reconnect", as: :reconnect
  post "/demo/resolve/:id", to: "desk#resolve", as: :resolve
  post "/demo/explain", to: "desk#explain"
  post "/demo/contract", to: "desk#contract"
  post "/demo/load", to: "desk#load_test"
  post "/demo/reset", to: "desk#reset"

  scope "/api" do
    get  "/v1/sync", to: "sync#pull", defaults: { version: "v1" }
    post "/v1/ops",  to: "sync#push", defaults: { version: "v1" }
    get  "/v2/sync", to: "sync#pull", defaults: { version: "v2" }
    post "/v2/ops",  to: "sync#push", defaults: { version: "v2" }
  end
end
