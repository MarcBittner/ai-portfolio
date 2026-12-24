Rails.application.routes.draw do
  get "health" => proc { [200, { "content-type" => "application/json" }, ['{"status":"ok"}']] }
  root "rooms#new"
  post "rooms" => "rooms#create"
  scope "seat/:token" do
    get "/" => "seats#show", as: :seat
    post "mark/:exhibit_id" => "seats#mark", as: :mark
    post "present/:exhibit_id" => "seats#present", as: :present
    post "page" => "seats#page", as: :turn_page
    post "withdraw" => "seats#withdraw", as: :withdraw
    get "index-of-exhibits" => "seats#index_of_exhibits", as: :exhibit_index
    get "record-download" => "seats#record", as: :record_download
  end
  get "production" => "search#show", as: :production
end
