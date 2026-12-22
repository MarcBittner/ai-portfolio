module Types
  class MutationType < BaseObject
    field :approve, mutation: Mutations::Approve
    field :dismiss_finding, mutation: Mutations::DismissFinding
    field :push_fix, mutation: Mutations::PushFix
    field :merge, mutation: Mutations::Merge
    field :explain_finding, mutation: Mutations::ExplainFinding
    field :reset_sample, mutation: Mutations::ResetSample
  end
end
