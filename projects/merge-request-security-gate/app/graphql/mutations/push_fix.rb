module Mutations
  class PushFix < BaseChange
    def resolve(iid:, head_sha:, role:) = { merge_request: Gate.push_fix(iid, head_sha, role) }
  end
end
