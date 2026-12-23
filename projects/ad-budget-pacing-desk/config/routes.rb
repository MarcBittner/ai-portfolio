Rails.application.routes.draw do
  root "desk#show"
  get "health", to: "desk#health"
  post "ad_requests", to: "desk#ad_request"
  post "impressions", to: "desk#impression"
  post "bursts", to: "desk#burst"
  post "rollups", to: "desk#rollup"
  post "cache/clear", to: "desk#clear_cache"
  post "cache/rebuild", to: "desk#rebuild_cache"
  post "reset", to: "desk#reset"
  patch "campaigns/:id", to: "desk#update_campaign", as: :campaign
end
