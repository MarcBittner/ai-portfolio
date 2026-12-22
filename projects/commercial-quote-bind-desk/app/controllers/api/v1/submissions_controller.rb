module Api
  module V1
    class SubmissionsController < BaseController
      def create
        attributes = params.expect(submission: %i[business_name description state annual_revenue years_in_business prior_claims])
        submission = QuoteWorkflow.new.submit(Submission.new(attributes))
        return render_error(:unprocessable_content, *submission.errors.full_messages) unless submission.persisted?

        render json: SubmissionPresenter.new(submission), status: :created
      end

      def show
        render json: SubmissionPresenter.new(Submission.find(params[:id]))
      end

      def classification
        submission = Submission.find(params[:id])
        QuoteWorkflow.new.confirm_class(submission, params[:class_code])
        render json: SubmissionPresenter.new(submission)
      end
    end
  end
end
