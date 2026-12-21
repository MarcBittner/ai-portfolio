$LOAD_PATH.unshift File.expand_path("lib", __dir__)
require "parity/app"

run Parity::App.new
