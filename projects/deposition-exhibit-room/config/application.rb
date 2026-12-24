require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "action_cable/engine"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module DepositionExhibitRoom
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    # TLS ends at a proxy, so the Origin header does not match request.base_url; the token check stays on.
    config.action_controller.forgery_protection_origin_check = false
    config.action_cable.disable_request_forgery_protection = true
    config.middleware.use Rack::Deflater
  end
end
