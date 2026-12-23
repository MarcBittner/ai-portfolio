Rails.application.routes.draw do
  get "/health", to: "health#show"
  root to: redirect("/index.html")

  namespace :api do
    resource :session, only: %i[show create]
    resources :applications, only: %i[index show create update] do
      member do
        post :submit
        post :request_evidence
        post :provide_evidence
        post :approve
      end
    end
    get "insights", to: "insights#show"
  end
end
