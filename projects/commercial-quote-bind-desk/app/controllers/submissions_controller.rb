class SubmissionsController < ApplicationController
  SAMPLES = {
    "bakery" => { business_name: "Maple Street Bakery", description: "Family bakery selling bread and cakes from one shop with two ovens.", state: "OH", annual_revenue: 420_000, years_in_business: 6, prior_claims: 0 },
    "roofer" => { business_name: "Ridgeline Roofing", description: "We replace shingles and repair roofs and gutters on houses.", state: "TX", annual_revenue: 900_000, years_in_business: 2, prior_claims: 1 },
    "vague" => { business_name: "Northside Services", description: "We help local offices keep things running.", state: "OH", annual_revenue: 250_000, years_in_business: 4, prior_claims: 0 }
  }.freeze

  def index
    @sample = SAMPLES.fetch(params[:sample], SAMPLES["bakery"])
    @submission = Submission.new(@sample)
    @recent = Submission.order(id: :desc).limit(8)
  end

  def create
    @submission = Submission.new(params.expect(submission: %i[business_name description state annual_revenue years_in_business prior_claims]))
    QuoteWorkflow.new.submit(@submission, simulate_bad_answer: params[:simulate_bad_answer] == "1")
    return redirect_to(@submission) if @submission.persisted?

    @recent = Submission.order(id: :desc).limit(8)
    render :index, status: :unprocessable_content
  end

  def show
    @submission = Submission.find(params[:id])
  end

  def confirm_class
    submission = Submission.find(params[:id])
    QuoteWorkflow.new.confirm_class(submission, params[:class_code])
    redirect_to submission
  rescue QuoteWorkflow::Conflict, QuoteWorkflow::Invalid => e
    redirect_to submission, alert: e.message
  end

  def bind
    submission = Submission.find(params[:id])
    Binder.new.call(submission.quotes.find(params[:quote_id]), idempotency_key: params[:idempotency_key])
    redirect_to submission
  rescue Binder::Refused => e
    redirect_to submission, alert: e.message
  end
end
