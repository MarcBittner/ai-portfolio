require_relative "boot"

require "rails"
require "active_model/railtie"
require "active_job/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "action_view/railtie"
require "rails/test_unit/railtie"

Bundler.require(*Rails.groups)

module AdBudgetPacingDesk
  class Application < Rails::Application
    config.load_defaults 8.1
    config.hosts.clear
    config.active_job.queue_adapter = :sidekiq
    # The public proxy rewrites Host, so Origin never matches; the token is still checked.
    config.action_controller.forgery_protection_origin_check = false
  end
end
