require "test_helper"

class RoomTest < ActiveSupport::TestCase
  self.use_transactional_tests = false

  setup { @room = Room.open_practice! }
  teardown { Room.delete_all }

  def ids = @room.exhibits.order(:id).ids

  test "numbers exhibits in the order they are marked" do
    @room.mark!(ids[2], "examiner")
    @room.mark!(ids[0], "reporter")
    assert_equal [ ids[2], ids[0] ], @room.exhibits.marked.ids
    assert_equal [ 1, 2 ], @room.exhibits.marked.map(&:number)
  end

  test "five people marking at once get five different numbers with no gap" do
    ids.map { |id| Thread.new { ActiveRecord::Base.connection_pool.with_connection { Room.find(@room.id).mark!(id, "examiner") } } }.each(&:join)
    assert_equal (1..5).to_a, @room.exhibits.marked.map(&:number)
  end

  test "an exhibit sticker cannot be changed, even by raw SQL" do
    @room.mark!(ids[0], "examiner")
    assert_raises(ActiveRecord::StatementInvalid) { Exhibit.where(id: ids[0]).update_all(number: 9) }
    assert_raises(Room::Refused) { @room.mark!(ids[0], "examiner") }
  end

  test "the record cannot be edited" do
    @room.mark!(ids[0], "examiner")
    assert_raises(ActiveRecord::StatementInvalid) { Event.update_all(seat: "witness") }
  end

  test "an unmarked document cannot be put on screen, and the witness cannot act" do
    assert_raises(Room::Refused) { @room.present!(ids[0], "examiner") }
    assert_raises(Room::Refused) { @room.mark!(ids[0], "witness") }
    assert_raises(Room::Refused) { @room.present!(ids[0], "reporter") }
  end

  test "pages stay inside the exhibit" do
    @room.mark!(ids[0], "examiner")
    @room.present!(ids[0], "examiner")
    @room.turn!(2, "examiner")
    assert_raises(Room::Refused) { @room.turn!(3, "examiner") }
    assert_equal 2, @room.reload.presented_page
  end

  test "one room cannot touch another room's documents" do
    other = Room.open_practice!
    assert_raises(ActiveRecord::RecordNotFound) { @room.mark!(other.exhibits.first.id, "examiner") }
  end

  test "old rooms are cleared when a new one opens" do
    @room.mark!(ids[0], "examiner")
    @room.update_columns(created_at: 7.hours.ago)
    Room.open_practice!
    assert_not Room.exists?(@room.id)
    assert_equal 0, Event.count
  end
end
