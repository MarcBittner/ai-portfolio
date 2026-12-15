class Enrollment < ApplicationRecord
  belongs_to :student
  belongs_to :cohort
  has_one :waitlist_entry

  class Refused < StandardError; end

  ACTIONS = %w[waive records_received waitlist decline].freeze

  def subject = "enrollment:#{id}"
  def flags = Policy.flags(self)
  def open_flags = Policy.open_flags(self)
  def pending? = status == "in review"

  def decide!(action, actor, rule: nil, reason: "")
    message = nil
    with_lock do
      message = refusal_for(action, rule, reason)
      if message
        AuditEvent.record(subject: subject, actor: actor, action: "#{action} refused", detail: message)
      else
        apply(action, actor, rule, reason)
      end
    end
    raise Refused, message if message
  end

  def approve!(actor)
    message = nil
    cohort.with_lock do
      with_lock do
        message = if !pending?
          "This application is already #{status}."
        elsif (open = open_flags).any?
          "Sign-off blocked: #{open.map { |f| f[:rule] }.join(', ')} still open."
        end
        if message
          AuditEvent.record(subject: subject, actor: actor, action: "sign-off refused", detail: message)
        else
          update!(status: "approved", decided_by: actor)
          AuditEvent.record(subject: subject, actor: actor, action: "approved", detail: "#{student.name} into #{cohort.name}")
        end
      end
    end
    raise Refused, message if message
  end

  private

  def refusal_for(action, rule, reason)
    return "Unknown action." unless ACTIONS.include?(action)
    return "This application is already #{status}." unless pending?

    case action
    when "waive"
      meta = Policy::RULES[rule]
      return "Pick a rule to waive." unless meta
      return "#{rule} cannot be waived. #{rule == 'R1' ? 'Waitlist the student instead.' : 'Resolve it instead.'}" unless meta[:waivable]
      return "#{rule} is not flagged on this application." unless Policy.triggered(self).include?(rule)
      "Waiving needs a written reason of at least 12 characters." if reason.to_s.strip.length < 12
    when "records_received"
      "Records are already on file." if docs_received
    end
  end

  def apply(action, actor, rule, reason)
    case action
    when "waive"
      update!(waivers: waivers.merge(rule => { "by" => actor, "reason" => reason.strip }))
      AuditEvent.record(subject: subject, actor: actor, action: "waived #{rule}", detail: reason.strip)
    when "records_received"
      update!(docs_received: true)
      AuditEvent.record(subject: subject, actor: actor, action: "records received", detail: "R3 cleared")
    when "waitlist"
      update!(status: "waitlisted", decided_by: actor)
      WaitlistEntry.find_or_create_by!(enrollment: self) { |w| w.cohort = cohort }
      AuditEvent.record(subject: subject, actor: actor, action: "waitlisted", detail: cohort.name)
    when "decline"
      update!(status: "declined", decided_by: actor)
      AuditEvent.record(subject: subject, actor: actor, action: "declined", detail: cohort.name)
    end
  end
end
