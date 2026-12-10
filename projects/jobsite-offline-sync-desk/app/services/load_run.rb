# A busy week of changes, then one tablet that was offline catches up page by page.
module LoadRun
  ROWS = 10_000

  def self.call
    Task.where(sheet: "LOAD").delete_all
    start = Task.maximum(:seq).to_i
    rows = (1..ROWS).map do |i|
      { uid: "L-#{i}", sheet: "LOAD", title: "Punch item #{i}", status: "open", seq: start + i, field_seqs: {}, deleted: false }
    end
    rows.each_slice(1000) { |slice| Task.insert_all!(slice) }

    cursor = start
    pages = synced = 0
    times = []
    loop do
      t = Process.clock_gettime(Process::CLOCK_MONOTONIC)
      page = Sync.pull(cursor, version: "v2")
      times << ((Process.clock_gettime(Process::CLOCK_MONOTONIC) - t) * 1000)
      pages += 1
      synced += page["tasks"].size
      cursor = page["cursor"]
      break unless page["has_more"]
    end
    plan = ActiveRecord::Base.connection.select_all("EXPLAIN QUERY PLAN #{Task.where('seq > ?', start).order(:seq).limit(501).to_sql}")
    { "changes" => ROWS, "synced" => synced, "pages" => pages, "median_ms" => times.sort[times.size / 2].round(1),
      "worst_ms" => times.max.round(1), "plan" => plan.map { |r| r["detail"] }.join("; ") }
  end
end
