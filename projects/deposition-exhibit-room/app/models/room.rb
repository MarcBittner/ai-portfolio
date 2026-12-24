class Room < ApplicationRecord
  SEATS = %w[examiner reporter witness].freeze
  ROLES = { "examiner" => "Examining attorney", "reporter" => "Court reporter", "witness" => "Witness" }.freeze
  MAY = {
    "examiner" => %i[mark present page withdraw],
    "reporter" => %i[mark],
    "witness" => []
  }.freeze
  LIFETIME = 6.hours
  Refused = Class.new(StandardError)

  has_many :exhibits, dependent: :delete_all
  has_many :events

  def self.open_practice!
    where(created_at: ...LIFETIME.ago).delete_all
    transaction do
      room = create!(SEATS.to_h { |seat| [ "#{seat}_token", SecureRandom.urlsafe_base64(16) ] })
      Practice::EXHIBITS.each { |attrs| room.exhibits.create!(attrs) }
      room
    end
  end

  def self.find_seat(token)
    SEATS.each do |seat|
      room = find_by("#{seat}_token": token)
      return [ room, seat ] if room
    end
    raise ActiveRecord::RecordNotFound
  end

  def token_for(seat) = public_send("#{seat}_token")

  def presented = presented_exhibit_id && exhibits.find { |e| e.id == presented_exhibit_id }

  def visible_exhibits(seat)
    seat == "witness" ? exhibits.marked : exhibits.tray_order
  end

  def mark!(exhibit_id, seat)
    act(:mark, seat) do
      exhibit = exhibits.find(exhibit_id)
      raise Refused, "#{exhibit.label} is already marked." if exhibit.marked?

      exhibit.update!(number: exhibits.maximum(:number).to_i + 1, marked_at: Time.current)
      events.create!(exhibit: exhibit, seat: seat, action: "marked")
    end
  end

  def present!(exhibit_id, seat)
    act(:present, seat) do
      exhibit = exhibits.find(exhibit_id)
      raise Refused, "Mark the exhibit before the witness sees it." unless exhibit.marked?

      show!(exhibit, 1, seat)
    end
  end

  def turn!(page, seat)
    act(:page, seat) do
      exhibit = exhibits.find_by(id: presented_exhibit_id) or raise Refused, "Nothing is on the screen."
      raise Refused, "That page does not exist." unless (1..exhibit.pages.size).cover?(page)

      show!(exhibit, page, seat)
    end
  end

  def withdraw!(seat)
    act(:withdraw, seat) do
      exhibit = exhibits.find_by(id: presented_exhibit_id) or raise Refused, "Nothing is on the screen."
      update!(presented_exhibit_id: nil, presented_page: 1)
      events.create!(exhibit: exhibit, seat: seat, action: "withdrawn")
    end
  end

  private

  def show!(exhibit, page, seat)
    update!(presented_exhibit_id: exhibit.id, presented_page: page)
    events.create!(exhibit: exhibit, seat: seat, action: "shown", page: page)
  end

  # The row lock makes two people marking at once take turns, so sticker numbers have no gaps or repeats.
  def act(permission, seat)
    raise Refused, "The #{ROLES.fetch(seat).downcase} seat cannot do that." unless MAY.fetch(seat).include?(permission)

    with_lock { yield }
    Turbo::StreamsChannel.broadcast_refresh_to(self)
  end
end
