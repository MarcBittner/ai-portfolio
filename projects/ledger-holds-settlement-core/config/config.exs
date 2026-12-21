import Config

config :core, serve: config_env() != :test
