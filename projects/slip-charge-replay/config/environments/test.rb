Rails.application.configure do
  config.enable_reloading = false
  config.eager_load = true
  config.action_dispatch.show_exceptions = :rescuable
  config.logger = Logger.new(nil)
end
