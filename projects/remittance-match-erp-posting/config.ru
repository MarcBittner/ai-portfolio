require_relative "config/environment"
require_relative "lib/embedded_worker"
EmbeddedWorker.start!
run Rails.application
