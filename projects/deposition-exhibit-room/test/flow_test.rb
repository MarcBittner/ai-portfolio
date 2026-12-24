require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  setup { @room = Room.open_practice! }

  def first_id = @room.exhibits.order(:id).first.id

  test "the witness sees nothing until a document is marked and shown" do
    get seat_path(@room.witness_token)
    assert_response :success
    assert_no_match "Purchase order 4471", response.body
    assert_no_match @room.examiner_token, response.body

    post mark_path(@room.examiner_token, first_id)
    post present_path(@room.examiner_token, first_id)
    get seat_path(@room.witness_token)
    assert_match "Exhibit 1", response.body
    assert_match "212 tons", response.body
    assert_no_match "Email: mill schedule slip", response.body
  end

  test "a witness link cannot act" do
    post mark_path(@room.witness_token, first_id)
    follow_redirect!
    assert_match "cannot do that", response.body
    assert_not @room.exhibits.find(first_id).marked?
  end

  test "the index lists the pages the witness was shown and the download is not cached" do
    post mark_path(@room.examiner_token, first_id)
    post present_path(@room.examiner_token, first_id)
    post turn_page_path(@room.examiner_token), params: { number: 2 }
    get exhibit_index_path(@room.reporter_token)
    assert_match "1, 2 of 2", response.body
    get record_download_path(@room.reporter_token)
    assert_match "private", response.headers["Cache-Control"]
    assert_equal 4, response.body.lines.size
  end

  test "the room page uses the same number of queries with one exhibit marked or five" do
    ids = @room.exhibits.order(:id).ids
    count = lambda do
      get seat_path(@room.examiner_token)
      response.body[/used (\d+) database queries/, 1].to_i
    end
    post mark_path(@room.examiner_token, ids.first)
    one = count.()
    ids.drop(1).each { post mark_path(@room.examiner_token, _1) }
    assert_equal one, count.()
  end

  test "an unknown seat link is refused" do
    get seat_path("nope")
    assert_response :not_found
  end

  test "search finds the planted passage and times both plans" do
    ProductionPage.fill!(2_000)
    result = ProductionPage.search("written notice of delay")
    assert_equal 2, result.total
    assert_operator result.index_ms, :>, 0
    assert_operator result.scan_ms, :>, 0
    get production_path(q: "<script>alert(1)</script>")
    assert_response :success
    assert_no_match "<script>alert(1)", response.body
  end

  test "health" do
    get "/health"
    assert_response :success
  end
end
