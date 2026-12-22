Rails.application.routes.draw do
  root "health#show"
  get "health", to: proc { [200, { "content-type" => "application/json" }, ['{"ok":true}']] }
  get "state", to: "health#state"
  post "index", to: "health#add_index"
  post "settlements", to: "health#settle"
  post "reset", to: "health#reset"
end
