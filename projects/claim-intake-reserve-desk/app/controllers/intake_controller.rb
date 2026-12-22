class IntakeController < ApplicationController
  def run
    LossReport.where(status: "received").order(:id).each { |report| Intake.call(report) }
    render json: Board.call
  end

  # The visitor edits a held report; the same rules run again.
  def correct
    report = LossReport.find(params[:id])
    return render(json: { error: "That report already opened a claim" }, status: :unprocessable_content) if report.claim_id

    body = params[:body].to_s
    return render(json: { error: "The report must be 1 to 2000 characters" }, status: :unprocessable_content) unless body.length.between?(1, 2000)

    report.update!(body:)
    Intake.call(report)
    render json: Board.call
  end
end
