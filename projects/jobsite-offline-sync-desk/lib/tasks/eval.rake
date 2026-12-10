desc "Run the labelled merge and API contract cases; fail on any miss"
task eval: :environment do
  rows = EvalSet.run
  rows.each { |r| puts format("%-14s %d/%d", r[:kind], r[:passed], r[:total]) }
  abort "eval failed" unless rows.all? { |r| r[:passed] == r[:total] }
end
