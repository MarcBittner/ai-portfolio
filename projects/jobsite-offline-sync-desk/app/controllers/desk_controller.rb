class DeskController < ApplicationController
  def show
    @tasks = Task.board
    @devices = Device.order(:id)
    @conflicts = Conflict.unresolved
    @events = Event.order(id: :desc).limit(12)
    @evals = EvalSet.run
  end

  def go_offline
    Jobsite.go_offline!
    back("offline")
  end

  def reconnect
    Jobsite.reconnect!(params[:device])
    back(params[:device] == "foreman" ? "foreman" : "phone")
  end

  def resolve
    Jobsite.resolve!(params[:id], params[:choice])
    back("review")
  end

  def explain
    flash[:explain] = Explain.call(visitor: request.remote_ip).except("facts")
    back("explain")
  end

  def contract
    key = Contract::PROPOSALS.key?(params[:proposal]) ? params[:proposal] : "rename_assignee"
    flash[:contract] = Contract.check(Contract::PROPOSALS[key][1]).merge("label" => Contract::PROPOSALS[key][0])
    back("contract")
  end

  def load_test
    flash[:load] = LoadRun.call
    back("load")
  end

  def reset
    Jobsite.seed!
    back("top")
  end

  private

  def back(anchor) = redirect_to(root_path(anchor: anchor), status: :see_other)
end
