class DeskController < ApplicationController
  def show
    @team = Planner.loads(Planner::TASKS)
    @rebalanced = params[:step] == "rebalance" ? Planner.rebalance(Planner::TASKS) : nil
    @included = params[:items] ? Array(params[:items]) & Rom::ITEMS.map { |i| i[:id] } : Rom::ITEMS.map { |i| i[:id] }
    @rom = Rom.estimate(@included)
    @prs = Review::PRS
    @reviewed = flash[:reviewed]
    @evals = EvalSet.run
  end

  def review
    pr = Review::PRS.find { |p| p[:id] == params[:id] } || Review::PRS.first
    flash[:reviewed] = Review.call(pr, visitor: request.remote_ip)
    redirect_to root_path(anchor: "review"), status: :see_other
  end
end
