class GraphqlController < ActionController::API
  def execute
    variables = params[:variables]
    variables = variables.to_unsafe_h if variables.respond_to?(:to_unsafe_h)
    render json: MergeGateSchema.execute(params[:query].to_s, variables: variables || {})
  end
end
