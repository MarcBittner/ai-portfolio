class ReviewsController < ActionController::API
  rescue_from Review::Refused do |e|
    render json: { detail: e.message }, status: :conflict
  end
  rescue_from ActiveRecord::RecordNotFound do
    render json: { detail: "This review has expired. Open the flyer again." }, status: :not_found
  end

  def index
    send_file Rails.root.join("app/assets/index.html"), type: "text/html", disposition: "inline"
  end

  def meta
    render json: { rules: Policy::RULES, flyers: Flyers::ALL.transform_values { |f| f[:title] } }
  end

  def evaluate
    render json: Evaluation.run
  end

  def create
    if (key = params[:flyer].presence)
      return render(json: { detail: "unknown flyer" }, status: :not_found) unless Flyers::ALL.key?(key)

      review = Review.start(Flyers::ALL[key][:title], Flyers.text(key))
    else
      text = params[:text].to_s
      return render(json: { detail: "Paste at least one sentence." }, status: :unprocessable_content) if text.strip.length < 10
      return render(json: { detail: "Text is limited to 3000 characters." }, status: :unprocessable_content) if text.length > 3000

      review = Review.start("Your flyer", text)
    end
    render json: review.view
  end

  def show
    render json: review.view
  end

  def decide
    who = reviewer or return
    review.decide!(params[:n].to_i, request.request_parameters["action"].to_s, who,
                   text: params[:text].to_s, reason: params[:reason].to_s)
    render json: review.view
  end

  def propose
    n = params[:n].to_i
    return render(json: { detail: "not a flagged claim" }, status: :not_found) unless review.flagged?(n)

    visitor = request.headers["x-forwarded-for"].to_s.split(",").first.to_s.strip.presence || request.remote_ip
    render json: Llm.propose(review, n, visitor)
  end

  def approve
    who = reviewer or return
    review.approve!(who)
    render json: review.view
  rescue Review::Refused => e
    render json: { detail: e.message, review: review.reload.view }, status: :conflict
  end

  private

  def review
    @review ||= Review.find(params[:id])
  end

  def reviewer
    name = params[:reviewer].to_s
    return name if name.length.between?(2, 60)

    render json: { detail: "Check the reviewer name and text length." }, status: :unprocessable_content
    nil
  end
end
