class ApplicationController < ActionController::Base
  helper_method :actor

  private

  def actor = School.actor
end
