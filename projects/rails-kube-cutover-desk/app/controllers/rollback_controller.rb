class RollbackController < ApplicationController
  def show = prepare

  def note
    prepare
    @reply = Gateway.chat(RollbackJudge::SYSTEM, RollbackJudge.facts(@result), visitor:, max_tokens: 90)
    @bad_numbers = @reply ? RollbackJudge.unsupported_numbers(@reply.text, @result) : []
    OpsEvent.record("rollback_note", "#{@key}: #{@result[:decision]}, #{@reply ? @reply.tier : 'no model'}")
    render :show
  end

  private

  def prepare
    @key = RollbackJudge::SCENARIOS.key?(params[:scenario]) ? params[:scenario] : "bad_release"
    @result = RollbackJudge.judge(RollbackJudge::SCENARIOS[@key].last)
  end
end
