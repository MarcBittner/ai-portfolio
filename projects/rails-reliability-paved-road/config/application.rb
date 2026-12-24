require_relative "boot"

require "rails"
require "action_controller/railtie"
require "action_view/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)
require_relative "../lib/paved_road"

module PavedRoadApp
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.middleware.use PavedRoad::RackMetrics, PavedRoad.registry
  end
end
