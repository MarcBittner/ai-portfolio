module Waitlist
  class Refused < StandardError; end

  Enrolled = Struct.new(:enrollment, :entry)
  Withdrawn = Struct.new(:withdrawn, :promoted)

  module_function

  def enroll!(cohort, student_name:, family_name:, age:, actor: School.actor)
    student_name = student_name.to_s.strip
    family_name = family_name.to_s.strip
    raise Refused, "Enter a student name and a family name." if student_name.empty? || family_name.empty?

    age = age.to_i
    unless (cohort.min_age..cohort.max_age).cover?(age)
      message = "#{cohort.name} takes ages #{cohort.min_age} to #{cohort.max_age}; #{age} is outside the band."
      AuditEvent.record(subject: "cohort:#{cohort.id}", actor: actor, action: "enrolment refused", detail: message)
      raise Refused, message
    end

    result = nil
    cohort.with_lock do
      family = Family.find_or_create_by!(name: family_name) { |f| f.email = "#{family_name.downcase.gsub(/[^a-z0-9]/, '')}@families.example" }
      student = family.students.create!(name: student_name, birth_date: Policy::TERM_START - age.years - 40.days)
      full = cohort.seats_taken >= cohort.seats || cohort.waitlist_entries.waiting.exists?
      enrollment = Enrollment.create!(student: student, cohort: cohort, term: Policy::TERM, docs_received: true,
                                      status: full ? "waitlisted" : "approved", decided_by: actor)
      entry = (cohort.waitlist_entries.create!(enrollment: enrollment) if full)
      AuditEvent.record(subject: enrollment.subject, actor: actor, action: full ? "waitlisted" : "enrolled",
                        detail: full ? "#{student_name}, #{cohort.name}, position #{entry.position}" : "#{student_name} into #{cohort.name}")
      result = Enrolled.new(enrollment, entry)
    end
    broadcast(cohort)
    result
  end

  def withdraw!(enrollment, actor: School.actor)
    cohort = enrollment.cohort
    withdrawn = false
    promoted = nil
    cohort.with_lock do
      current = Enrollment.lock.find(enrollment.id)
      if current.status == "approved"
        current.update!(status: "withdrawn", decided_by: actor)
        AuditEvent.record(subject: current.subject, actor: actor, action: "withdrawn", detail: "#{current.student.name} left #{cohort.name}")
        withdrawn = true
        promoted = promote_next(cohort, actor)
      end
    end
    after_change(cohort, promoted) if withdrawn
    Withdrawn.new(withdrawn, promoted)
  end

  def promote!(cohort, actor: School.actor)
    promoted = nil
    cohort.with_lock { promoted = promote_next(cohort, actor) }
    after_change(cohort, promoted) if promoted
    promoted
  end

  def promote_next(cohort, actor)
    return nil if cohort.seats_taken >= cohort.seats

    cohort.waitlist_entries.waiting.order(:id).includes(enrollment: [:cohort, { student: :family }]).each do |entry|
      next unless entry.blockers.empty?

      entry.enrollment.update!(status: "approved", decided_by: actor)
      entry.update!(status: "promoted", promoted_at: Time.current, notice_body: PromotionNotice.template(entry), notice_source: "template")
      AuditEvent.record(subject: entry.enrollment.subject, actor: actor, action: "promoted from waitlist",
                        detail: "#{entry.student.name} into #{cohort.name}")
      return entry
    end
    nil
  end

  def after_change(cohort, promoted)
    broadcast(cohort, notices: promoted.present?)
    PromotionNoticeJob.perform_later(promoted.id) if promoted && Llm.available?
  end

  def broadcast(cohort, notices: false)
    stream = "cohort_#{cohort.id}"
    Turbo::StreamsChannel.broadcast_replace_to(stream, target: "board-#{cohort.id}", partial: "cohorts/board", locals: { cohort: cohort })
    return unless notices

    Turbo::StreamsChannel.broadcast_replace_to(stream, target: "notices-#{cohort.id}", partial: "cohorts/notices", locals: { cohort: cohort })
  end
end
