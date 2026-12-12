class AttendanceController < ApplicationController
  def index
    @day = School.today
    @roster = Enrollment.where(status: "approved").includes(:cohort, :student).order(:cohort_id, :id).map(&:student)
    @marks = AttendanceRecord.where(day: @day).index_by(&:student_id)
    @notes = AttendanceNote.where(week: School.week_of(@day)).index_by(&:student_id)
  end

  def update
    student = Student.find(params[:student_id])
    status = params[:status].to_s
    return head(:unprocessable_entity) unless AttendanceRecord::STATUSES.include?(status)

    day = School.today
    mark = AttendanceRecord.find_or_initialize_by(student: student, day: day)
    mark.update!(status: status)
    AttendanceNoteJob.perform_later(student.id)
    respond_to do |format|
      format.turbo_stream { render turbo_stream: turbo_stream.replace("mark-#{student.id}", partial: "attendance/mark", locals: { student: student, mark: mark }) }
      format.html { redirect_to attendance_path }
    end
  end
end
