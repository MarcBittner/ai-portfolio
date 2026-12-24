class RoomsController < ApplicationController
  def new
  end

  def create
    room = Room.open_practice!
    redirect_to seat_path(room.examiner_token), status: :see_other
  end
end
