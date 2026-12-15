class ApplicationController < ActionController::Base
  helper_method :actor
  before_action { Demo.reset_if_idle! }

  private

  def actor = School.actor
end
