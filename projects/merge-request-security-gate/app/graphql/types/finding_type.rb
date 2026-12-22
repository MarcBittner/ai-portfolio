module Types
  class FindingType < BaseObject
    field :id, ID, null: false
    field :scanner, String, null: false
    field :severity, String, null: false
    field :title, String, null: false
    field :path, String, null: false
    field :line, Integer, null: false
    field :code, String, null: false
    field :fixed_code, String, null: false
    field :dismissal_reason, String
    field :on_target, Boolean, null: false, method: :on_target?
    field :blocking, Boolean, null: false, method: :blocking?
  end
end
