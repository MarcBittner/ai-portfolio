require "rails"
require "active_record/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "sidekiq"

module FuelSettlementHealth
  class Application < Rails::Application
    config.load_defaults 8.1
    config.eager_load = !Rails.env.test?
    config.secret_key_base = ENV.fetch("SECRET_KEY_BASE") { SecureRandom.hex(64) }
    config.hosts.clear
    config.logger = ActiveSupport::Logger.new($stdout)
    config.log_level = :warn
    config.consider_all_requests_local = false
    config.action_controller.allow_forgery_protection = false
    config.autoload_lib(ignore: nil)
  end
end
