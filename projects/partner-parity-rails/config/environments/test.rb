Rails.application.configure do
  config.enable_reloading = false
  config.active_job.queue_adapter = :test
  config.eager_load = true
  config.consider_all_requests_local = true
  config.action_dispatch.show_exceptions = :rescuable
  config.action_controller.allow_forgery_protection = false
  config.secret_key_base = "test-only"
  config.active_support.deprecation = :stderr
end
