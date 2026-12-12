require "test_helper"

class JobsTest < ActiveSupport::TestCase
  setup { seed_school }

  test "monthly invoice is idempotent and gives the sibling discount" do
    MonthlyInvoiceJob.perform_now("2026-12")
    count = LedgerEntry.where(kind: "tuition").count
    MonthlyInvoiceJob.perform_now("2026-12")
    assert_equal count, LedgerEntry.where(kind: "tuition").count
    wei = LedgerEntry.find_by!("memo LIKE ?", "Wei Chen%2026-12%")
    assert_equal (115_000 * 0.9).round, wei.amount_cents
    mei = LedgerEntry.find_by!("memo LIKE ?", "Mei Chen%2026-12%")
    assert_equal 105_000, mei.amount_cents
  end

  test "attendance note is built from the marks and falls back to the template" do
    student = Student.find_by!(name: "Sofia Alvarez")
    day = School.today
    AttendanceRecord.where(student: student, day: School.week_of(day)..School.week_of(day) + 4).delete_all
    AttendanceRecord.create!(student: student, day: day, status: "late")
    AttendanceNoteJob.perform_now(student.id)
    note = AttendanceNote.find_by!(student: student)
    assert_equal "template", note.source
    assert_match(/late 1/, note.body)
  end
end
