class MergeGateSchema < GraphQL::Schema
  query Types::QueryType
  mutation Types::MutationType
  max_depth 8
  max_complexity 400
  max_query_string_tokens 1000

  rescue_from(Gate::Refused) { |e| raise GraphQL::ExecutionError, e.message }
end
