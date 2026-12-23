# Demo sign-in: the visitor picks a role. A real deployment would take it from OpenID Connect.
class Api::SessionsController < ApplicationController
  def show = render(json: { role: role })

  def create
    return head(:unprocessable_content) unless %w[applicant officer].include?(params[:role])

    session[:role] = params[:role]
    show
  end
end
