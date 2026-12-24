Rails.application.routes.draw do
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }

  scope "/api" do
    get "state", to: "desk#state"
    post "quotes", to: "desk#quote"
    post "quotes/:id/book", to: "desk#book"
    post "feed/advance", to: "desk#advance"
    post "flights/:id/reassign", to: "desk#reassign"
    post "reset", to: "desk#reset"
  end
end
