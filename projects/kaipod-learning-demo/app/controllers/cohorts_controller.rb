class CohortsController < ApplicationController
  before_action :load_cohort, only: %i[show enroll]

  def index
    @cohorts = Cohort.order(:id)
  end

  def show; end

  def enroll
    @result = Waitlist.enroll!(@cohort, student_name: params[:student_name], family_name: params[:family_name], age: params[:age])
    @message = @result.entry ? "#{@result.enrollment.student.name} is on the waitlist at position #{@result.entry.position}." : "#{@result.enrollment.student.name} has a seat."
    respond_to do |format|
      format.turbo_stream { render :enroll }
      format.html { redirect_to cohort_path(@cohort), notice: @message }
    end
  rescue Waitlist::Refused => e
    @message = e.message
    @refused = true
    respond_to do |format|
      format.turbo_stream { render :enroll, status: :unprocessable_entity }
      format.html { redirect_to cohort_path(@cohort), alert: e.message }
    end
  end

  private

  def load_cohort = @cohort = Cohort.find(params[:id])
end
