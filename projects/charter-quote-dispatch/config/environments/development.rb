Rails.application.configure do
  config.enable_reloading = true
  config.eager_load = false
  config.consider_all_requests_local = true
  config.secret_key_base = "development-only-not-a-secret"
  config.public_file_server.enabled = true
end
