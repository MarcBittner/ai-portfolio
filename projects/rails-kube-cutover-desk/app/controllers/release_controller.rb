class ReleaseController < ApplicationController
  def show = prepare

  def decide
    prepare
    if @result[:verdict] == :block && params[:override_reason].to_s.strip.length < 10
      @decision = "Not released. The gate blocks this minute; an override needs a written reason of at least 10 characters."
    else
      @decision = @result[:verdict] == :block ? "Released by override, reason recorded." : "Release approved (simulated)."
      OpsEvent.record("release", "#{ReleaseGate.clock(@at)} #{@mode} checkpoint=#{@checkpoint} verdict=#{@result[:verdict]} #{params[:override_reason]}")
    end
    render :show
  end

  def drill
    prepare
    @drill = { "Without an idempotency key" => LedgerDrill.run(keyed: false), "With an idempotency key" => LedgerDrill.run(keyed: true) }
    render :show
  end

  private

  def prepare
    @at = ReleaseGate.parse(params[:at]) || ReleaseGate.parse("15:50")
    @mode = ReleaseGate::MODES.key?(params[:mode]) ? params[:mode] : "ec2_restart"
    @checkpoint = params[:checkpoint] == "1"
    @result = ReleaseGate.assess(at: @at, mode: @mode, checkpoint: @checkpoint)
  end
end
