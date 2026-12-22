class DeskController < ActionController::API
  KEPT = 40

  def changes
    render json: { bookings: Reservation.count, marinas: Marina.count,
                   changes: Change::ALL.map { |c| { key: c.key, title: c.title, story: c.story, scope: c.scope, source: c.source } } }
  end

  def index
    render json: GateRun.order(id: :desc).limit(10).map { |run| present(run) }
  end

  def create
    change = Change.find(params[:change].to_s) or return render(json: { error: "Unknown change" }, status: :not_found)
    result = Replay.call(change)
    run = GateRun.create!(change_key: change.key, passed: result[:passed], result: result)
    GateRun.where("id <= ?", run.id - KEPT).delete_all
    render json: present(run), status: :created
  end

  def ship
    run = GateRun.find(params[:id])
    return render(json: { error: "Blocked changes cannot ship" }, status: :conflict) unless run.passed

    run.update!(shipped_at: run.shipped_at || Time.current)
    render json: present(run)
  end

  def note
    run = GateRun.find(params[:id])
    render json: ReviewNote.new(Change.find(run.change_key), run.result).call
  end

  private

  def present(run)
    { id: run.id, change: run.change_key, title: Change.find(run.change_key).title, passed: run.passed,
      shipped_at: run.shipped_at, created_at: run.created_at, result: run.result }
  end
end
