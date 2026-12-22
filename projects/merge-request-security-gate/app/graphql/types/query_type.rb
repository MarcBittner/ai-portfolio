module Types
  class QueryType < BaseObject
    field :merge_requests, [MergeRequestType], null: false

    def merge_requests = MergeRequest.order(:iid).includes(:jobs, :findings, :approvals)
  end
end
