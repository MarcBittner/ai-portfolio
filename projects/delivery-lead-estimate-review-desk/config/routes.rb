Rails.application.routes.draw do
  root "desk#show"
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }
  post "/demo/review/:id", to: "desk#review", as: :review
end
