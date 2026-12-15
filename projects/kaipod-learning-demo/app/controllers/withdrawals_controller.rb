class WithdrawalsController < ApplicationController
  def create
    enrollment = Enrollment.includes(:cohort).find(params[:enrollment_id])
    @cohort = enrollment.cohort
    @result = Waitlist.withdraw!(enrollment)
    respond_to do |format|
      format.turbo_stream { render :create }
      format.html { redirect_to cohort_path(@cohort) }
    end
  end
end
