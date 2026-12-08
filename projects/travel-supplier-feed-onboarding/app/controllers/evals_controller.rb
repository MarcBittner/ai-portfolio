class EvalsController < ApplicationController
  def index
    @rows = MappingEval.run
  end
end
