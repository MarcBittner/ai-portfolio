require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module HireOrBuildReplay
  class Application < Rails::Application
    config.load_defaults 8.1
    config.api_only = true
    config.hosts.clear
    config.filter_parameters += %i[log message facts]
  end
end
