Rails.application.routes.draw do
  root "tools#index"
  get "/health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  post "/mcp", to: "mcp#call"
  get "/agent", to: "agent#show"
  post "/agent/run", to: "agent#run"
  get "/versions", to: "versions#show"
  post "/versions/rollback", to: "versions#rollback"
  get "/workflow", to: "workflow#show"
  post "/workflow/scan", to: "workflow#scan"
  get "/eval", to: "evals#index"
  get "/audit", to: "audit#index"
  post "/reset", to: "audit#reset"
end
