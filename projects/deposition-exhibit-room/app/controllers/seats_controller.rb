require "csv"

class SeatsController < ApplicationController
  before_action :take_seat

  rescue_from ActiveRecord::RecordNotFound do
    render plain: "That seat has closed. Open a new practice deposition from the front page.", status: :not_found
  end
  rescue_from Room::Refused do |error|
    redirect_to seat_path(params[:token]), alert: error.message, status: :see_other
  end

  def show
    @exhibits = @room.visible_exhibits(@seat).to_a
    @presented = @room.presented_exhibit_id && @exhibits.find { _1.id == @room.presented_exhibit_id }
    @events = @room.events.includes(:exhibit).order(id: :desc).limit(12).to_a
  end

  def mark = done { @room.mark!(params[:exhibit_id], @seat) }
  def present = done { @room.present!(params[:exhibit_id], @seat) }
  def page = done { @room.turn!(params[:number].to_i, @seat) }
  def withdraw = done { @room.withdraw!(@seat) }

  def index_of_exhibits
    @exhibits = @room.exhibits.marked.to_a
    @shown = @room.events.where(action: "shown").distinct.pluck(:exhibit_id, :page).group_by(&:first)
                  .transform_values { |pairs| pairs.map(&:last).sort }
  end

  def record
    rows = @room.events.includes(:exhibit).order(:id).map do |event|
      [ event.created_at.utc.iso8601, Room::ROLES[event.seat], event.action, event.exhibit.number, event.page, event.exhibit.title ]
    end
    body = [ %w[time_utc seat action exhibit page title], *rows ].map { CSV.generate_line(_1) }.join
    response.headers["Cache-Control"] = "private, no-store"
    send_data body, filename: "exhibit-record.csv", type: "text/csv"
  end

  private

  def take_seat
    @room, @seat = Room.find_seat(params[:token])
  end

  def done
    yield
    redirect_to seat_path(params[:token]), status: :see_other
  end
end
