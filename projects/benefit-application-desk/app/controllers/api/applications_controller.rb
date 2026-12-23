class Api::ApplicationsController < ApplicationController
  MAX_APPLICATIONS = 500

  before_action :require_officer, only: %i[request_evidence approve]
  before_action :require_applicant, only: %i[create update submit provide_evidence]

  def index
    scope = officer? ? Application.where.not(status: "draft") : Application.where(id: owned)
    render json: scope.order(updated_at: :desc).limit(50).map { |a| present(a) }
  end

  def show = render(json: present(find, history: true))

  def create
    return render(json: { error: "The demo is full. It resets on restart." }, status: :too_many_requests) if Application.count >= MAX_APPLICATIONS

    application = Application.create!
    application.record!("applicant", "started")
    session[:owned] = (owned + [application.id]).last(10)
    render json: present(application), status: :created
  end

  def update
    application = find
    step = params.require(:step)
    return head(:unprocessable_content) unless FilingRules::STEPS.key?(step)

    application.save_answers!(answer_params(step), version: params.require(:lock_version).to_i)
    problems = application.rules.errors(step)
    problems.each { |p| FieldError.create!(step: step, field: p[:field]) }
    render json: present(application).merge(step_errors: problems)
  end

  def submit
    application = find
    return render(json: present(application)) if application.submit!

    render json: { error: "Some answers still need attention.", errors: application.rules.errors }, status: :unprocessable_content
  end

  def request_evidence
    act { |a| a.request_evidence!(document: params[:document].to_s, note: params[:note].to_s) }
  end

  def provide_evidence = act(&:provide_evidence!)
  def approve = act(&:approve!)

  private

  def act
    application = find
    yield application
    render json: present(application, history: true)
  end

  def owned = Array(session[:owned])

  # Applicants reach only the applications their own session started; officers never see drafts.
  def find
    scope = officer? ? Application.where.not(status: "draft") : Application.where(id: owned)
    scope.find(params[:id])
  end

  def answer_params(step)
    fields = FilingRules::STEPS.fetch(step)
    permitted = params.fetch(:answers, {}).permit(*(fields - %w[documents]), documents: [])
    permitted.to_h.slice(*fields).transform_values do |v|
      v.is_a?(Array) ? v & FilingRules::DOCUMENTS.keys : v.to_s.first(500)
    end
  end

  def present(application, history: false)
    rules = application.rules
    data = application.slice(:id, :receipt_number, :status, :answers, :evidence_request, :lock_version, :submitted_at).merge(
      required_documents: rules.required_documents.map { |k| { key: k, label: FilingRules::DOCUMENTS.fetch(k) } },
      earliest_filing_date: rules.earliest_filing_date,
      flags: flags(rules, application)
    )
    data[:history] = application.audit_events.map { |e| e.slice(:actor, :action, :detail, :created_at) } if history
    data.as_json
  end

  def flags(rules, application)
    list = []
    list << "Trip over 6 months: check continuous residence" if application.answers["long_trip"] == "yes"
    list << "Document missing" if rules.missing_documents.any?
    list
  end
end
