require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "active_job/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)
require "sidekiq"

module PartnerParity
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.action_controller.forgery_protection_origin_check = false
    config.active_job.queue_adapter = :sidekiq
  end
end
