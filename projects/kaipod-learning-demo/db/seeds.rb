return if Cohort.exists?

start = Policy::TERM_START
born = ->(age, extra_days = 40) { start - age.years - extra_days.days }

cohorts = {
  explorers: Cohort.create!(key: "explorers", name: "Explorers", min_age: 6, max_age: 9, seats: 6, monthly_cents: 105_000),
  makers: Cohort.create!(key: "makers", name: "Makers", min_age: 9, max_age: 12, seats: 8, monthly_cents: 115_000),
  studio: Cohort.create!(key: "studio", name: "Founders Studio", min_age: 12, max_age: 14, seats: 6, monthly_cents: 130_000)
}

add = lambda do |family, name, age, cohort, status|
  student = family.students.create!(name: name, birth_date: born.call(age))
  Enrollment.create!(student: student, cohort: cohorts.fetch(cohort), term: Policy::TERM, status: status,
                     docs_received: status != "in review", decided_by: (School.actor if status == "approved"))
end

families = %w[Alvarez Brennan Chen Dubois Evans Farouk Gupta Garcia Raman Okafor Lindqvist Weiss].index_with do |n|
  Family.create!(name: n, email: "#{n.downcase}@families.example")
end

add.call(families["Alvarez"], "Sofia Alvarez", 7, :explorers, "approved")
add.call(families["Brennan"], "Liam Brennan", 8, :explorers, "approved")
add.call(families["Chen"], "Mei Chen", 6, :explorers, "approved")
add.call(families["Dubois"], "Camille Dubois", 7, :explorers, "approved")
add.call(families["Evans"], "Noah Evans", 8, :explorers, "approved")
add.call(families["Farouk"], "Layla Farouk", 9, :explorers, "approved")
add.call(families["Chen"], "Wei Chen", 10, :makers, "approved")
add.call(families["Gupta"], "Ravi Gupta", 11, :makers, "approved")
add.call(families["Garcia"], "Ines Garcia", 13, :studio, "approved")
add.call(families["Raman"], "Arjun Raman", 12, :studio, "approved")

add.call(families["Okafor"], "Maya Okafor", 7, :explorers, "in review")
add.call(families["Lindqvist"], "Theo Lindqvist", 8, :makers, "in review").update!(docs_received: true)
add.call(families["Raman"], "Priya Raman", 10, :makers, "in review")
add.call(families["Weiss"], "Jonah Weiss", 11, :makers, "in review").update!(docs_received: true)

Enrollment.where(status: "approved").includes(:cohort, student: :family).find_each do |e|
  fam = e.student.family
  month = "2026-11"
  charge = LedgerEntry.create!(family: fam, kind: "tuition", amount_cents: e.cohort.monthly_cents, memo: "#{e.student.name}, #{e.cohort.name}, #{month}",
                               idempotency_key: "tuition:#{month}:#{e.id}")
  next if fam.name == "Raman"

  LedgerEntry.create!(family: fam, kind: "payment", amount_cents: -charge.amount_cents, memo: "Payment received", idempotency_key: "payment:seed-#{e.id}")
end

day = School.today
days = []
cursor = day
while days.size < 4
  cursor -= 1
  days << cursor unless cursor.saturday? || cursor.sunday?
end
pattern = %w[present present present late present present absent present]
Student.joins(:enrollments).merge(Enrollment.where(status: "approved")).find_each do |s|
  days.each_with_index do |d, i|
    AttendanceRecord.create!(student: s, day: d, status: pattern[(s.id + i * 3) % pattern.size])
  end
end

AuditEvent.record(subject: "system", actor: "seed", action: "term opened", detail: "#{Policy::TERM}: 10 enrolled, 4 applications in review")
