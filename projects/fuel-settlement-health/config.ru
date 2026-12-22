require_relative "config/environment"
Schema.prepare!
WorkerProcess.start!
run Rails.application
