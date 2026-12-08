class EvalsController < ApplicationController
  def index
    @eval = EvalSet.run
    @regressions = EvalSet.regressions(@eval)
  end
end
