module Mutations
  class Approve < BaseChange
    def resolve(iid:, head_sha:, role:) = { merge_request: Gate.approve(iid, head_sha, role) }
  end
end
