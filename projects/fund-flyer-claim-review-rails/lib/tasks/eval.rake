desc "Score the checks on labelled sentences; fail if any rule drops below its baseline"
task eval: :environment do
  out = Evaluation.run
  out[:rows].each do |r|
    puts format("%s %-34s n=%d precision=%.2f recall=%.2f %s", r[:section], r[:title], r[:cases], r[:precision], r[:recall],
                r[:passed] ? "pass" : "FAIL")
  end
  abort "eval failed" unless out[:passed]
end
