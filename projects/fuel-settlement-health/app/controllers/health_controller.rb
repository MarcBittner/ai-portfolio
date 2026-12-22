class HealthController < ActionController::Base
  LOCK = Mutex.new
  QUERY_BUDGET_PAGES = 200

  def show
    @sql = QueryPlan.sql
  end

  def state
    render json: LOCK.synchronize { snapshot }
  end

  def add_index
    LOCK.synchronize { QueryPlan.add_index! }
    render json: snapshot
  end

  def settle
    kind = params[:kind].to_s
    return head :unprocessable_entity unless SettlementRun::JOBS.key?(kind)

    LOCK.synchronize do
      last = SettlementRun.order(:id).last
      return head :conflict if last && last.done < last.size

      run, ids = SettlementRun.create_for!(kind)
      ids.each { |id| SettlementRun::JOBS.fetch(kind).perform_async(id, run.id) }
    end
    render json: snapshot
  end

  def reset
    LOCK.synchronize do
      Sidekiq.redis(&:flushdb)
      Schema.prepare!
    end
    render json: snapshot
  end

  private

  def snapshot
    query = QueryPlan.measure
    run = SettlementRun.order(:id).last.summary
    failures = JobFailure.groups
    {
      query: query,
      run: run,
      failures: failures,
      checks: [
        { name: "Carrier statement query", ok: !query[:seq_scan] && query[:pages] <= QUERY_BUDGET_PAGES,
          value: "#{query[:pages]} pages read", budget: "at most #{QUERY_BUDGET_PAGES}, no sequential scan" },
        { name: "Settlement retries", ok: run[:finished] && run[:double_charged].zero?,
          value: run[:finished] ? "#{run[:double_charged]} purchases charged twice" : "#{run[:done]} of #{run[:size]} settled",
          budget: "0 charged twice" },
        { name: "Recurring job failures", ok: failures.none? { |f| f[:count] >= 5 },
          value: "#{failures.count { |f| f[:count] >= 5 }} errors seen 5+ times", budget: "none seen 5 or more times" }
      ]
    }
  end
end
