desc "Run the labelled review and estimate cases; fail on any miss"
task eval: :environment do
  rows = EvalSet.run
  rows.each { |r| puts format("%-18s %d/%d", r[:kind], r[:passed], r[:total]) }
  abort "eval failed" unless rows.all? { |r| r[:passed] == r[:total] }
end
