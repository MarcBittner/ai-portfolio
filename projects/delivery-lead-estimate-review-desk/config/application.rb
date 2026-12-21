require_relative "boot"

require "rails"
require "action_controller/railtie"
require "action_view/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module DeliveryDesk
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.action_controller.forgery_protection_origin_check = false
  end
end
