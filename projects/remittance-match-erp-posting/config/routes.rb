Rails.application.routes.draw do
  root "desk#show"
  get "health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  post "batch", to: "desk#batch"
  post "erp", to: "desk#erp"
  post "reset", to: "desk#reset"
  scope "payments/:id", controller: :desk do
    post "match"
    post "approve"
    post "resend"
    post "race"
    post "note"
    post "replay"
  end
  namespace :api do
    namespace :v1 do
      resources :payments, only: :index do
        post "posting", on: :member
      end
    end
  end
end
