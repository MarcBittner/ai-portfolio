Rails.application.routes.draw do
  root "donations#new"
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }

  get "/campaigns/:slug", to: "donations#new", as: :campaign
  post "/campaigns/:slug/donations", to: "donations#create", as: :campaign_donations

  get "/manage/:token", to: "manage#show", as: :manage_plan
  patch "/manage/:token", to: "manage#update"
  delete "/manage/:token", to: "manage#destroy"

  get "/nonprofit", to: "dashboard#show", as: :dashboard
  get "/nonprofit/queries", to: "dashboard#queries", as: :dashboard_queries
  post "/reset", to: "dashboard#reset", as: :reset
end
