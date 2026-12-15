require_relative "boot"
require "rails"
require "active_record/railtie"
Bundler.require(*Rails.groups)
module Fx
  class Application < Rails::Application
    config.load_defaults 8.0
    config.eager_load = false
    config.secret_key_base = "fixture"
    config.active_support.to_time_preserves_timezone = :zone
  end
end
