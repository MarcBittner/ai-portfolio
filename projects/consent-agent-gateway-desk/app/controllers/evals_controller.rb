class EvalsController < ApplicationController
  def index
    @guard = EvalSet.guard
    @authz = EvalSet.authz
  end
end
