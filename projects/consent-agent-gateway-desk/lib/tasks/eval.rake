desc "Authorization and guard evals; fails on any regression"
task eval: :environment do
  a = EvalSet.authz
  g = EvalSet.guard
  puts "authorization: #{a[:exact]}/#{a[:rows].size}; guard: #{g[:exact]}/#{g[:rows].size}; known guard misses: #{EvalSet::KNOWN_MISSES.size}"
  abort "regressed: #{EvalSet.regressions.join(', ')}" if EvalSet.regressions.any?
end
