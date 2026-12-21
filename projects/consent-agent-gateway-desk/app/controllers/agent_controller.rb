class AgentController < ApplicationController
  def show
    @agents = Catalog::AGENTS
    @request_text = params[:req].to_s
    @agent = params[:agent].presence || "release-agent"
  end

  def run
    @agents = Catalog::AGENTS
    @agent = params[:agent].to_s
    agent = Catalog.agent(@agent) or return head(:not_found)
    @request_text = params[:request].to_s.first(300)
    @approved = params[:approved] == "1"
    @plan = Planner.plan(@request_text, visitor: visitor)
    @outcomes = @plan.steps.map { |s| [s, Executor.call(agent, s.tool, s.args, approved: @approved)] }
    render :show
  end
end
