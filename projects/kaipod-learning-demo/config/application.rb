require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_job/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "action_cable/engine"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module MicroschoolOps
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.active_job.queue_adapter = :sidekiq
    config.time_zone = "Pacific Time (US & Canada)"
  end
end
