desc "Scanner eval per hazard class; fails on any new miss"
task eval: :environment do
  r = EvalSet.run
  r[:stats].each { |code, s| puts format("%-20s found %d  missed %d  false alarms %d", code, s[:tp], s[:fn], s[:fp]) }
  puts "#{r[:exact]}/#{r[:cases]} cases exact; known limits: #{EvalSet::KNOWN_MISSES.join(', ')}"
  abort "regressed: #{EvalSet.regressions(r).join(', ')}" if EvalSet.regressions(r).any?
end

desc "Print the guided requests as gateway prewarm JSON lines (for projects/llm-gateway/prewarm.jsonl)"
task prewarm: :environment do
  Workloads.all.each do |w|
    puts Gateway.request_body(Review::SYSTEM, Review.prompt(w.source, w.runs_today), 220).to_json
  end
  RollbackJudge::SCENARIOS.each_value do |_, samples|
    puts Gateway.request_body(RollbackJudge::SYSTEM, RollbackJudge.facts(RollbackJudge.judge(samples)), 90).to_json
  end
end
