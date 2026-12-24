require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module CharterDesk
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.api_only = true
    config.middleware.use ActionDispatch::Cookies
    config.time_zone = "UTC"
  end
end
