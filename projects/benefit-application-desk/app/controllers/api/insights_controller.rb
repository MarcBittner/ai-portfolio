class Api::InsightsController < ApplicationController
  before_action :require_officer

  def show
    render json: {
      by_status: Application.group(:status).count,
      stuck_fields: FieldError.group(:step, :field).count.sort_by { |_, n| -n }.first(5)
                              .map { |(step, field), count| { step: step, field: field, count: count } }
    }
  end
end
