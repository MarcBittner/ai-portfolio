Rails.application.routes.draw do
  root "imports#new"
  get "/health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  get "/samples/:key", to: "samples#show", as: :sample
  resources :imports, only: [:show, :create] do
    collection { post :propose }
  end
  get "/ops", to: "ops#index"
  get "/eval", to: "evals#index"
end
