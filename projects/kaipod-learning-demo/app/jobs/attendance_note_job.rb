class AttendanceNoteJob < ApplicationJob
  queue_as :default

  def perform(student_id)
    student = Student.find(student_id)
    week = School.week_of(School.today)
    counts = student.attendance_records.where(day: week..week + 4).group(:status).count
    facts = "#{student.name.split.first}: present #{counts.fetch('present', 0)}, late #{counts.fetch('late', 0)}, absent #{counts.fetch('absent', 0)} this week."
    body, source = compose(facts)
    note = AttendanceNote.find_or_initialize_by(student: student, week: week)
    note.update!(body: body, source: source)
    Turbo::StreamsChannel.broadcast_replace_to("school", target: "note-#{student.id}", partial: "attendance/note", locals: { student: student, note: note })
  end

  private

  def compose(facts)
    return [facts, "template"] unless Llm.available?

    text = Llm.rewrite(facts)
    allowed = facts.scan(/\d+/)
    ok = text.present? && text.length <= 300 && (text.scan(/\d+/) - allowed).empty?
    ok ? [text, "model"] : [facts, "template"]
  end
end
