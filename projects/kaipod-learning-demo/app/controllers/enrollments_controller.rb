class EnrollmentsController < ApplicationController
  before_action :load_enrollment, only: %i[show decide approve]

  def index
    @enrollments = Enrollment.includes(:cohort, student: :family).order(:id)
    @queue = @enrollments.select(&:pending?)
    @decided = @enrollments.reject(&:pending?)
    @cohorts = Cohort.order(:id)
    flagged = @queue.select { |e| e.open_flags.any? }
    @application = flagged.first
  end

  def show; end

  def decide
    @enrollment.decide!(params[:decision].to_s, actor, rule: params[:rule].to_s, reason: params[:reason].to_s)
    redirect_to enrollment_path(@enrollment)
  rescue Enrollment::Refused => e
    @error = e.message
    render :show, status: :unprocessable_entity
  end

  def approve
    @enrollment.approve!(actor)
    redirect_to enrollments_path, notice: "#{@enrollment.student.name} is approved for #{@enrollment.cohort.name}."
  rescue Enrollment::Refused => e
    @error = e.message
    render :show, status: :unprocessable_entity
  end

  private

  def load_enrollment
    @enrollment = Enrollment.includes(:cohort, student: :family).find(params[:id])
  end
end
