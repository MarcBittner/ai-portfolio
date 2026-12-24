Rails.application.routes.draw do
  get "health", to: ->(_env) { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }
  root "desk#show"
  post "steps/:step", to: "desk#step", as: :step
  get "api/v1/products", to: "api#products"
  get "api/v1/orders", to: "api#orders"
  get "api/v1/parity", to: "api#parity"
  post "api/v1/webhooks/:partner", to: "api#webhook"
end
