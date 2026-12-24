Rails.application.configure do
  config.enable_reloading = false
  config.eager_load = true
  config.consider_all_requests_local = false
  config.logger = ActiveSupport::TaggedLogging.logger($stdout)
  config.log_level = :info
  config.silence_healthcheck_path = "/health"
  config.active_record.dump_schema_after_migration = false
  config.public_file_server.enabled = true
  config.public_file_server.headers = { "cache-control" => "public, max-age=31536000, immutable" }
end
