class RootController < ApplicationController
  PAGE = Rails.root.join("app/views/ui/index.html").freeze

  def show
    if request.headers["Accept"].to_s.include?("text/html")
      render html: File.read(PAGE).html_safe, layout: false
    else
      render json: {
        service: "cycleledger",
        endpoints: %w[/health /rollups /plan /ask /llm],
      }
    end
  end
end
