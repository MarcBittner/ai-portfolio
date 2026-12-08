class RootController < ApplicationController
  def show
    render json: {
      service: "cycleledger",
      endpoints: %w[/health /rollups /plan /ask /llm],
    }
  end
end
