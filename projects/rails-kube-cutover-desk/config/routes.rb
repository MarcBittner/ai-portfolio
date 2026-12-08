Rails.application.routes.draw do
  root "workloads#index"
  get "/health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  get "/workloads/:key", to: "workloads#show", as: :workload
  post "/workloads/:key/review", to: "workloads#review", as: :workload_review
  get "/release", to: "release#show"
  post "/release/decide", to: "release#decide"
  post "/release/drill", to: "release#drill"
  get "/rollback", to: "rollback#show"
  post "/rollback/note", to: "rollback#note"
  get "/eval", to: "evals#index"
  get "/audit", to: "audit#index"
end
