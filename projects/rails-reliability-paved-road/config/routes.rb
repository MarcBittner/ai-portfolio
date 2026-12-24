Rails.application.routes.draw do
  root "road#index"
  get "services/:id", to: "road#service", as: :service
  get "standard", to: "road#standard", as: :standard
  get "export/rules/:id", to: "road#rules", as: :rules
  get "metrics", to: "road#metrics"
  get "health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }
end
