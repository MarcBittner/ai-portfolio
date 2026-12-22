Rails.application.routes.draw do
  get "health", to: ->(_) { [200, { "content-type" => "application/json" }, [%({"ok":true})]] }
  post "graphql", to: "graphql#execute"
end
