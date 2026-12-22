module Mutations
  class ResetSample < GraphQL::Schema::Mutation
    field :ok, Boolean, null: false

    def resolve
      Sample.load!
      { ok: true }
    end
  end
end
