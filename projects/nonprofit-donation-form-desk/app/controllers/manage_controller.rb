class ManageController < ApplicationController
  before_action { @plan = RecurringPlan.find_by!(token: params[:token]) }

  def show; end

  def update
    cents = (params[:amount].to_d * 100).to_i
    if @plan.active? && cents.between?(DonationRequest::MIN_CENTS, DonationRequest::MAX_CENTS)
      @plan.update!(amount_cents: cents)
      redirect_to manage_plan_path(@plan.token), notice: "Gift updated. It applies from the next charge.", status: :see_other
    else
      redirect_to manage_plan_path(@plan.token), alert: "Give between $1 and $25,000.", status: :see_other
    end
  end

  def destroy
    @plan.update!(status: "cancelled")
    redirect_to manage_plan_path(@plan.token), notice: "Recurring gift cancelled. No further charges.", status: :see_other
  end
end
