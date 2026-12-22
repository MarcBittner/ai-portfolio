module Types
  class RuleType < BaseObject
    field :name, String, null: false
    field :passed, Boolean, null: false
    field :detail, String, null: false
  end
end
