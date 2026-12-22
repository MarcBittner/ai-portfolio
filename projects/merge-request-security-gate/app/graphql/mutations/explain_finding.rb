module Mutations
  class ExplainFinding < GraphQL::Schema::Mutation
    argument :finding_id, GraphQL::Types::ID, required: true

    field :explanation, Types::ExplanationType, null: false

    def resolve(finding_id:)
      finding = Finding.find_by(id: finding_id) or raise Gate::Refused, "That finding no longer exists."
      { explanation: Explainer.explain(finding) }
    end
  end
end
