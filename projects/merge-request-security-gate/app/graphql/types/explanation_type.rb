module Types
  class ExplanationType < BaseObject
    field :text, String, null: false
    field :source, String, null: false
  end
end
