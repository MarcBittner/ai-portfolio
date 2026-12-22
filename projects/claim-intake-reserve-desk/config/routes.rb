Rails.application.routes.draw do
  get "health" => "board#health"
  scope "api" do
    get "board" => "board#show"
    post "reset" => "board#reset"
    post "intake" => "intake#run"
    patch "reports/:id" => "intake#correct"
    get "claims/:id" => "claims#show"
    post "claims/:id/payments" => "payments#create"
    post "payments/:id/approve" => "payments#approve"
    post "diaries/:id/complete" => "claims#complete_diary"
  end
  root "board#index"
end
