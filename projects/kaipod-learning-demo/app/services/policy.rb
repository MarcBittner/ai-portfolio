module Policy
  TERM = "Winter 2027".freeze
  TERM_START = Date.new(2027, 1, 11)

  RULES = {
    "R1" => { title: "Cohort is full", waivable: false,
              text: "A cohort never takes more students than it has seats. The family can be waitlisted, not waved through." },
    "R2" => { title: "Outside the cohort's age band", waivable: true,
              text: "The student's age on the first day of term must fall inside the cohort's age band. A director may waive it with a written reason." },
    "R3" => { title: "Records missing", waivable: false,
              text: "Immunization record and emergency contacts must be on file. Mark them received once checked; this cannot be waived." },
    "R4" => { title: "Unpaid balance", waivable: true,
              text: "A family with an unpaid balance needs a director's note (for example a payment plan) before another child is admitted." }
  }.freeze

  module_function

  def triggered(enrollment)
    cohort = enrollment.cohort
    student = enrollment.student
    out = []
    out << "R1" if cohort.seats_taken(except: enrollment) >= cohort.seats
    age = student.age_on(TERM_START)
    out << "R2" unless (cohort.min_age..cohort.max_age).cover?(age)
    out << "R3" unless enrollment.docs_received
    out << "R4" if student.family.balance_cents.positive?
    out
  end

  def flags(enrollment)
    triggered(enrollment).map do |rule|
      meta = RULES.fetch(rule)
      waiver = enrollment.waivers[rule]
      { rule: rule, title: meta[:title], text: meta[:text], waivable: meta[:waivable],
        state: waiver ? "waived" : "open", waiver: waiver }
    end
  end

  def open_flags(enrollment)
    flags(enrollment).select { |f| f[:state] == "open" }
  end
end
