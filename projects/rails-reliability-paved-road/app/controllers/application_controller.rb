class ApplicationController < ActionController::Base
  before_action { response.set_header("Cache-Control", "private, no-store") }
end
