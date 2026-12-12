Rails.application.configure do
  config.enable_reloading = false
  config.eager_load = true
  config.consider_all_requests_local = false
  config.logger = ActiveSupport::TaggedLogging.logger($stdout)
  config.log_level = :info
  config.silence_healthcheck_path = "/health"
  config.active_record.dump_schema_after_migration = false
  config.action_cable.allowed_request_origins = [%r{\Ahttps?://.*\.demo\.tanglement\.ai\z}, %r{\Ahttp://(localhost|127\.0\.0\.1)(:\d+)?\z}]
  config.public_file_server.enabled = true
end
