class ClaimsController < ApplicationController
  def show = render(json: Board.detail(Claim.includes(:policy, :adjuster, :diaries, :payments).find(params[:id])))

  def complete_diary
    diary = Diary.find(params[:id])
    unless diary.done
      diary.update!(done: true)
      diary.claim.events.create!(message: "Diary done: #{diary.task}")
    end
    render json: Board.detail(diary.claim)
  end
end
