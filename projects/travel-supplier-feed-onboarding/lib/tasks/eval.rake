desc "Score the header-rules mapping baseline on labelled feeds; fails below the gate"
task eval: :environment do
  rows = MappingEval.run
  rows.each { |r| puts format("%-20s %d/%d  %s", r.name, r.correct, r.total, r.misses.join(",")) }
  puts "total #{MappingEval.score(rows)}/#{MappingEval.total(rows)} gate>=#{MappingEval::GATE}"
  abort "eval below gate" unless MappingEval.passes?(rows)
end

desc "Print the guided requests as gateway prewarm JSON lines (for projects/llm-gateway/prewarm.jsonl)"
task prewarm: :environment do
  recorded = []
  Gateway.define_singleton_method(:chat) do |system, prompt, **kw|
    recorded << { messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: kw[:max_tokens] || 160 }
    nil
  end
  ActiveRecord::Base.transaction do
    FeedSample::ALL.each do |s|
      MappingProposer.call(s)
      import = Import.create!(sample_key: s.key, supplier: s.supplier, mapping_json: s.expected.to_json, mapping_sources_json: "{}")
      Importer.call(import)
      FinanceNote.call(import)
    end
    raise ActiveRecord::Rollback
  end
  recorded.each { |r| puts r.to_json }
end
