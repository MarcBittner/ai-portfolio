Rails.application.routes.draw do
  get "health", to: proc { [200, { "content-type" => "text/plain" }, ["ok"]] }
  get "api/asks", to: "asks#index"
  post "api/asks/:id/evaluate", to: "asks#evaluate"
  post "api/asks/:id/read", to: "asks#read"
  get "files/:id-log.csv", to: "asks#log", format: false
  lost = '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Hire or build</title><p>There is no such page. <a href="/">Go to the start</a></p></html>'
  get "*path", to: proc { [404, { "content-type" => "text/html; charset=utf-8" }, [lost]] }, format: false
end
