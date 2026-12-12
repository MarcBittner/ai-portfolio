class MonthlyInvoiceJob < ApplicationJob
  queue_as :default
  SIBLING_DISCOUNT = 0.10

  def perform(month)
    created = skipped = 0
    Enrollment.where(status: "approved").includes(:cohort, student: :family).order(:id).group_by { |e| e.student.family }.each do |family, list|
      list.sort_by { |e| e.student_id }.each_with_index do |enrollment, i|
        cents = enrollment.cohort.monthly_cents
        cents = (cents * (1 - SIBLING_DISCOUNT)).round if i.positive?
        memo = "#{enrollment.student.name}, #{enrollment.cohort.name}, #{month}#{' (sibling discount)' if i.positive?}"
        _, duplicate = LedgerEntry.post!(family: family, kind: "tuition", amount_cents: cents, memo: memo, key: "tuition:#{month}:#{enrollment.id}")
        duplicate ? skipped += 1 : created += 1
      end
    end
    AuditEvent.record(subject: "billing:#{month}", actor: "invoice job", action: "invoice run", detail: "#{created} charges created, #{skipped} already existed")
    Turbo::StreamsChannel.broadcast_replace_to("school", target: "invoice-run", partial: "billing/run",
                                                         locals: { month: month, created: created, skipped: skipped })
  end
end
