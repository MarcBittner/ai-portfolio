class WorkloadsController < ApplicationController
  before_action :load_workload, only: [:show, :review]

  def index
    @workloads = Workloads.all
    @budget = ConnectionBudget.calculate(params)
  end

  def show = prepare

  def review
    prepare
    @review = Review.call(@source, runs_today: @workload.runs_today, shape: @shape, visitor:)
    OpsEvent.record("review", "#{@workload.key}: #{@review.reply ? @review.reply.tier : 'no model'}#{' (proposal rejected)' if @review.rejected && @review.reply}")
    render :show
  end

  private

  def load_workload
    @workload = params[:key] == "custom" ? Workloads::Workload.new(key: "custom", title: "Your own code", runs_today: "a single server") : Workloads.find(params[:key])
    head :not_found unless @workload
  end

  def prepare
    @source = (@workload.source || params[:source].to_s).first(3000).gsub("\r\n", "\n")
    @shape = @workload.shape
    @hazards = HazardScanner.scan(@source)
    @manifest = ManifestBuilder.build(@workload.key, @source, @shape, @hazards) if @source.present?
  end
end
