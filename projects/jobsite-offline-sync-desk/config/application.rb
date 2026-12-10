require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module JobsiteSync
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    # TLS ends two proxies away, so the Origin header never matches request.base_url; the token check stays on.
    config.action_controller.forgery_protection_origin_check = false
  end
end
