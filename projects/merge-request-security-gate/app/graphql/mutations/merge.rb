module Mutations
  class Merge < BaseChange
    def resolve(iid:, head_sha:, role:) = { merge_request: Gate.merge(iid, head_sha, role) }
  end
end
