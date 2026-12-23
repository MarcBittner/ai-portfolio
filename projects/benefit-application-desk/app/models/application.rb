class Application < ApplicationRecord
  class NotAllowed < StandardError; end

  has_many :audit_events, -> { order(:id) }, dependent: :destroy

  before_validation on: :create do
    self.receipt_number ||= "DEMO-#{SecureRandom.alphanumeric(8).upcase}"
  end

  validates :receipt_number, presence: true

  def rules = FilingRules.new(answers)

  def save_answers!(changes, version:)
    require_status!("draft", "evidence_requested")
    self.lock_version = version
    update!(answers: answers.merge(changes))
  end

  # A repeated submit returns the filed application, so a double click cannot file twice.
  def submit!
    with_lock do
      next true if status == "submitted"

      require_status!("draft")
      next false if rules.errors.any?

      transition!("submitted", "applicant", "submitted", submitted_at: Time.current)
    end
  end

  def request_evidence!(document:, note:)
    with_lock do
      require_status!("submitted")
      raise NotAllowed, "Choose a document on this application." unless rules.required_documents.include?(document)
      raise NotAllowed, "Write a note the applicant can act on." if note.to_s.strip.empty?

      request = { "document" => document, "note" => note.strip.first(300) }
      transition!("evidence_requested", "officer", "requested evidence", evidence_request: request,
                  answers: answers.merge("documents" => Array(answers["documents"]) - [document]))
    end
  end

  def provide_evidence!
    with_lock do
      require_status!("evidence_requested")
      document = evidence_request.fetch("document")
      transition!("submitted", "applicant", "answered evidence request", evidence_request: nil,
                  answers: answers.merge("documents" => Array(answers["documents"]) | [document]))
    end
  end

  def approve!
    with_lock do
      require_status!("submitted")
      problems = rules.errors
      raise NotAllowed, "Cannot approve: #{problems.first[:message]}" if problems.any?

      transition!("approved", "officer", "approved")
    end
  end

  def record!(actor, action, detail = "") = audit_events.create!(actor: actor, action: action, detail: detail)

  private

  def require_status!(*allowed)
    raise NotAllowed, "This application is #{status.tr('_', ' ')}, so that step is not available." unless allowed.include?(status)
  end

  def transition!(to, actor, action, **changes)
    update!(status: to, **changes)
    record!(actor, action, changes[:evidence_request]&.fetch("note").to_s)
    true
  end
end
