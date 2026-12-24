class ApiController < ActionController::API
  STATUS = { accepted: 202, duplicate: 200, bad_signature: 401, unsupported: 422, bad_request: 400 }.freeze

  def products = render(json: { products: StockReport.rows })

  def orders = render(json: { orders: Order.order(:id).map { _1.attributes.except("id") } })

  def parity
    report = Parity.report
    render json: { checked: report[:checked], drift: report[:drift].map(&:to_h) }
  end

  def webhook
    body = request.body.read(8192).to_s
    result = Inbox.receive(params[:partner], body, request.headers["X-Partner-Signature"])
    render json: { result: result }, status: STATUS.fetch(result)
  end
end
