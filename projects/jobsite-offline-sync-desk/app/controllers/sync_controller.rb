class SyncController < ActionController::API
  def pull
    render json: Sync.pull(params[:cursor], version: params[:version], limit: params[:limit] || Sync::PAGE)
  end

  def push
    op = params.permit(:op_id, :task_id, :base_seq, fields: {}).to_h
    render json: Sync.push(op, device: "api", version: params[:version])
  rescue Sync::Invalid => e
    render json: { error: e.message }, status: :unprocessable_content
  rescue ActiveRecord::RecordNotUnique
    render json: { op_id: op["op_id"], outcome: "duplicate" }
  end
end
