require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"

Bundler.require(*Rails.groups)

module BenefitApplicationDesk
  class Application < Rails::Application
    config.load_defaults 8.1
    config.api_only = true
    config.hosts.clear
    config.time_zone = "Eastern Time (US & Canada)"
    config.middleware.use ActionDispatch::Cookies
    config.middleware.use ActionDispatch::Session::CookieStore, key: "_desk", same_site: :lax
    config.filter_parameters += %i[answers full_name date_of_birth email]
  end
end
