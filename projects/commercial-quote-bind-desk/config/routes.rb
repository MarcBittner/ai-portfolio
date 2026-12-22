Rails.application.routes.draw do
  root "submissions#index"
  get "/health", to: proc { [ 200, { "content-type" => "application/json" }, [ '{"status":"ok"}' ] ] }
  get "/components", to: "gallery#show"

  resources :submissions, only: %i[create show] do
    post :confirm_class, on: :member
    post :bind, on: :member
  end

  namespace :api do
    namespace :v1 do
      resources :submissions, only: %i[create show] do
        put :classification, on: :member
      end
      post "quotes/:id/bind", to: "quotes#bind", as: :bind_quote
    end
  end
end
