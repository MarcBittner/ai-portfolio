module Mutations
  class BaseChange < GraphQL::Schema::Mutation
    argument :iid, Integer, required: true
    argument :head_sha, String, required: true
    argument :role, String, required: true

    field :merge_request, Types::MergeRequestType, null: false
  end
end
