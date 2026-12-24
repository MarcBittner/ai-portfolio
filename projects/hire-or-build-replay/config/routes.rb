Rails.application.routes.draw do
  get "health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  get "api/asks", to: "asks#index"
  post "api/asks/:id/evaluate", to: "asks#evaluate"
  post "api/asks/:id/read", to: "asks#read"
  get "files/:id-log.csv", to: "asks#log", format: false
end
