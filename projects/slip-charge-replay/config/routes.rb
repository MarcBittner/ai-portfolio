Rails.application.routes.draw do
  get "health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  get "api/changes", to: "desk#changes"
  get "api/runs", to: "desk#index"
  post "api/runs", to: "desk#create"
  post "api/runs/:id/ship", to: "desk#ship"
  post "api/runs/:id/note", to: "desk#note"
end
