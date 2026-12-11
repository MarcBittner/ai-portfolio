Rails.application.routes.draw do
  root "reviews#index"
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }

  scope "/api" do
    get  "/meta", to: "reviews#meta"
    get  "/eval", to: "reviews#evaluate"
    post "/reviews", to: "reviews#create"
    get  "/reviews/:id", to: "reviews#show"
    post "/reviews/:id/claims/:n/decision", to: "reviews#decide"
    post "/reviews/:id/claims/:n/propose", to: "reviews#propose"
    post "/reviews/:id/approve", to: "reviews#approve"
  end
end
