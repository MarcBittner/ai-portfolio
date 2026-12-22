class BoardController < ApplicationController
  def health = render(json: { ok: true })

  def index = send_file(Rails.root.join("public/app.html"), type: "text/html", disposition: "inline")

  def show = render(json: Board.call)

  def reset
    SampleData.load!
    render json: Board.call
  end
end
