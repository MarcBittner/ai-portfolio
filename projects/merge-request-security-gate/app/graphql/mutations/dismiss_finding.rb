module Mutations
  class DismissFinding < BaseChange
    argument :finding_id, GraphQL::Types::ID, required: true
    argument :reason, String, required: true

    def resolve(iid:, head_sha:, role:, finding_id:, reason:)
      { merge_request: Gate.dismiss(iid, head_sha, role, finding_id, reason) }
    end
  end
end
