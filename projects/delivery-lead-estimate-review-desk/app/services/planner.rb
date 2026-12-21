# Week plan for a mixed-skill team: planned hours = base hours x the owner's speed factor.
module Planner
  LEVEL = { "junior" => 0, "mid" => 1, "senior" => 2 }.freeze
  MEMBERS = {
    "Ana" => { role: "dev", level: "senior", speed: 1.0, capacity: 30 },
    "Ben" => { role: "dev", level: "mid", speed: 1.25, capacity: 30 },
    "Cy" => { role: "dev", level: "junior", speed: 1.6, capacity: 30 },
    "Dee" => { role: "design", level: "mid", speed: 1.0, capacity: 24 },
    "Eli" => { role: "qa", level: "mid", speed: 1.0, capacity: 30 }
  }.freeze

  TASKS = [
    { id: "T1", title: "Invoice export endpoint", role: "dev", hours: 12, min_level: "mid", owner: "Ben", milestone: true },
    { id: "T2", title: "Payment retry logic", role: "dev", hours: 14, min_level: "senior", owner: "Cy", milestone: true },
    { id: "T3", title: "Mobile sign-in screen", role: "dev", hours: 10, min_level: "junior", owner: "Ben" },
    { id: "T4", title: "Admin list pagination", role: "dev", hours: 8, min_level: "junior", owner: "Ben" },
    { id: "T5", title: "Audit log view", role: "dev", hours: 9, min_level: "mid", owner: "Ana" },
    { id: "T6", title: "Onboarding screens", role: "design", hours: 18, min_level: "mid", owner: "Dee" },
    { id: "T7", title: "Regression pass: billing", role: "qa", hours: 16, min_level: "mid", owner: "Eli", milestone: true },
    { id: "T8", title: "Regression pass: mobile", role: "qa", hours: 14, min_level: "mid", owner: "Eli" },
    { id: "T9", title: "Test plan: exports", role: "qa", hours: 6, min_level: "mid", owner: "Eli" }
  ].freeze

  def self.loads(tasks)
    MEMBERS.map do |name, m|
      mine = tasks.select { |t| t[:owner] == name }
      hours = mine.sum { |t| t[:hours] * m[:speed] }.round(1)
      { name: name, role: m[:role], level: m[:level], capacity: m[:capacity], hours: hours,
        pct: (100.0 * hours / m[:capacity]).round, over: hours > m[:capacity], tasks: mine }
    end
  end

  def self.pairings(tasks)
    tasks.filter_map do |t|
      owner = MEMBERS[t[:owner]]
      next unless LEVEL[owner[:level]] < LEVEL[t[:min_level]]

      "#{t[:id]} #{t[:title]}: #{t[:owner]} (#{owner[:level]}) owns work that needs #{t[:min_level]}. Pair with a senior and review the first PR together."
    end
  end

  # Moves the largest movable task off an over-capacity person to the same-role person with most slack,
  # only if that person's level meets the task and stays under capacity.
  def self.rebalance(tasks)
    work = tasks.map(&:dup)
    moves = []
    loop do
      over = loads(work).find { |l| l[:over] && l[:tasks].any? { |t| mover(work, t) } }
      break unless over

      t = over[:tasks].select { |x| mover(work, x) }.max_by { |x| x[:hours] }
      to = mover(work, t)
      work.find { |x| x[:id] == t[:id] }[:owner] = to
      moves << "#{t[:id]} #{t[:title]}: #{over[:name]} to #{to}"
    end
    left = loads(work).select { |l| l[:over] }.map do |l|
      "#{l[:name]} is still at #{l[:pct]}% (#{l[:hours]} of #{l[:capacity]} h) and nobody else can take the work: cut scope or move a date."
    end
    { tasks: work, loads: loads(work), moves: moves, pairings: pairings(work), unresolved: left }
  end

  def self.mover(work, task)
    owner_load = loads(work)
    cands = owner_load.select do |l|
      l[:name] != task[:owner] && l[:role] == task[:role] &&
        LEVEL[l[:level]] >= LEVEL[task[:min_level]] &&
        l[:hours] + task[:hours] * MEMBERS[l[:name]][:speed] <= l[:capacity]
    end
    cands.min_by { |l| l[:hours] }&.dig(:name)
  end
end
