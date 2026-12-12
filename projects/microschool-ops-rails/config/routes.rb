Rails.application.routes.draw do
  root "enrollments#index"
  get "/health", to: proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }

  resources :enrollments, only: %i[index show] do
    member do
      post :decide
      post :approve
    end
  end

  get "/attendance", to: "attendance#index"
  patch "/attendance/:student_id", to: "attendance#update", as: :student_attendance

  get "/billing", to: "billing#index"
  post "/billing/run", to: "billing#run", as: :billing_run
  post "/families/:family_id/payments", to: "billing#pay", as: :family_payments

  get "/audit", to: "audit#index"
  get "/configurations/ios_v1", to: "configurations#ios"
end
