class WaitlistEntriesController < ApplicationController
  before_action :load_entry

  def update
    if @entry.sent?
      @error = "This notice is already marked sent."
    elsif params[:body].to_s.strip.empty?
      @error = "A notice cannot be empty."
    else
      @entry.update!(notice_body: params[:body].to_s.strip, notice_source: "director")
    end
    respond
  end

  def sent
    @entry.with_lock do
      unless @entry.sent?
        @entry.update!(notice_sent_at: Time.current)
        AuditEvent.record(subject: @entry.enrollment.subject, actor: actor, action: "notice marked sent", detail: "#{@entry.family.name} family (nothing leaves this demo)")
      end
    end
    respond
  end

  private

  def load_entry = @entry = WaitlistEntry.includes(enrollment: { student: :family }).find(params[:id])

  def respond
    respond_to do |format|
      format.turbo_stream { render :update, status: (@error ? :unprocessable_entity : :ok) }
      format.html { redirect_to cohort_path(@entry.cohort), alert: @error }
    end
  end
end
